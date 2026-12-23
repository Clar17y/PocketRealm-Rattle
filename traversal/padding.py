"""Change every unused draw and compare the whole trace with the original game."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records


def challenge(name):
    folder = ROOT / "ordered/traversal"
    worker = ROOT / "bazel-bin/traversal/replay/replay"
    affected = changed = 0
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        inputs,outputs = Path(tmp)/f"{name}.in",Path(tmp)/f"{name}.actual"
        with inputs.open("w",encoding="ascii",newline="") as dst:
            for i,row,expected in records(folder,name):
                # In a split request the checked continuation and the fresh
                # restart may visit different prefixes of the same tape.
                start = 8+expected[0] if name=="tours" else 3+max(expected[3],expected[6])
                if start<len(row):
                    affected += 1
                    for j in range(start,len(row)):
                        row[j] = 0 if row[j] else 0x3fefffffffffffff
                        changed += 1
                print(i,*row,sep="\t",file=dst)
        with inputs.open("rb") as src,outputs.open("wb") as out:
            subprocess.run([worker,name],stdin=src,stdout=out,check=True)
        subprocess.run(["cmp",outputs,folder/f"{name}.expected"],check=True)
    if not changed or (name=="tours" and changed!=6*213480-1087043):
        raise ValueError("Unexpected number of unused draws")
    print(f"PASS {name} {changed} unused draws changed across {affected} sessions")


if __name__=="__main__":
    challenge("tours")
    challenge("split")
