"""Independent event arithmetic using signed rational operations with binary64 rounding."""
from functools import lru_cache
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/events"
sys.path.insert(0, str(ROOT))
from measure.ieee import ONE, add, bits, decode, mul, rounded, sub

TENTH = rounded(1, 10)


def applies(family, resource, who, what):
    if family and who:
        return int(family == who)
    if resource:
        return int(resource == what)
    return int(not family)


def lower_bound(x):
    return x if x[0]*TENTH[1] > TENTH[0]*x[1] else TENTH


def ceiling(x):
    return (x[0]+x[1]-1) // x[1]


def floor(x):
    return x[0] // x[1]


def quotient(x, divisor):
    return rounded(x*divisor[1], divisor[0])


def cost(event):
    return 30 if event[0] >= event[1] else ceiling(quotient(30, event))


@lru_cache(maxsize=2002)
def factor(increase, percent):
    delta = rounded(percent, 100)
    return add(ONE, delta) if increase else lower_bound(sub(ONE, delta))


def fold(row):
    who, what, split, n, *entries = row
    if not 0 <= split <= n or len(entries) != 4*n:
        raise ValueError("Bad event list")
    channels = [ONE]*5
    reverse = ONE
    for i in range(0, len(entries), 4):
        tag, percent, family, resource = entries[i:i+4]
        if 1 <= tag <= 10 and applies(family, resource, who, what):
            k = (tag-1)//2
            channels[k] = mul(channels[k], factor(tag%2, percent))
    for i in range(len(entries)-4, -1, -4):
        tag, percent, family, resource = entries[i:i+4]
        if tag in (9, 10) and applies(family, resource, who, what):
            reverse = mul(reverse, factor(tag%2, percent))
    return [*map(bits, channels), bits((cost(channels[-1]), 1))], reverse


def mob(row):
    hp, low, high, h, d = row
    if h == d == bits(ONE):
        return [1, hp, low, high]

    def scale(value, b):
        n, den = mul((value, 1), lower_bound(decode(b)))
        return max(1, (2*n+den) // (2*den))

    return [0, scale(hp, h), scale(low, d), scale(high, d)]


def gather(row):
    turns, capacity, per_bits, event_bits = row
    per, event = decode(per_bits), decode(event_bits)
    price = cost(event)
    actions = min(floor(rounded(turns, price)), ceiling(quotient(capacity, per)))
    if not actions:
        return [price, 0, 0, 0, 0, 0, 0, capacity, 0, 0]
    total = max(1, floor(mul((actions, 1), per)))
    raw = min(total, capacity)
    quantity = max(1, floor(mul((raw, 1), event))) if event[0] > event[1] else raw
    return [price, actions, 1, actions*price, total, raw, quantity, max(0, capacity-quantity),
            max(0, quantity-capacity), int(quantity >= capacity)]


def records(name):
    with (DATA / f"{name}.in").open("rb") as f, (DATA / f"{name}.expected").open("rb") as g:
        for i, (a, b) in enumerate(zip_longest(f, g), 1):
            if not a or not b:
                raise ValueError(f"Unequal row counts for {name}")
            j, *row = map(int, a.split())
            k, *observed = map(int, b.split())
            if j != i or k != i:
                raise ValueError(f"Unexpected ID at {i}")
            yield i, row, observed


def compare():
    counts = {}
    reversed_cost = reversed_bits = early_clip = early_floor = 0
    first, witnesses = {}, {}

    def witness(name, i, prior, changed):
        if name not in witnesses and prior != changed:
            witnesses[name] = dict(row=i, expected=prior, changed=changed)

    for name in ("target", "effects", "mob", "gather"):
        for i, row, actual in records(name):
            if name == "target":
                expected = [applies(*row)]
                if row[0] and row[2]:
                    witness("everyone", i, expected[0], 1)
            elif name == "effects":
                expected, reverse = fold(row)
                if row[3] == 1 and row[4] == 10 and row[5] == 100:
                    witness("no-floor", i, expected[4], 0)
                if row[3] > 1 and "ignore-order" not in witnesses:
                    last, _ = fold([*row[:2], 0, 1, *row[-4:]])
                    witness("ignore-order", i, expected[4], last[4])
                reversed_bits += expected[4] != bits(reverse)
                if expected[5] != bits((cost(reverse), 1)):
                    reversed_cost += 1
                    first.setdefault("cost", dict(row=i, actual=floor(decode(expected[5])), changed=cost(reverse)))
            elif name == "mob":
                expected = mob(row)
                if row[3] == bits(ONE):
                    witness("false-identity", i, expected[0], 1)
                if not expected[0]:
                    x = mul((row[0], 1), lower_bound(decode(row[3])))
                    witness("floor-mob", i, expected[1], max(1, floor(x)))
            else:
                expected = gather(row)
                turns, capacity, per, factor_bits = row
                price, actions, status, spent, total, raw, quantity, left, excess, depleted = expected
                if factor_bits < bits(ONE):
                    witness("floor-price", i, price, floor(quotient(30, decode(factor_bits))))
                if "whole-actions" not in witnesses:
                    witness("whole-actions", i, actions, min(turns//price, floor(quotient(capacity, decode(per)))))
                if actions:
                    n, d = mul((actions, 1), decode(per))
                    witness("round-batch", i, total, max(1, (2*n+d)//(2*d)))
                    witness("post-cap", i, quantity, min(capacity, quantity))
                    witness("exclude-equal", i, depleted, int(quantity > capacity))
                    witness("lost-excess", i, excess, 0)
                if spent > turns or left-excess != capacity-quantity or depleted != int(left == 0):
                    raise ValueError(f"Bad gathering ledger at {i}")
                if i <= 100000 and status:
                    if quantity > capacity:
                        early_clip += 1
                    per_item = min(capacity, max(1, floor(decode(per))) * actions)
                    if raw != per_item:
                        early_floor += 1
                        first.setdefault("floor", dict(row=i, actual=raw, changed=per_item))
            if expected != actual:
                raise ValueError(f"{name} {i}, input {row[:15]}: {actual}, expected {expected}")
            counts[name] = i
    if counts != dict(target=256, effects=55623, mob=32851, gather=160000):
        raise ValueError("Incomplete replay")
    if len(witnesses) != 11:
        raise ValueError(f"Insufficient examples: {list(witnesses)}")
    return dict(coverage=counts, mismatches=0, witnesses=witnesses,
                reversed_yield=reversed_bits, reversed_cost=reversed_cost,
                reclip_changes=early_clip, per_action_floor_changes=early_floor, examples=first)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
