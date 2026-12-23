"""Integer-only replay of player and enemy decisions at exact binary64 draws."""
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/escape"
sys.path.insert(0, str(ROOT))
from measure.ieee import add, bits, decode, minimum, mul, rounded

CLEAN = rounded(4, 5)
RETURN = bits(rounded(3, 10))
RATES = [rounded(n, 100) for n in (30, 15, 5)]


def floor(x):
    return x[0] // x[1]


@lru_cache(maxsize=256)
def chance(delta):
    value = add(rounded(1, 2), mul((delta, 1), rounded(3, 100)))
    if 20*value[0] < value[1]:
        return rounded(1, 20)
    return minimum(value, rounded(19, 20))


def defeat(evasion, level, hp, gold, draw):
    p = chance(evasion-level)
    if draw >= bits(p):
        code = 0
    else:
        n, d = decode(draw)
        a, b = rounded(n*p[1], d*p[0])
        code = 2 if a*CLEAN[1] >= b*CLEAN[0] else 1
    remaining = (0, 1, max(1, floor(mul((hp, 1), RATES[1]))))[code]
    debit = floor(mul((gold, 1), RATES[code]))
    steps = "12" + ("3" if debit else "") + ("4" if code else "567")
    return [bits(p), code, remaining, 0 if code else hp, debit, gold-debit, int(steps)]


def enemy(exists, saved, cap, injury, now, draw):
    elapsed = max(0, now-injury)
    minutes = rounded(elapsed, 60000)
    n, d = mul((cap, 1), minutes)
    gain = max(floor(rounded(n, d*100)), int(elapsed >= 60000))
    current = min(cap, saved + gain)
    code = 0 if not exists else 1 if current == cap else 2 if draw > RETURN else 3
    return [current, code, int(code == 1), int(code >= 2), current if code == 3 else 0]


def score(damage, healing, absorbed, rounds):
    subtotal = add((damage + healing, 1), mul((absorbed, 1), rounded(9, 10)))
    return [bits(add(subtotal, (10*rounds, 1)))]


def records(name):
    with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.expected").open("rb") as answers:
        for i, (a, b) in enumerate(zip_longest(rows, answers), 1):
            if not a or not b:
                raise ValueError(f"Missing row {i} in {name}")
            j, *inputs = map(int, a.split())
            k, *outputs = map(int, b.split())
            if i != j or i != k:
                raise ValueError(f"Unexpected ID in {name} at row {i}")
            yield i, inputs, outputs


def compare():
    counts = {}
    witnesses = {}

    def witness(fault, correct, changed):
        if correct != changed and fault not in witnesses:
            witnesses[fault] = dict(grid=name, row=i, expected=correct, changed=changed)

    product = random_product = rational = whole_minutes = score_changes = 0
    examples = {}
    missed = before = after = 0
    for name, calculate in (("defeat", defeat), ("enemy", enemy), ("score", score),
                            ("healing", enemy), ("edge", defeat)):
        for i, row, actual in records(name):
            expected = calculate(*row)
            if actual != expected:
                raise ValueError(f"{name} {i}: {row}, got {actual}, expected {expected}")
            counts[name] = i
            if name == "edge":
                continue
            if name in ("enemy", "healing"):
                exists, saved, cap, injury, now, draw = row
                elapsed = max(0, now-injury)
                if actual[1] == 1:
                    witness("draw-on-delete", actual[3], 1)
                if draw == RETURN and actual[1] == 3:
                    witness("skip-tie", actual[1], 2)
                if "rearrange-gain" not in witnesses or "no-minimum" not in witnesses:
                    n, d = rounded(elapsed, 60000)
                    gain = floor(mul((cap, 1), rounded(n, d*100)))
                    witness("rearrange-gain", actual[0], min(cap, saved+max(gain, int(elapsed >= 60000))))
                    if 60000 <= elapsed < 120000:
                        a, b = mul((cap, 1), (n, d))
                        witness("no-minimum", actual[0], min(cap, saved+floor(rounded(a, b*100))))
            if name == "healing":
                exists, saved, cap, injury, now, draw = row
                target, remainder = divmod((cap-saved)*6000000, cap)
                offset = (i-1) % 3 - 1
                if (remainder or not 1 <= cap <= 4000 or not 2 <= cap-saved < cap
                        or now != target + offset or draw != RETURN or not exists or injury):
                    raise ValueError(f"Invalid healing target at {i}")
                if offset < 0:
                    before += actual[0] == cap
                elif offset > 0:
                    after += actual[0] != cap
                elif actual[0] < cap:
                    missed += 1
                    if actual != [cap-1, 3, 0, 1, cap-1]:
                        raise ValueError(f"Unexpected re-encounter at {i}")
                    examples.setdefault("healing", dict(row=i, saved=saved, cap=cap, now=now))
            elif name == "defeat":
                evasion, level, hp, gold, draw = row
                p = chance(evasion-level)
                code = 0 if draw >= bits(p) else 2 if draw >= bits(mul(CLEAN, p)) else 1
                witness("product", actual[1], code)
                if level > evasion:
                    witness("no-deficit", actual[0], bits(chance(0)))
                if draw == bits(p):
                    witness("escape-tie", actual[1], 2)
                if actual[1] == 0:
                    witness("free-knockout", actual[3], 0)
                if actual[1] == 1:
                    witness("minor-wound", actual[4], floor(mul((gold, 1), RATES[2])))
                if actual[4] == 0:
                    witness("always-debit", actual[6], 123567 if actual[1] == 0 else 1234)
                if code != expected[1]:
                    product += 1
                    random_product += i > 101307
                    examples.setdefault("product", dict(row=i, actual=expected[1], changed=code))
            elif name == "enemy":
                exists, saved, cap, injury, now, draw = row
                elapsed = max(0, now-injury)
                exact = min(cap, saved+max(int(elapsed>=60000), cap*elapsed//6000000))
                truncated = enemy(exists, saved, cap, 0, (elapsed//60000)*60000, draw)[0]
                witness("truncate", actual[0], truncated)
                if expected[0] != exact:
                    rational += 1
                    examples.setdefault("rational", dict(row=i, actual=expected[0], changed=exact))
                if expected[0] != truncated:
                    whole_minutes += 1
                    examples.setdefault("minutes", dict(row=i, actual=expected[0], changed=truncated))
            else:
                d, h, a, r = row
                exact = bits(rounded(10*(d+h+10*r) + 9*a, 10))
                witness("full-absorb", actual[0], bits((d+h+a+10*r, 1)))
                if exact != expected[0]:
                    score_changes += 1
                    examples.setdefault("score", dict(row=i, actual=expected[0], changed=exact))
    if counts != dict(defeat=200000, enemy=120000, score=100000, healing=290271, edge=2):
        raise ValueError("Incomplete grids")
    if len(witnesses) != 12:
        raise ValueError(f"Incomplete witness list: {list(witnesses)}")
    return dict(coverage=counts, mismatches=0, product=product, mixed_product=random_product, witnesses=witnesses,
                exact=dict(targets=counts["healing"]//3, missed=missed, before=before, after=after),
                whole_minutes=whole_minutes, rational_hp=rational, score_once=score_changes, examples=examples)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
