"""Replay complete duels and vary one assumption at a time."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

COST = [(0,0),(20,0),(0,15),(35,0),(0,30),(0,20),(35,0),(0,35),(25,10),(0,30),(15,10),(35,0)]
ATTACK = {1:1.0,2:1.2,6:2.0,7:1.0,8:0.9,11:1.8}


def reduced(amount, defence):
    return max(1,int(amount*(1-defence/(defence+100))))


def simulate(row, change=None):
    if len(row)!=822:
        raise ValueError("Wrong tape width")
    stats = [row[:10],row[10:20]]
    hp,stamina,mana = [[a[i] for a in stats] for i in range(3)]
    cursor = 20
    turns = []
    # Dict updates preserve insertion order. Keys are (target, action).
    effects = {}

    def draw():
        nonlocal cursor
        code = row[cursor]
        cursor += 1
        return code/1000

    def effect(target, action, ticks, value):
        key = (target, action)
        if change=="append_refresh":
            effects.pop(key,None)
        effects[key] = (turn+ticks,value)

    def heal(side, amount):
        restored = min(100-hp[side],amount)
        hp[side] += restored
        gains[side] += restored

    scores = [p[3]+1+int(draw()*20) for p in stats]
    order = (0,1) if scores[0]>=scores[1] else (1,0)
    for turn in range(100):
        executed, dealt, gains = [0,0], [0,0], [0,0]
        actions, physical = [], []
        for i,person in enumerate(stats):
            if turn:
                stamina[i] = min(100,stamina[i]+10)
                mana[i] = min(100,mana[i]+5)
            k = person[8+turn%2]
            if k>=len(COST) or stamina[i]<COST[k][0] or mana[i]<COST[k][1]:
                k = 0
            actions.append(k)
            physical.append(person[4]+30*((i,10) in effects))
        for i in order:
            j = 1-i
            k,other = actions[i],actions[j]
            if hp[i]<=0 and change=="skip_debit":
                break
            stamina[i] -= COST[k][0]
            mana[i] -= COST[k][1]
            if hp[i]<=0:
                break
            executed[i] = 1
            if k==5:
                heal(i,20)
            elif k in (9,10):
                effect(i,k,4 if k==9 else 3,8 if k==9 else 30)
            if k not in ATTACK:
                continue
            magic = k in (2,7)
            if other==(4 if magic else 3):
                continue
            die = int(draw()*20)+1
            if die==1 or (die<20 and draw()>=0.5):
                continue
            low,high = stats[i][6:8]
            raw = low+int(draw()*(high-low+1))
            scaled = int(raw*ATTACK[k]*(1.5 if other in (5,6) else 1))
            if draw()<0.05:
                scaled = scaled*3//2
            armor = stats[j][5] if magic else physical[j]//(2 if k==11 else 1)
            amount = reduced(scaled,armor)
            if other==0:
                amount = max(1,int(amount*(1-0.35)))
            dealt[i] += amount
            if k==7:
                basis = min(hp[j],amount) if change=="limit_leech" else amount
                heal(i,basis//4)
            hp[j] -= amount
            if k==8:
                effect(j,8,3,5+amount//5)

        if min(hp)>0:
            for (i,k),(_,value) in effects.items():
                if k==8:
                    harm = reduced(value,stats[i][5])
                    dealt[1-i] += harm
                    hp[i] -= harm
                    if change=="early_zero":
                        hp[i] = max(0,hp[i])
                elif k==9:
                    heal(i,value)
        turns.extend([*actions,*executed,*dealt,*gains,max(0,hp[0]),max(0,hp[1]),*stamina,*mana])
        if min(hp)<=0:
            break
        effects = {key:pair for key,pair in effects.items() if pair[0]>turn+1}
    a,b = (v>0 for v in hp)
    outcome = 3 if a==b else 1 if a else 2
    return [outcome,turn+1,cursor-20,sum(turns[4::14]),*turns]


def challenge_effects():
    counts = {"early_zero":0,"append_refresh":0}
    rounds = 0
    examples = {}
    for i,row,expected in records(ROOT / "ordered/duel","effect"):
        if simulate(row)!=expected:
            raise ValueError(f"Supplemental battle {i} differs from the game")
        rounds += expected[1]
        for change in counts:
            altered = simulate(row,change)
            if altered[0]!=expected[0]:
                direction = (1,2) if change=="early_zero" else (2,1)
                if (expected[0],altered[0])!=direction:
                    raise ValueError(f"Unexpected outcome change at {i}")
                counts[change] += 1
            if (i,change) in ((106,"early_zero"),(724,"append_refresh")):
                if {altered[0],expected[0]}!={1,2}:
                    raise ValueError("Expected a change of winner")
                examples[change] = dict(id=i,original=expected,changed=altered)
    if i!=1920 or len(examples)!=2:
        raise ValueError("Missing directed fixtures")
    return dict(rows=i,rounds=rounds,outcome_changes=counts,examples=examples)


def compare():
    changes = {name:dict(battles=0,outcomes=0) for name in
               ("skip_debit","early_zero","append_refresh","limit_leech")}
    examples = {}
    rounds = draws = checksum = 0
    for i,row,expected in records(ROOT / "ordered/duel","battle"):
        result = simulate(row)
        if result!=expected:
            field = next(n for n,(x,y) in enumerate(zip(result,expected,strict=True)) if x!=y)
            raise ValueError(f"Battle {i} field {field}: model {result[field]}, game {expected[field]}")
        rounds += result[1]
        draws += result[2]
        checksum += sum(result)
        for name,counts in changes.items():
            other = simulate(row,name)
            if other!=result:
                counts["battles"] += 1
                counts["outcomes"] += int(other[0]!=result[0])
                if name not in examples:
                    field = next(j for j,(x,y) in enumerate(zip(result,other)) if x!=y)
                    examples[name] = dict(id=i,field=field,original=result[field],changed=other[field])
    if (i,rounds,draws,checksum)!=(2048,79895,64514,30044506):
        raise ValueError("Unexpected comparison totals")
    return dict(battles=i,rounds=rounds,draws=draws,checksum=checksum,mismatches=0,
                changes=changes,examples=examples,effects=challenge_effects())


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
