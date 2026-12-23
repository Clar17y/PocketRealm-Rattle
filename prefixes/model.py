"""Independent binary64 and integer controls for prefixes and spells."""
from pathlib import Path
from struct import pack,unpack
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/prefixes"
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

# HP, accuracy, physical and magic defence, evasion, both damage bounds, XP, drop.
TABLE = [
    [100,100,100,100,100,100,100,100,100],
    [60,80,70,70,100,70,70,60,80],
    [80,100,50,50,50,100,100,90,100],
    [150,100,130,130,100,110,110,130,120],
    [200,100,120,120,50,130,130,160,130],
    [80,100,80,80,200,95,95,120,100],
    [120,140,90,90,100,140,140,140,120],
    [100,80,80,130,100,80,80,150,130],
    [110,100,100,100,100,100,100,130,120],
    [150,130,130,130,130,130,130,200,200],
    [70,100,50,150,300,60,60,170,150],
]
PATTERNS = {7:(3,3,2,1.2), 8:(2,4,1,0.9), 10:(2,2,2,0.8)}


def value(raw):
    return unpack(">d",pack(">Q",raw))[0]


def bits(x):
    return unpack(">Q",pack(">d",x))[0]


def damage(k,lo,hi,m):
    return max(1,int([lo,hi,(lo+hi)//2][k]*m))


def schedule(first,step):
    return range(first,101,step) if first and step else range(0)


def stats(row):
    draw,*raw,magic = row
    # The cutoffs are integers and the product rounds before comparison.
    product = value(draw)*156
    k = sum(product >= x for x in [100,115,123,131,135,141,146,149,153,154])
    actual,exact = raw[:],raw[:]
    if k:
        for i,(n,percent) in enumerate(zip(raw,TABLE[k][:8],strict=True)):
            floor = int(i in (0,5,6,7))
            actual[i] = max(floor,int(n*(percent/100)))
            exact[i] = max(floor,n*percent//100)
        actual[6] = max(actual[5],actual[6])
        exact[6] = max(exact[5],exact[6])
    pattern = [0,0,0,0]
    if k in PATTERNS:
        first,gap,formula,multiplier = PATTERNS[k]
        rounds = schedule(first,gap)
        pattern = [len(rounds),rounds[0],rounds[-1],damage(formula,actual[5],actual[6],multiplier)]
    result = [k,*actual,int(magic or k in (7,10)),bits(TABLE[k][8]/100),*pattern]
    return result,sum(x!=y for x,y in zip(actual,exact,strict=True))


def compare():
    sizes = {}
    changes = rows = 0
    for i,row,out in records(DATA,"stats"):
        result,n = stats(row)
        if result != out:
            raise ValueError(f"Stats mismatch at {i}")
        changes += n
        rows += int(n>0)
        sizes["stats"] = i
    for i,row,out in records(DATA,"edge"):
        if stats(row)[0] != out:
            raise ValueError(f"Cutoff mismatch at {i}")
        sizes["edge"] = i
    for i,(first,gap,k,low,high,m,j),out in records(DATA,"spell"):
        turns = schedule(first,gap)
        result = [len(turns),turns[j],damage(k,low,high,value(m))] if j<len(turns) else [len(turns),0,0]
        if result != out:
            raise ValueError(f"Spell mismatch at {i}")
        sizes["spell"] = i
    for i,(k,q,n,*rounds),out in records(DATA,"query"):
        generated = k in PATTERNS and q in schedule(*PATTERNS[k][:2])
        index = rounds.index(q)+1 if not generated and q in rounds else 0
        if len(rounds)!=n or [int(generated),index]!=out:
            raise ValueError(f"Priority mismatch at {i}")
        sizes["query"] = i
    for i,row,out in records(DATA,"raid"):
        hp,acc,defence,ward,evasion,low,high,magic,hc,c,hd,d = row
        expected = [hp]*4+[acc,acc,defence,ward,0,evasion,low,high,10,magic,hc,c if hc else 0,hd,d if hd else 0]
        if expected != out:
            raise ValueError(f"Raid mismatch at {i}")
        sizes["raid"] = i
    if sizes != dict(stats=100000,edge=50,spell=50000,query=1031,raid=50000):
        raise ValueError("Unexpected counts")
    return dict(counts=sizes,mismatches=0,changed_fields=changes,changed_rows=rows)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
