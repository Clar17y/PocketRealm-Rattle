"""Check integer and binary64 arithmetic around the recorded V8 power."""
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/accuracy"
sys.path.insert(0, str(ROOT))
from measure.ieee import ONE, add, bits, decode, rounded

# Compare finite binary64 values by signed magnitude, with a single zero.
SIGN = 1 << 63
ONE_BITS = bits(ONE)
UNIT_TOP = bits(rounded(999999999, 1000000000))
CURVES = [(5,12,5,10,95), (3,3,2,25,95), (3,9,5,20,95), (4,27,20,35,98)]


def signed(raw):
    return -(raw-SIGN) if raw >= SIGN else raw


def clamp(x, lower, upper):
    n = max(signed(lower), min(signed(upper), signed(x)))
    return n if n >= 0 else SIGN-n


def records(name):
    with (DATA / f"{name}.in").open("rb") as src, (DATA / f"{name}.expected").open("rb") as out:
        for i, (a,b) in enumerate(zip_longest(src,out),1):
            if not a or not b:
                raise ValueError(f"Bad {name} length")
            j,*row = map(int,a.split())
            k,*answer = map(int,b.split())
            if i != j or i != k:
                raise ValueError(f"Bad {name} row ID")
            yield i,row,answer


def chance(mode, power):
    low,high = CURVES[mode][-2:]
    n,d = add(ONE, decode(power))
    return clamp(bits(rounded(d,n)), bits(rounded(low,100)), bits(rounded(high,100)))


def prepared(m,h,a):
    bias,n,d,_,_ = CURVES[m]
    x,y = max(ONE_BITS,signed(h)), max(0,signed(a))
    p,q = add(decode(y), (bias,1))
    u,v = decode(x)
    return [x, y, bits(rounded(p*v,q*u)), bits(rounded(n,d))]


def compare():
    n = count = 0
    landed = 0
    for (n,line,out), (j,sample,timed) in zip(records("recorded"),records("hit"),strict=True):
        m,h,a,r,power,below,equal,above = line
        fields = prepared(m,h,a)
        p = chance(m,power)
        roll = clamp(r,0,ONE_BITS)
        flags = [int(x < p) for x in (roll,below,equal,above)]
        if j != n or sample != line[:4] or timed != [*fields[:2],roll,flags[0]]:
            raise ValueError(f"Decision projection mismatch at {n}")
        if [below,equal,above] != [p-1,p,p+1] or out != [*fields,p,roll,*flags]:
            raise ValueError(f"Recorded power replay mismatch at {n}")
        landed += flags[0]
    used = inverted = 0
    for count,line,out in records("utility"):
        x,lo,hi,supplied,val,gen = line
        result = clamp(val,0,UNIT_TOP) if supplied else gen
        expected = [clamp(x,lo,hi),result,1-supplied,max(ONE_BITS,signed(x)),max(0,signed(lo)),ONE_BITS,0,1]
        if out != expected:
            raise ValueError(f"Utility mismatch at {count}")
        used += 1-supplied
        inverted += signed(lo) > signed(hi)
    if (n,count) != (200000,59895):
        raise ValueError("Unexpected fixture size")
    return dict(rows=n,rolls=4*n,landed=landed,utility=count,unit_draws=used,
                inverted=inverted,recorded_mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
