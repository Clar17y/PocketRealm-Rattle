"""Rebuild the two-skill credits with integer-ratio arithmetic from the progression study."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from measure.paired import records
from progression.model import grant

DATA = ROOT / "ordered/windows"
WINDOW = 43200000


def history(row, mode=None):
    ca,cb,guild,shop,uses,ta,wa,tb,wb,n,*words = row
    if len(words) != 3*n:
        raise ValueError("Incorrect event count")
    balances = [wa,wb]
    anchors = [ta,tb]
    out = [24//12, *(7000 if k==0 else 10000 for k in (ca,cb)), n]
    for j in range(0,len(words),3):
        i,now,raw = words[j:j+3]
        last = anchors[i]
        available = int(uses>0)
        k = (ca,cb)[i]
        args = [k,0,1,balances[i],raw,guild,shop*available,0,1,0,last,now,0]
        if mode == "calendar":
            args[10:12] = [0, WINDOW if now//WINDOW != last//WINDOW else 0]
        r = grant(args)
        _,_,reset,factor,base,_,current,capped,boosted,_,_,_,character,*_ = r
        if reset:
            anchors[i] = last+((now-last)//WINDOW)*WINDOW if mode == "aligned" else now
        balances[i] = current
        spent = available if mode != "keep" or base else 0
        uses -= spent
        out.extend((reset,anchors[i],current,base,boosted,character,capped,spent,uses,factor))
    return [*out,anchors[0],balances[0],anchors[1],balances[1],uses]


def compare():
    different = dict(calendar=0,aligned=0,keep=0)
    totals = dict.fromkeys(different,0)
    events = charged = missed = raw_zero = factor_zero = no_extra = reset = overshoot = 0
    reasons = dict(zero_raw=0, capped_nonzero=0, rounded_nonzero=0)
    late = 0
    for i,row,out in records(DATA,"grants"):
        actual = history(row)
        if actual != out:
            raise ValueError(f"Incorrect rolling history at {i}")
        n = row[9]
        events += n
        anchors = [row[5],row[7]]
        for j in range(n):
            k = 4+10*j
            raw = row[12+3*j]
            spent = out[k+7]
            skill,now = row[10+3*j:12+3*j]
            if out[k]:
                late += now-anchors[skill]>WINDOW
                anchors[skill] = now
            if spent and not out[k+3]:
                key = "zero_raw" if not raw else "rounded_nonzero" if out[k+9] else "capped_nonzero"
                reasons[key] += 1
            reset += out[k]
            charged += spent
            missed += spent and out[k+3]==0
            raw_zero += spent and raw==0 and out[k+3]==0
            factor_zero += spent and out[k+9]==0 and out[k+3]==0
            no_extra += spent and out[k+4]==out[k+3]
            overshoot += out[k+3]>0 and out[k+2]>out[1+row[10+3*j]]
        for name in different:
            changed = history(row,name)
            different[name] += changed != out
            totals[name] += sum(changed[8:-5:10]) != sum(out[8:-5:10])
    return dict(rows=i,events=events,late=late,no_base_reasons=reasons,uses=charged,noBase=missed,zeroRaw=raw_zero,zeroEfficiency=factor_zero,
                reset=reset,overshoot=overshoot,noExtra=no_extra,mismatches=0,different=different,
                credited_totals=totals)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
