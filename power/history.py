"""Remove all saved powers from the input columns of the original pinned replays."""
from pathlib import Path
from shutil import copyfile
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

DATA = ROOT / "ordered/power"


def write(file, fields):
    file.write("\t".join(map(str,fields))+"\n")


def prepare():
    # The ordinary score, roll and benchmark columns are identical. Each
    # directed roll is a separate request, with no chance or power field.
    for suffix in ("in","expected"):
        copyfile(ROOT / f"ordered/accuracy/hit.{suffix}", DATA / f"hit.{suffix}")
    with ((DATA / "prior.expected").open("w",newline="") as expected,
          (DATA / "probes.in").open("w",newline="") as inputs,
          (DATA / "probes.expected").open("w",newline="") as probes):
        for i,row,answer in records(ROOT / "ordered/accuracy","recorded"):
            mode,hit,avoid,_,power,*directed = row
            write(expected,[i,*answer[:7],power])
            for j,(roll,flag) in enumerate(zip(directed,answer[7:],strict=True),1):
                index = 3*(i-1)+j
                write(inputs,[index,mode,hit,avoid,roll])
                write(probes,[index,*answer[:2],roll,flag])
    copyfile(DATA / "hit.in",DATA / "prior.in")
    with ((DATA / "curve.in").open("w",newline="") as inputs,
          (DATA / "curve.expected").open("w",newline="") as answers):
        for i,(turns,rate,power),answer in records(ROOT / "ordered/exploration","curve"):
            write(inputs,[i,turns,rate])
            write(answers,[i,*answer,power])


if __name__=="__main__":
    prepare()
