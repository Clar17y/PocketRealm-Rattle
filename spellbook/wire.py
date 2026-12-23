"""Check full input bounds independently of the step and buffer proofs."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "bazel-bin/spellbook/replay/replay"


def run(row):
    text = "\t".join(map(str,row))+"\n"
    return subprocess.run([WORKER,"list"],input=text.encode("ascii"),capture_output=True,timeout=10)


def main():
    with (ROOT/"ordered/spellbook/list.in").open(encoding="ascii") as f:
        rows = [list(map(int,next(f).split())) for _ in range(4)]
    valid = [1,*rows[-1][1:]]
    output = run(valid)
    with (ROOT/"ordered/spellbook/list.expected").open(encoding="ascii") as f:
        expected = [list(map(int,next(f).split())) for _ in range(4)][-1]
    if output.returncode or list(map(int,output.stdout.split())) != [1,*expected[1:]] or expected[12:14]!=[178,1]:
        raise ValueError("Full capacity example changed")
    row = rows[0]
    cases = [row[:-1], row+[0], row[:12]+[129]+[1,1]*129]
    for i,v in ((0,2),(0,"01"),(1,11),(2,-1),(3,1000001),(7,""),(9,"+1"),(10,2),
                (11,1000001),(13,1000001),(14,1000001)):
        change = row.copy()
        change[i] = v
        cases.append(change)
    for i,changes in enumerate(cases):
        bad = run(changes)
        if bad.returncode == 0 or bad.stdout:
            raise ValueError(f"Invalid list {i} accepted or produced output")
    print(f"PASS maximal 178-spell output and {len(cases)} refused requests")


if __name__=="__main__":
    main()
