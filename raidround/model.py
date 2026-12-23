"""Independent mutable numerical model plus an exhaustive two-attack control."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from paired import records

DATA = ROOT / "ordered/raidround"
COSTS = {0:(0,0), 1:(20,0), 4:(35,0), 5:(0,30), 6:(0,35), 7:(0,20), 8:(20,0)}


def reduce_damage(raw, defence):
    return max(1, int(raw * (1 - defence/(defence+100))))


def preferred(health, position, skip=None):
    if 1 <= position <= len(health) and health[position-1]:
        return position-1
    live = (i for i, value in enumerate(health) if value and i != skip)
    return min(live, key=health.__getitem__, default=skip)


def simulate(row):
    turn, n, m = row[:3]
    offset = 3 + 11*n
    start = offset + 5*m
    if not (1 <= turn <= 65535 and 1 <= n <= 8 and 1 <= m <= 8 and len(row) == start + 3*(n+m)):
        raise ValueError("Invalid round dimensions")
    players = [row[i:i+11] for i in range(3,offset,11)]
    enemies = [row[i:i+5] for i in range(offset,start,5)]
    tape = iter(zip(row[start::3],row[start+1::3],row[start+2::3],strict=True))
    hp = [p[0] for p in players]
    life = [e[0] for e in enemies]
    scores = [p[7] for p in players]
    timers = [p[8] for p in players]
    actions = []
    results = [[0]*17 for _ in players]
    checks = draws = crits = 0
    for i, p in enumerate(players):
        code = p[3]
        if not hp[i] or p[9]:
            code = 0
        elif code not in COSTS or p[1] < COSTS[code][0] or p[2] < COSTS[code][1]:
            code = 0
            results[i][1] = 1
        actions.append(code)
        results[i][0] = code
        if code == 8:
            scores[i] += 1000
            timers[i] = 2
        if code != 1:
            continue
        j = preferred(life, p[5])
        if j is None:
            continue
        results[i][2] = j+1
        chance, raw, critical = next(tape)
        checks += 1
        if chance < 500:
            draws += 1
            crits += 1
            dealt = reduce_damage(raw*3//2 if critical else raw, enemies[j][1])
            life[j] = max(0,life[j]-dealt)
            results[i][3:6] = [1,critical,dealt]
            scores[i] += 2*dealt

    for i, code in enumerate(actions):
        if code in (6, 7):
            j = preferred(hp,players[i][6],i) if code == 6 else i
            gain = min(1000-hp[j],300 if code == 6 else 200)
            hp[j] += gain
            scores[i] += gain
            results[i][6:8] = [gain, j+1 if gain else 0]

    replies = []
    for i, e in enumerate(enemies):
        selected = amount = 0
        live = [j for j, v in enumerate(hp) if v]
        if not life[i]:
            response = 0
        elif e[3]:
            response = 1
        elif not live:
            response = 2
        else:
            j = max(live,key=lambda x:(timers[x]>0,scores[x]))
            selected = j+1
            code = actions[j]
            if code == (5 if e[2] else 4):
                response = 3
            else:
                chance, raw, _ = next(tape)
                checks += 1
                response = 4
                if chance < 500:
                    response = 5
                    draws += 1
                    amount = reduce_damage(raw,0 if e[2] else players[j][4])
                    if code == 0:
                        amount = max(1,int(amount*(1-0.35)))
                    if code in (6,7):
                        amount = amount*3//2
                    hp[j] = max(0,hp[j]-amount)
                    results[j][8] += amount
        burn = e[4] if life[i] else 0
        life[i] = max(0,life[i]-burn)
        replies.extend([response,selected,amount,burn,life[i]])

    for i, p in enumerate(players):
        cost_s, cost_m = COSTS[actions[i]]
        burn = p[10] if hp[i] else 0
        hp[i] = max(0,hp[i]-burn)
        if timers[i] == 1:
            scores[i] = max(0,scores[i]-1000)
        results[i][8] += burn
        results[i][9:] = [burn,hp[i],min(100,p[1]-cost_s+10),min(100,p[2]-cost_m+5),
                          turn+1,int(not hp[i]),scores[i],max(0,timers[i]-1)]
    alive = sum(v>0 for v in hp)
    alive_mobs = sum(v>0 for v in life)
    killed = sum(e[0]>0 for e in enemies)-alive_mobs
    return [n,m,alive,alive_mobs,killed,int(not alive_mobs),int(not alive),checks,draws,crits,
            *(word for result in results for word in result),*replies]


def checked(name):
    for i, row, expected in records(DATA, name):
        result = simulate(row)
        if result != expected:
            field = next(j for j, (x,y) in enumerate(zip(result, expected, strict=True)) if x!=y)
            raise ValueError(f"{name} row {i} offset {field}, model {result[field]} game {expected[field]}")
        yield i, row, result


def contrast():
    stream = checked("pin")
    baseline = same = aligned = 0
    lost = saved = aligned_lost = aligned_saved = 0
    for hp in range(1,101):
        for damage in range(1,61):
            for first in (499,500):
                for second in (499,500):
                    a = [first,damage,0]
                    b = [second,damage,0]
                    physical = reduce_damage(damage,900) if first == 499 else 0
                    magic = damage if second == 499 else 0
                    predictions = [hp > physical + magic, hp > (damage if first == 499 else 0), hp > magic]
                    for index, alive in enumerate(predictions):
                        i, row, result = next(stream)
                        p = [hp,100,100,8,900,0,0,0,0,0,0]
                        mobs = [1000,0,0,int(index!=0),0,1000,0,1,0,0]
                        tape = (b+a if index==2 else a+b) + [500,10,0]
                        if row != [1,1,2,*p,*mobs,*tape] or result[2] != alive:
                            raise ValueError(f"Incorrect roll pairing or survival at {i}")
                    base, common, paired = predictions
                    baseline += base
                    same += common
                    aligned += paired
                    lost += base and not common
                    saved += common and not base
                    aligned_lost += base and not paired
                    aligned_saved += paired and not base
    if next(stream, None) is not None or i != 72000:
        raise ValueError("Incorrect pin experiment length")
    return dict(groups=i//3,rows=i,baselineAlive=baseline,sameAlive=same,alignedAlive=aligned,
                sameLosses=lost,sameSaves=saved,alignedLosses=aligned_lost,alignedSaves=aligned_saved)


def compare():
    total = participants = mobs = changes = checks = draws = crits = 0
    responses = [0]*6
    for i, _, result in checked("round"):
        total += sum(result)
        n, m = result[:2]
        participants += n
        mobs += m
        checks += result[7]
        draws += result[8]
        crits += result[9]
        previous = 0
        for j in range(10+17*n,len(result),5):
            status, target = result[j:j+2]
            responses[status] += 1
            if target:
                changes += previous not in (0,target)
                previous = target
    return dict(rows=i,players=participants,enemies=mobs,checksum=total,hitCalls=checks,
                damageCalls=draws,critCalls=crits,changes=changes,response=responses,
                contrast=contrast(),mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
