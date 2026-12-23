"""Apply the earlier integer-fraction condition model to each ordered state record."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/participants"
sys.path.insert(0,str(ROOT))
from actions.model import choose,flags
from measure.paired import records
from measure.ieee import bits,rounded


def project(stats,slots,effects,old):
    turn,hp,_,stamina,_,mana,_ = stats
    if not hp:
        return old
    k,resource,limit,a,ak,asc,amc,b,bk,bsc,bmc = slots[(turn-1)%len(slots)]
    at = 1+resource*2
    pin,met = flags([k,*stats[at:at+2],limit,len(effects),*effects])[-2:]
    _,intended,actual,_,exhausted,reason,other = choose([
        turn,len(slots),k,met,pin,int(b!=0),stamina,mana,ak,asc,amc,bk,bsc,bmc])
    resolved = [a,b,1][actual]
    requested = [a,b][intended]
    definition = requested if [ak,bk][intended] else resolved
    return [resolved,exhausted,resolved,requested,definition,reason,[0,a,b][other]]


def compare():
    people = stale = reordered = changed_id = lost_pin = unknown = 0
    for i,row,answer in records(DATA,"party"):
        count = row[0]
        calculated = [count]
        offset = 1
        for _ in range(count):
            stats = row[offset:offset+7]
            before = row[offset+7:offset+14]
            n,m = row[offset+14:offset+16]
            offset += 16
            slots = [row[p:p+11] for p in range(offset,offset+11*n,11)]
            offset += 11*n
            effects = row[offset:offset+m]
            offset += m
            result = project(stats,slots,effects,before)
            calculated.extend(result)
            people += 1
            if not stats[1]:
                stale += int(any(before))
                continue
            sorted_result = project(stats,slots[::-1],effects,before)
            reordered += int(sorted_result!=result)
            changed_id += int(sorted_result[0]!=result[0])
            lost_pin += int(result[0]==1 and not result[1] and project(
                stats,slots,[mask & ~32 for mask in effects],before)!=result)
            unknown += int(result[3]!=result[4])
        if offset!=len(row) or calculated!=answer:
            raise ValueError(f"Different participant states at group {i}")
    fixed = list(records(DATA,"fallback"))
    labels = ["defend","Defend","Brace for impact. Reduces incoming damage. Free fallback when out of resources.",
              "defend","defensive","weapon"]
    body = list("".join(labels).encode("ascii"))
    if fixed!=[(1,[0],[*body,0,0,bits(rounded(35,100))])]:
        raise ValueError("Fallback bytes, cost or reduction changed")
    return dict(groups=i,actors=people,mismatches=0,stale=stale,missing_definition=unknown,
                sorted_changes=reordered,sorted_action_changes=changed_id,without_pin_changes=lost_pin,
                fallback_bytes=len(body))


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
