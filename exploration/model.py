"""Replay exploration as an ordered list of conditions over a single tape."""
from fractions import Fraction
import json
from pathlib import Path
from struct import pack, unpack
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/exploration"
sys.path.insert(0, str(ROOT / "measure"))
from paired import records


def value(raw):
    return unpack(">d",pack(">Q",raw))[0]


def bits(x):
    return unpack(">Q",pack(">d",x))[0]


def times(x,y):
    return float(Fraction(x)*Fraction(y))


def complement(x):
    return float(1-Fraction(x))


def rates(row):
    n,s,t,r,present,h,base,percent = row
    spawn,site,resource,cache,base,percent = map(value,(s,t,r,h,base,percent))
    progress = min(1,max(0,float(Fraction(float(Fraction(percent)-50))/50)))
    scale = float(1+Fraction(times(times(19,progress),progress)))
    exit_rate = times(max(0,base),scale)
    a = times(float(Fraction(1,200)),spawn)
    b = times(times(float(Fraction(3,2000)),spawn),site)
    chances = [a,b,times(float(Fraction(1,2000)),resource),
               cache if present else float(Fraction(1,5000)),exit_rate]
    return chances,[times(n,a),times(n,b)]


def replay(turns, chances, tape, fixed=False):
    active = [True]*4 + [chances[4]>0, True]
    cursor = 0
    masks = []
    for _ in range(turns):
        mask = 0
        for k,rate in enumerate(chances):
            if active[k]:
                if tape[cursor] < rate:
                    mask += 2**k
                    if k >= 4:
                        active[k] = False
                cursor += 1
            elif fixed:
                cursor += 1
        masks.append(mask)
    return [cursor,int(active[4]),int(active[5]),*masks]


def compare():
    counts = {}
    changed = shifts = first = turns = used = 0
    for i,row,out in records(DATA,"tours"):
        n = row[0]
        chances,_ = rates(row[:8])
        chances.append(float(Fraction(1,10000)))
        tape = list(map(value,row[8:]))
        if len(tape) != n*6 or replay(n,chances,tape) != out:
            raise ValueError(f"Tour mismatch at {i}")
        fixed = replay(n,chances,tape,True)
        if fixed[3:] != out[3:]:
            changed += 1
            first = first or i
            shifts += sum(a!=b for a,b in zip(fixed[3:],out[3:],strict=True))
        used += out[0]
        turns += n
        counts["tours"] = i
    for i,row,out in records(DATA,"travel"):
        n,*draws = row
        if n != len(draws) or out != [n,*(int(value(x) < 0.04) for x in draws)]:
            raise ValueError(f"Travel mismatch at {i}")
        counts["travel"] = i
    for i,row,out in records(DATA,"rates"):
        chances,amounts = rates(row)
        if out != [*map(bits,chances+amounts),int(chances[4]>0)]:
            raise ValueError(f"Rates mismatch at {i}")
        counts["rates"] = i
    for i,row,out in records(DATA,"validate"):
        n,integral = row
        reason = 1 if not integral else 2 if n<100 else 3 if n>2500 else 0
        if out != [reason]:
            raise ValueError(f"Validation mismatch at {i}")
        counts["validate"] = i
    vanished = 0
    for i,row,out in records(DATA,"curve"):
        n,raw,power = row
        p = value(raw)
        kind = 0 if n == 0 or p<=0 else 1 if p>=1 else 2
        result = complement(value(power)) if kind == 2 else kind
        if out != [kind,bits(complement(p)),bits(n),bits(result)] or (kind != 2 and power):
            raise ValueError(f"Recorded curve mismatch at {i}")
        vanished += int(kind == 2 and result == 0)
        counts["curve"] = i
    if counts != dict(tours=4096,travel=1024,rates=40000,validate=2512,curve=200098):
        raise ValueError("Wrong fixture counts")
    return dict(counts=counts,mismatches=0,turns=turns,used=used,fixed_changed_sessions=changed,
                fixed_changed_turns=shifts,first_fixed_difference=first,rounded_to_zero=vanished)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
