"""Independently build the ordered list by overlaying a dictionary of base rounds."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from measure.paired import records
from prefixes.model import bits, stats, PATTERNS, damage, schedule

DATA = ROOT / "ordered/spellbook"
EDGES = [0,100,115,123,131,135,141,146,149,153,154,156]
CENTRES = [bits((a+b)/312) for a,b in zip(EDGES,EDGES[1:])]


def compare():
    raw = produced = longest = moved = duplicate = hidden = no_schedule = 0
    unprefixed = collisions = generated = invalid = late = 0
    for i,row,answer in records(DATA,"list"):
        k,level,n = row[0],row[10],row[11]
        if len(row)!=12+2*n or n>128:
            raise ValueError(f"Incorrect input length at {i}")
        raw += n
        result,_ = stats([CENTRES[k],*row[1:10]])
        if result[0]!=k:
            raise ValueError("Wrong prefix interval")
        original = [(r,j,d) for j,(r,d) in enumerate(zip(row[12::2],row[13::2],strict=True),1)]
        emitted = original
        if k:
            valid = [item for item in original if item[0]>0]
            invalid += len(original)-len(valid)
            first = {item[0]:item for item in reversed(valid)}
            last = {item[0]:item for item in valid}
            duplicate += len(valid)-len(first)
            if k in PATTERNS:
                start,gap,formula,multiplier = PATTERNS[k]
                amount = damage(formula,result[6],result[7],multiplier)
                for r in schedule(start,gap):
                    generated += 1
                    collisions += r in first
                    first[r] = last[r] = (r,0,amount)
            elif sorted(first.values())!=original:
                no_schedule += 1
            hidden += last!=first
            emitted = sorted(first.values())
        else:
            unprefixed += n
        late += sum(r>100 for r,_,_ in emitted)
        moved += emitted!=original
        produced += len(emitted)
        longest = max(longest,len(emitted))
        expected = [*result[1:10],level,result[10],len(emitted),1,*(v for triple in emitted for v in triple)]
        if len(emitted)>n+50 or expected!=answer:
            raise ValueError(f"Wrong stats, order or source at {i}")
    return dict(rows=i,input=raw,output=produced,longest=longest,preserved=unprefixed,
                wins=collisions,generated=generated,duplicates=duplicate,rawZero=invalid,changes=moved,
                keep_last_changes=hidden,changed_without_generated=no_schedule,after_100=late,mismatches=0)


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
