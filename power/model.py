"""Check the two projections against the host math library and Node's square rule."""
import json
import math
from pathlib import Path
from struct import pack,unpack
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

DATA = ROOT / "ordered/power"
EXPONENTS = (2.4,1.5,1.8,1.35)
MINIMUM = (0.10,0.25,0.20,0.35)
MAXIMUM = (0.95,0.95,0.95,0.98)
BIAS = (5,3,3,4)


def real(word):
    return unpack(">d",pack(">Q",word))[0]


def bits(value):
    return unpack(">Q",pack(">d",value))[0]


def compare():
    counts = {}
    square_exceptions = {}
    examples = {}
    for name in ("prior","fresh","curve","forecast","raw"):
        powered = differences = unspecialized = 0
        for i,row,expected in records(DATA,name):
            if name in ("prior","fresh"):
                mode,h,a,r = row
                hit,avoid = max(1,real(h)),max(0,real(a))
                base,exponent = (avoid+BIAS[mode])/hit,EXPONENTS[mode]
            elif name in ("curve","forecast"):
                n,encoded = row
                p = real(encoded)
                kind = 0 if n==0 or p<=0 else 1 if p>=1 else 2
                base,exponent = 1-p,n
                if kind!=2:
                    if expected!=[kind,bits(base),bits(n),bits(kind),0]:
                        raise ValueError(f"Unexpected direct return at {name} {i}")
                    continue
            else:
                word,code = row
                base,exponent = real(word),EXPONENTS[code] if code<4 else code-3
            powered += 1
            plain = math.pow(base,exponent)
            value = base*base if exponent==2 else plain
            if bits(value)!=bits(plain):
                unspecialized += 1
                square_exceptions.setdefault(name,dict(id=i,base=base,square=value,pow=plain))
            if name in ("prior","fresh"):
                chance = max(MINIMUM[mode],min(MAXIMUM[mode],1/(1+value)))
                roll = max(0,min(1,real(r)))
                result = [bits(hit),bits(avoid),bits(base),bits(exponent),bits(chance),
                          bits(roll),int(roll<chance),bits(value)]
            elif name in ("curve","forecast"):
                result = [2,bits(base),bits(n),bits(1-value),bits(value)]
            else:
                result = [bits(value)]
            if result!=expected:
                differences += 1
                examples.setdefault(name,dict(id=i,base=base,exponent=exponent,host=result,node=expected))
        counts[name] = dict(rows=i,computed=powered,squares_differ=unspecialized,differences=differences)
    return dict(counts=counts,squares=square_exceptions,examples=examples)


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
