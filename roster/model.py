"""Rebuild the retained prefix from sorted unlocks and apply the game travel fallback."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from measure.paired import records
from spawns.model import bits, boost, value, weighted

DATA = ROOT / "ordered/roster"


def solve(row):
    p, d, nt = row[:3]
    end = 3+nt*2
    config = dict(zip(row[3:end:2], map(value,row[4:end:2]), strict=True))
    if nt != len(config) or len(row) != end+1+row[end]*2:
        raise ValueError("Inconsistent tier or mob count")
    unlocked = sorted(k for k,t in config.items() if value(p) >= t)
    high = unlocked[-1] if unlocked else 0
    pairs = zip(row[end+1::2], map(value,row[end+2::2]), strict=True)
    mobs = [(i,k,w) for i,(k,w) in enumerate(pairs,1) if k in unlocked]
    kept = boost(mobs,high)
    (count,total,picked,used),_ = weighted(kept,value(d))
    ids = [m[0] for m in kept]
    hit = ids.index(picked)+1 if picked else 0
    result = [high,count,total,hit,picked or (ids[0] if ids else 0),used]
    for i,_,weight in kept:
        result.extend((i,bits(weight)))
    alternative = boost(mobs, max((m[1] for m in mobs), default=0))
    return result, alternative != kept, not any(m[1]==high for m in kept)


def compare():
    empty = fallback = nonfirst = missing = retained = boosted_lower = 0
    locked = originals = avoided = 0
    for i,row,out in records(DATA,"trip"):
        result, different, no_top = solve(row)
        if result != out:
            raise ValueError(f"Travel result differs at row {i}")
        _,n,_,hit,chosen,used = out[:6]
        mob_count = row[3+2*row[2]]
        originals += mob_count
        if not out[0]:
            locked += 1
            avoided += mob_count
        retained += n
        empty += not n
        fallback += n > 0 and not used
        nonfirst += chosen > 1 and not hit
        missing += n > 0 and no_top
        boosted_lower += different
    trips = i
    changed = zeros = 0
    for i,row,out in records(DATA,"edge"):
        if solve(row)[0] != out:
            raise ValueError(f"Changed supplemental output at {i}")
        zeros += sum(x == 1<<63 for x in out[7::2])
        if i <= 131072:
            # These midpoints have a power-of-two denominator, and products
            # by 2 or 3 are exactly representable. Integer comparisons suffice.
            j, side = divmod(i-1,2)
            numerator = 2*j+1
            expected = 1 if numerator*(3-side) <= 131072 else 2
            if (row[1] != bits(numerator/131072) or row[0] != bits(50.0)-1+side
                    or out != [2+side,2,bits(3-side),expected,expected,1,1,bits(1),2,bits(2-side)]):
                raise ValueError(f"Unexpected paired case at {i}")
            if side:
                changed += old != expected
            else:
                old = expected
    return dict(trips=trips, edges=i, retained=retained, empty=empty, fallback=fallback,
                no_unlocked=locked, mobs=originals, shortcut_mobs=avoided,
                fallback_after_exclusion=nonfirst, missing_top=missing, changed=changed,
                altered_by_promoting_lower=boosted_lower, negative_zero_weights=zeros, mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
