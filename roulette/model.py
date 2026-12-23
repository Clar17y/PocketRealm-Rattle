"""Check canonical number sets, validation precedence and virtual balances."""
import json
from pathlib import Path
from struct import pack,unpack
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/roulette"
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

RED = {1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36}
POSITIVE = set(range(1,37))
EVEN = {n for n in POSITIVE if n%2==0}
FIXED = {2:RED, 3:POSITIVE-RED, 4:POSITIVE-EVEN, 5:EVEN}
GRID = [[3*j+i for i in (1,2,3)] for j in range(12)]
PAIRS = {(0,k) for k in GRID[0]}
CORNERS = set()
for r,row in enumerate(GRID):
    PAIRS.update(zip(row,row[1:]))
    if r:
        PAIRS.update(zip(GRID[r-1],row,strict=True))
        CORNERS.update(tuple(GRID[r-1][i:i+2]+row[i:i+2]) for i in (0,1))


def check(row):
    k,amount,integer,shape,a,b,c,d,slot = row
    err = 0
    covered = set()
    if not integer or not amount:
        err = 1
    elif amount > 1000:
        err = 2
    elif k==0:
        covered = {a}
        err = 3 if a>36 else 0
    elif k==1:
        covered = {a,b}
        err = 4 if not shape else 0 if tuple(sorted((a,b))) in PAIRS else 5
    elif k in FIXED:
        covered = FIXED[k]
    elif k in (6,7):
        if a not in (1,2,3):
            err = k
        elif k==6:
            covered = set(range(12*a-11,12*a+1))
        else:
            covered = {x[a-1] for x in GRID}
    elif k==8:
        covered = {a,b,c,d}
        err = 8 if not shape else 0 if tuple(sorted((a,b,c,d))) in CORNERS else 9
    else:
        err = 10
    color = 0 if not slot else 1 if slot in RED else 2
    won = not err and slot in covered
    gross = amount*(36//len(covered)) if won else 0
    return [err,color,int(won),gross]


def compare():
    sizes = {}
    wins = differences = 0
    witness = None
    for i,row,out in records(DATA,"bet"):
        if out != check(row):
            raise ValueError(f"Bet mismatch at {i}")
        wins += out[2]
        sizes["bet"] = i
    for i,(reason,t,gold,stake,used),out in records(DATA,"ledger"):
        gate = next((code for failed,code in [(reason!=0,reason),(t>=50000,11),
                    (gold<stake,12),(used>=12,13)] if failed),0)
        if out != [gate,gold if gate else gold-stake]:
            raise ValueError(f"Admission mismatch at {i}")
        sizes["ledger"] = i
    for i,(raw,),out in records(DATA,"spin"):
        draw = unpack(">d",pack(">Q",raw))[0]
        n,d = draw.as_integer_ratio()
        reference = int(draw*37)
        exact = n*37//d
        if out != [reference]:
            raise ValueError(f"Spin mismatch at {i}")
        if exact != reference:
            differences += 1
            if witness is None:
                witness = dict(id=i,draw=draw,binary64=reference,rational=exact)
        sizes["spin"] = i
    if sizes != dict(bet=120000,ledger=19200,spin=100000):
        raise ValueError("Unexpected coverage")
    return dict(counts=sizes,mismatches=0,wins=wins,pairs=len(PAIRS),corners=len(CORNERS),
                exact_changes=differences,example=witness)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
