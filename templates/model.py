"""Independent dictionary model for monster action projection and slot collisions."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/templates"
sys.path.insert(0,str(ROOT))
from damage.model import mob
from measure.paired import records


def action(row):
    d,p,h,e,s,m,t = row
    heal = h if p else 0
    attack = int(d != 0)
    effect = int(e == 2)
    channel = int(bool(heal) or (e != 0 and not attack))
    return [2 if attack else int(heal != 0),attack,attack,attack,p,heal,channel,effect,s*effect,
            m*effect,t*effect,int(effect and m > 1<<63),1,0,0]


def rotation(row):
    turn,n,*entries = row
    if len(entries) != 2*n:
        raise ValueError("Bad spell count")
    by_round = {}
    by_key = {}
    for i,(r,k) in enumerate(zip(entries[::2],entries[1::2],strict=True),1):
        by_round.setdefault(r,(i,k))
        by_key[k] = i
    size = max(by_round,default=1)
    pos = (turn-1)%size + 1 if size else 0
    first,key = by_round.get(pos,(0,0)) if pos else (0,0)
    return [size,pos,first,key,by_key.get(key,0)]


def name(row):
    n,*chars = row
    if n != len(chars) or n>256:
        raise ValueError("Bad name length")
    lower = bytes(chars).lower()
    return [n,*(x if chr(x).isalnum() else 95 for x in lower)]


def compare():
    counts = {}
    replaced = empty_channel = 0
    for key,fn in (("definition",action),("rotation",rotation),("name",name),("mob",mob)):
        for i,row,out in records(DATA,key):
            if out != fn(row):
                raise ValueError(f"{key} mismatch on {i}")
            counts[key] = i
            if key == "rotation":
                replaced += int(out[2] != out[4])
            if key == "definition":
                empty_channel += int(row[3]==1 and not row[0] and not out[5] and out[6])
    if counts != dict(definition=60000, rotation=30001, name=4230, mob=20000):
        raise ValueError("Unexpected row counts")
    return dict(counts=counts,mismatches=0,replaced=replaced,empty_channel=empty_channel)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
