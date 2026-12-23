"""Round comparison over integer slots and fixed resource and damage rules."""
import json
from pathlib import Path
from hashlib import sha256
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/boss"
sys.path.insert(0, str(ROOT / "measure"))
from paired import records

COSTS = [(0,0),(20,0),(0,15),(35,0),(35,0),(0,30),(0,35),(0,20),(20,0),(15,10),
         (25,15),(0,0),(45,0),(5,0)]
ATTACKS = {1:1.0,2:1.2,3:1.8,12:2.5}
# The fixture uses only nonnegative finite draws. Their unsigned encodings sort in numeric order.
HALF_BITS = 0x3FE0000000000000
DIRECTED = 8 + 14*9*4*3*2  # examples, then action × reply × die × cutoff × resource


def mitigate(raw,armor):
    return max(1,int(raw*(1-armor/(armor+100))))


def resolve(row,waive_health_potion=False):
    n,turn,boss,code,power = row[:5]
    values = row[5:]
    if len(values) != n*14:
        raise ValueError("Malformed party")
    players = [values[i:i+14] for i in range(0,len(values),14)]
    hp = [p[0] for p in players]
    active = [i for i in range(n) if hp[i]>0]
    scores = [p[8] for p in players]
    timers = [p[9] for p in players]
    outputs = [[0]*18 for _ in players]
    die = checked = hits = replies = 0
    for i,p in enumerate(players):
        _,stamina,mana,k,_,_,magic = p[:7]
        s,m = COSTS[k]
        waived = waive_health_potion and k==13
        exhausted = i in active and (k==11 or (not waived and stamina<s) or mana<m)
        if i not in active or exhausted:
            k = s = m = 0
        o = outputs[i]
        o[0:2] = [k,int(exhausted)]
        o[9:12] = [min(100,stamina-s+10),min(100,mana-m+5),turn+1]
        if k == 8:
            scores[i] += 1000
            timers[i] = 2
        if k not in ATTACKS:
            continue
        d,x,raw,cr = players[die][10:14]
        die += 1
        checked += int(d not in (1,20))
        if d==1 or (d!=20 and x>=HALF_BITS):
            continue
        hits += 1
        scaled = int(raw*ATTACKS[k])
        dmg = mitigate(scaled*3//2 if cr else scaled,50 if magic or k==2 else 20)
        o[2:5] = [1,cr,dmg]
        scores[i] += 2*dmg
        boss -= dmg

    for i in active:
        k = outputs[i][0]
        if k not in (6,7):
            continue
        target = i
        if k==6:
            manual = players[i][7]-1
            target = manual if manual in active else min((j for j in active if j!=i),key=hp.__getitem__,default=i)
        heal = min(1000-hp[target],300 if k==6 else 200)
        hp[target] += heal
        outputs[i][5] = heal
        scores[i] += heal

    # First live taunter with maximum threat, then first maximum otherwise.
    holder = max(active,key=lambda i:(timers[i]>0,scores[i]),default=None)
    targets = []
    if boss>0 and code<6 and active:
        targets = active if code in (2,3,5) else [holder]
    if boss>0 and code==6:
        boss = min(10000,boss+500)
    rallies = sum(o[0]==10 for o in outputs)
    for i in active:
        o = outputs[i]
        bonus = 15*rallies+30*(o[0]==9)
        o[16:] = [rallies+int(o[0]==9),bonus]
        if i not in targets:
            continue
        o[15] = 1
        magical = code in (1,3,4)
        if (magical and o[0]==5) or (not magical and o[0]==4):
            continue
        replies += 1
        defence = players[i][5] if magical else players[i][4]+bonus
        dmg = mitigate(power*[1,1,2,2,0,0][code],defence)
        if o[0]==0:
            dmg = max(1,int(dmg*0.65))
        o[6] = dmg
        o[7] = dmg if i==holder else 0
        hp[i] = max(0,hp[i]-dmg)

    for i,o in enumerate(outputs):
        o[8] = hp[i]
        o[12] = int(hp[i]==0)
        o[13] = max(0,scores[i]-1000*(timers[i]==1))
        o[14] = max(0,timers[i]-1)
    return [n,max(boss,0),int(boss<=0),int(not any(hp)),len(targets),die,checked,hits,hits,replies,
            *(item for o in outputs for item in o)]


def compare():
    participants = excess = carried = old_mismatches = 0
    digest = sha256()
    first = None
    prior = None
    for i,row,out in records(DATA,"round"):
        result = resolve(row)
        old = resolve(row,waive_health_potion=True)
        digest.update(("\t".join(map(str,[i,*old]))+"\n").encode("ascii"))
        if old != out:
            old_mismatches += 1
            if first is None:
                first = dict(id=i,row=row,expected=out,old=old)
        if result != out:
            at = next(j for j,p in enumerate(zip(result,out,strict=True)) if p[0]!=p[1])
            raise ValueError(f"Row {i}, column {at}: expected {result[at]} observed {out[at]}")
        n = row[0]
        participants += n
        excess += max(0,sum(out[14::18])-row[2])
        if prior is not None:
            previous,data = prior
            if i>DIRECTED and previous[0]==n and previous[1]+1==row[1] and row[2]==data[1] and not data[3]:
                if all(row[5+j*14:8+j*14]==data[18+j*18:21+j*18] and
                       row[13+j*14:15+j*14]==data[23+j*18:25+j*18] for j in range(n)):
                    carried += 1
        prior = row,out
    if i!=24000:
        raise ValueError("Wrong boss sample size")
    old_sha256 = digest.hexdigest()
    if old_sha256 != json.loads((ROOT/"boss/results/v1.json").read_text())["actual_sha256"]:
        raise ValueError("Original model does not reproduce the failed native output")
    changed = 0
    for j,row,out in records(DATA,"potion"):
        if resolve(row) != out:
            raise ValueError(f"Potion mismatch at {j}")
        changed += int(resolve(row,True) != out)
    if (j,changed)!=(505,25):
        raise ValueError("Unexpected potion sensitivity")
    peak = 0
    for index,row,out in records(DATA,"limits"):
        if resolve(row)!=out or row[1] not in (999999,1000000):
            raise ValueError(f"Boundary mismatch at {index}")
        peak = max(peak,*out[23::18])
    if index!=4032:
        raise ValueError("Missing boundary rows")
    return dict(rounds=i,participants=participants,excess=excess,linked=carried,mismatches=0,
                limit_rows=index,max_threat_half=peak,
                v1_mismatches=old_mismatches,v1_example=first,v1_sha256=old_sha256,
                potion_rows=j,potion_v1_changes=changed)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
