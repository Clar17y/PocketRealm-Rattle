"""Cross-check the joined APIs and reconstruct the first signed-zero failure."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
sys.path.insert(0,str(ROOT))
from paired import records
from power.model import BIAS,EXPONENTS,MAXIMUM,MINIMUM,bits,real

DATA = ROOT / "ordered/curves"
MINUS_ZERO = 1<<63


def cumulative(turns,rate):
    if not turns or rate<=0:
        return 0.0
    if rate>=1:
        return 1.0
    x = 1-rate
    return 1-(x*x if turns==2 else math.pow(x,turns))


def estimate(row,wrong_override=False):
    n,exit_rate,numeric,sp,spawn,tp,site,rp,resource,cp,cache,lp,legacy = row
    spawn = real(spawn) if sp else 1.0
    site = real(site) if tp and not numeric else 1.0
    resource = real(resource) if rp and not numeric else 1.0
    if bool(numeric)!=wrong_override:
        cp,cache = lp,legacy
    rates = [0.005*spawn,0.0015*spawn*site,0.0005*resource,real(cache) if cp else 0.0002,real(exit_rate)]
    return [n,*(bits(cumulative(n,p)) for p in rates),bits(n*rates[0]),bits(n*rates[1])]


def finite(word,default):
    x = real(word)
    return x if math.isfinite(x) else default


def hit(row,original=False):
    m,h,a,present,supplied,generated = row
    x = max(1.0,finite(h,1.0))
    y = max(0.0,finite(a,0.0))
    chosen = supplied if present else generated
    draw = max(0.0,min(1.0,finite(chosen,0.0)))
    prob = 1/(1+math.pow((y+BIAS[m])/x,EXPONENTS[m]))
    chance = max(MINIMUM[m],min(MAXIMUM[m],prob))
    # Version one used maximum with the input second and preserved its sign at equality.
    if original:
        if a==MINUS_ZERO:
            y = -0.0
        if chosen==MINUS_ZERO:
            draw = -0.0
    return [bits(x),bits(y),bits(chance),bits(draw),int(draw<chance),1-present]


def compare():
    count = avoid = roll = both = 0
    old_digest = sha256()
    for i,row,answer in records(DATA,"scores"):
        current = hit(row)
        if current!=answer:
            raise ValueError(f"Hit difference at {i}")
        prior = hit(row,True)
        old_digest.update(("\t".join(map(str,[i,*prior]))+"\n").encode("ascii"))
        a,r = prior[1]!=current[1],prior[3]!=current[3]
        count += int(a or r)
        avoid += int(a)
        roll += int(r)
        both += int(a and r)
    for j,row,answer in records(DATA,"prior"):
        if hit(row)!=answer:
            raise ValueError(f"Earlier hit difference at {j}")
    for k,(n,p),answer in records(DATA,"cumulative"):
        if [bits(cumulative(n,real(p)))]!=answer:
            raise ValueError(f"Cumulative difference at {k}")
    swaps = changed_other = 0
    for m,row,answer in records(DATA,"estimate"):
        if estimate(row)!=answer:
            raise ValueError(f"Estimate difference at {m}")
        changed = estimate(row,True)
        swaps += int(changed[4]!=answer[4])
        changed_other += int(changed[:4]+changed[5:]!=answer[:4]+answer[5:])
    if (i,j,k,m)!=(50000,800000,200098,100000) or changed_other:
        raise ValueError("Incorrect totals or override isolation")
    return dict(scores=i,prior=j,cumulative=k,estimates=m,mismatches=0,swapped_cache=swaps,
                v1=dict(count=count,avoid=avoid,roll=roll,both=both,sha256=old_digest.hexdigest()))


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
