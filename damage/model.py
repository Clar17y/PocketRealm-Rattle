"""Independent integer-fraction model for the fixed operation order."""
from itertools import zip_longest
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/damage"
sys.path.insert(0, str(ROOT))
from measure.ieee import ONE, ZERO, add, bits, decode, minimum, mul, rounded, sub

SIGN = 1 << 63
BASE = rounded(1,20)


def signed(raw):
    n,d = decode(raw & (SIGN-1))
    return (-n if raw & SIGN else n), d


def positive(x):
    return x if x[0] > 0 else ZERO


def floor(x):
    return x[0] // x[1]


def player(row):
    mode, weapon, *values = row
    levels, powers, stats = values[:3], values[3:6], values[6:9]
    accuracy, hp, cap, armor, magic, dodge, evasion, chance, bonus = values[9:]
    if mode < 3:
        skill = mode
    elif weapon < 3:
        skill = weapon
    else:
        skill = levels.index(max(levels))
    level = levels[skill]
    attack = level+powers[skill]+stats[skill]
    hit = level//2 + accuracy + stats[skill]
    return [skill, min(hp,cap), cap, attack, hit, armor, magic, dodge, evasion,
            1+attack//5, 5+attack//2, evasion//10, int(skill==2), chance, bonus]


def mob(row):
    hp, a, current, b, cap, accuracy, armor, magic, evasion, low, high, kind = row
    return [current if a else hp, cap if b else hp, accuracy, accuracy, armor, magic,
            evasion, 0, low, high, 0, kind]


def strike(row):
    low, high, speed, dodge, evasion, defence, bonus, extra, d20, initiative, roll, crit = row
    d20, initiative, roll, crit = (0 if x == SIGN else x for x in (d20,initiative,roll,crit))
    die = 1+floor(mul(decode(d20), (20,1)))
    order = speed+1+floor(mul(decode(initiative), (20,1)))
    raw = low+floor(mul(decode(roll), (high-low+1,1)))
    chance = minimum(ONE, positive(add(BASE, signed(bonus))))
    yes = crit < bits(chance)
    factor = positive(add((3,2),signed(extra))) if yes else ONE
    signed_defence = signed(defence)
    safe = positive(signed_defence)
    n,d = add(safe,(100,1))
    reduction = rounded(safe[0]*d, safe[1]*n)
    retained = sub(ONE,reduction)
    scaled = mul((raw,1),factor)
    inner = floor(scaled)
    normal = max(1,floor(mul((raw,1),retained)))
    hit = max(1,floor(mul((inner,1),retained)))
    actual = [die,order,raw,int(yes),bits(factor),bits(reduction),dodge+evasion,normal,hit]
    late = max(1,floor(mul(scaled,retained)))
    integer = signed_defence[0] >= 0 and signed_defence[0] % signed_defence[1] == 0
    exact = max(1,inner*100//(100+floor(safe))) if integer else None
    return actual, late, exact


def records(name):
    with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.expected").open("rb") as answers:
        for i, (a,b) in enumerate(zip_longest(rows,answers),1):
            if not a or not b:
                raise ValueError("Grid length mismatch")
            j,*row = map(int,a.split())
            k,*observed = map(int,b.split())
            if j != i or k != i:
                raise ValueError(f"Grid ID mismatch on {name} row {i}")
            yield i,row,observed


def compare():
    coverage = {}
    late_changes = exact_changes = integral = 0
    for name,fn in (("player",player),("mob",mob),("strike",strike),("edge",strike)):
        for i,row,observed in records(name):
            if name == "strike":
                expected,late,exact = strike(row)
                late_changes += late != expected[-1]
                if exact is not None:
                    integral += 1
                    exact_changes += exact != expected[-1]
            elif name == "edge":
                expected = strike(row)[0]
            else:
                expected = fn(row)
            if observed != expected:
                raise ValueError(f"{name} {i}: {row}, {expected}, got {observed}")
            coverage[name] = i
    if coverage != dict(player=100002,mob=50000,strike=200000,edge=130):
        raise ValueError("Unexpected row counts")
    return dict(coverage=coverage, mismatches=0, late_changes=late_changes, integral=integral, exact_changes=exact_changes)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
