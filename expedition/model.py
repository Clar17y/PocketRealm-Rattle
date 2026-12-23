"""Forward shuffle and cursor model, independent of the inverse Rattle queries."""
from collections import Counter
from pathlib import Path
from struct import pack,unpack
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/expedition"
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

COMPOSITION = ((0,0,0,1),(0,0,0,1,2),(0,0,0,1,1,2,3))
COUNTS = ((4,3,3,3,1),(5,4,4,4,1),(5,4,4,4,1))


def number(x):
    return unpack(">d",pack(">Q",x))[0]


def generator(tier,tape):
    rooms = list(COMPOSITION[tier])
    used = 0
    for i in range(len(rooms)-1,0,-1):
        target = int(number(tape[used])*(i+1))
        rooms[i],rooms[target] = rooms[target],rooms[i]
        used += 1
    rooms.append(4)
    record = []
    for kind in rooms:
        count = COUNTS[tier][kind]
        record.extend((kind,count,int(kind==3)))
        for pos in range(count):
            if kind==4:
                record.append(7)
            elif kind==2 and pos==0:
                record.append(4)
            else:
                # A two-entry array changes at exactly one half.
                record.append((0,2,5,0)[kind]+int(tape[used]>=0x3fe0000000000000))
                used += 1
    if used != len(tape):
        raise ValueError("Draw count mismatch")
    return tuple(rooms),[len(rooms),used,*record]


def compare():
    counts = Counter()
    draws = changes = 0
    multiplicities = [[Counter() for _ in range(4)] for _ in range(3)]
    for i,(tier,theme,*tape),out in records(DATA,"layout"):
        order,result = generator(tier,tape)
        if result != out:
            raise ValueError(f"Layout mismatch at {i}")
        draws += len(tape)
        counts["layout"] += 1
        if i<=20736:
            multiplicities[tier][theme][order] += 1
    for tier,counters in enumerate(multiplicities):
        for counter in counters:
            if len(counter) != (4,20,420)[tier] or set(counter.values()) != {(6,6,12)[tier]}:
                raise ValueError(f"Incorrect permutation coverage for tier {tier}")
    for i,(hp,cap,current,linked),out in records(DATA,"phase"):
        stage = current
        for phase,divider in ((3,4),(2,2)):
            if hp*divider<=cap and (not linked or current!=phase):
                stage = phase
                break
        if out != [stage]:
            raise ValueError(f"Phase mismatch at {i}")
        copied = 3 if 4*hp<=cap else 2 if 2*hp<=cap else current
        changes += int(copied != stage)
        counts["phase"] += 1
    if counts != dict(layout=24000,phase=100000):
        raise ValueError("Unexpected coverage")
    return dict(counts=counts,mismatches=0,draws=draws,phase_identity_changes=changes,
                order_counts=[len(x[0]) for x in multiplicities])


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
