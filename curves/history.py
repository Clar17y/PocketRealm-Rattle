"""Reissue the original hit and preview requests without precomputed powers or chances."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

DATA = ROOT / "ordered/curves"


def write(dst,*fields):
    dst.write("\t".join(map(str,fields))+"\n")


def generate():
    with ((DATA / "prior.in").open("w",newline="") as inputs,
          (DATA / "prior.expected").open("w",newline="") as answers):
        for i,row,result in records(ROOT / "ordered/accuracy","recorded"):
            mode,h,a,draw,_,*directed = row
            hit,avoid,_,_,chance,roll,landed,*flags = result
            for j,(r,did_hit) in enumerate(zip([draw,*directed],[landed,*flags],strict=True)):
                index = 4*(i-1)+j+1
                write(inputs,index,mode,h,a,1,r,0)
                write(answers,index,hit,avoid,chance,r if j else roll,did_hit,0)
    with ((DATA / "cumulative.in").open("w",newline="") as inputs,
          (DATA / "cumulative.expected").open("w",newline="") as answers):
        for i,(n,rate,_),result in records(ROOT / "ordered/exploration","curve"):
            write(inputs,i,n,rate)
            write(answers,i,result[-1])


if __name__=="__main__":
    generate()
