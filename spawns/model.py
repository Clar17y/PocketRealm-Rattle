"""Compare each candidate position and every weighted draw using a separate scan."""
from fractions import Fraction
from pathlib import Path
from struct import pack,unpack
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/spawns"
sys.path.insert(0,str(ROOT / "measure"))
from paired import records


def value(x):
    return unpack(">d",pack(">Q",x))[0]


def bits(x):
    return unpack(">Q",pack(">d",x))[0]


def shift(selected,low,high,draw):
    if not high:
        return selected,0
    offset = sum(draw >= edge for edge in (0.1,0.25,0.75,0.9))-2
    target = selected + offset
    return (selected if target < low else min(target,high)),1


def weighted(items,draw,strict=False):
    # Explicit binary64 additions. Python's built-in sum can compensate
    # the error, which would change the pinned left-to-right accumulation.
    total = 0.0
    for _,_,weight in items:
        total += max(0,weight)
    if total == 0:
        return [len(items),0,0,0],0.0
    roll = draw*total
    for i,_,weight in items:
        roll -= max(0,weight)
        if roll < 0 or (not strict and roll == 0):
            break
    return [len(items),bits(total),i,1],roll


def boost(items,highest):
    multiple = len({t for _,t,_ in items})>1
    return [(i,t,2*w if multiple and t==highest else w) for i,t,w in items]


def group(row):
    progress,a,b,tiers = row[:4]
    end = 4+2*tiers
    config = dict(zip(row[4:end:2],map(value,row[5:end:2]),strict=True))
    if len(config) != tiers or len(row) != end+1+2*row[end]:
        raise ValueError("Malformed tier list")
    original = [(i,k,value(w)) for i,(k,w) in enumerate(zip(row[end+1::2],row[end+2::2],strict=True),1)]
    eligible = {t for t,h in config.items() if h <= value(progress)}
    current = max(eligible,default=0)
    target,used = shift(current,min(config,default=0),max(config,default=0),value(a))
    retained = boost([m for m in original if m[1] in eligible],current)
    direct_tiers = {m[1] for m in original}
    direct_key = target if target in direct_tiers else current if current in direct_tiers else 0
    direct = [m for m in original if not direct_key or m[1]==direct_key]
    direct = boost(direct,max((m[1] for m in direct),default=0))
    ambush_key = max((m[1] for m in retained if m[1] <= target),default=0)
    ambush = [m for m in retained if not ambush_key or m[1]==ambush_key]
    draw = value(b if used else a)
    d,_ = weighted(direct,draw)
    x,_ = weighted(ambush,draw)
    d[3] += used
    x[3] += used if retained else 0
    fields = [current,target,used,len(retained)]
    for i,_,w in retained:
        fields.extend((i,bits(w)))
    locked = d[2] != 0 and original[d[2]-1][1] not in eligible
    return fields+d+x,locked


def compare():
    sizes = {}
    clipped = underflow = fallback = strict_changes = locked = different = 0
    example = None
    for i,row,out in records(DATA,"shift"):
        k,l,h,d = row
        if list(shift(k,l,h,value(d))) != out:
            raise ValueError(f"Shift {i}")
        sizes["shift"] = i
    for i,row,out in records(DATA,"pool"):
        result,unavailable = group(row)
        if result != out:
            raise ValueError(f"Pool {i}")
        locked += int(unavailable)
        different += int(result[-6]!=result[-2])
        sizes["pool"] = i
    for i,(n,d,*weights),out in records(DATA,"pick"):
        draw = value(d)
        items = [(k,0,value(w)) for k,w in enumerate(weights,1)]
        result,left = weighted(items,draw)
        if n != len(items) or result[2:] != out:
            raise ValueError(f"Pick {i}")
        strict_changes += int(weighted(items,draw,True)[0][2] != out[0])
        if out[0] and items[out[0]-1][2] <= 0:
            clipped += 1
            if draw and left>0:
                fallback += 1
                if example is None or n < len(example["weights"]):
                    # Check all operations on the example with exact fractions
                    # rounded at the same boundaries, including the final residue.
                    values = [w for _,_,w in items]
                    total = 0.0
                    for w in values:
                        total = float(Fraction(total)+Fraction(max(0,w)))
                    rem = float(Fraction(total)*Fraction(draw))
                    for w in values:
                        rem = float(Fraction(rem)-Fraction(max(0,w)))
                    if rem != left or out[0] != n:
                        raise ValueError("Incorrect fallthrough")
                    example = dict(id=i,weights=values,draw=draw,total=total,remaining=rem,index=n)
            elif draw:
                if draw*value(result[1]) != 0:
                    raise ValueError("Unexplained zero-weight choice")
                underflow += 1
        sizes["pick"] = i
    if sizes != dict(shift=1176,pool=50000,pick=100000):
        raise ValueError("Wrong sample counts")
    return dict(counts=sizes,mismatches=0,direct_without_unlock=locked,different=different,
                strict_changes=strict_changes,nonpositive=clipped,underflow=underflow,
                fallthrough=fallback,example=example)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
