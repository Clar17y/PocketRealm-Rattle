"""Check weighted boundaries, discounts and forge effects with exact integers."""
from functools import lru_cache, reduce
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/rarity"
sys.path.insert(0, str(ROOT))
from measure.ieee import ONE, ZERO, add, bits, decode, minimum, mul, rounded, sub

CLIP = rounded(999999999, 1000000000)
EPSILON = rounded(1, 1000000000)
PRICES = (100, 250, 500, 1000, 0)
REROLL = (0, 75, 150, 300, 600)
BASE = (60, 35, 15, 5, 0)


@lru_cache(maxsize=5000)
def weights(level, scale):
    shifted = min(650, max(0, 2*level - 2))
    values = [(650-shifted, 1)]
    for base, tenths in zip((250, 80, 18, 2), (20, 12, 6, 2)):
        # Division by four is exact for these normal dyadic numbers.
        n, d = rounded(tenths, 10)
        shifted_weight = add((base, 1), mul((shifted, 1), (n, 4*d)))
        values.append(mul(shifted_weight, rounded(scale, 100)))
    return values


def choose(values, supplied, draw, *, open_common=False):
    total = reduce(add, values)
    if not total[0]:
        return [0, 0, 0]
    value = decode(draw)
    cursor = mul(minimum(value, CLIP) if supplied else value, total)
    for tier, weight in enumerate(values):
        cursor = sub(cursor, weight)
        if cursor[0] < 0 or (cursor[0] == 0 and not (open_common and tier == 0)):
            break
    return [bits(total), tier, int(not supplied)]


@lru_cache(maxsize=2000)
def discount(base, surplus, epsilon=True):
    if surplus >= 5:
        return 0
    fraction = sub(ONE, mul((surplus, 1), rounded(1, 5)))
    value = mul((base, 1), fraction)
    n, d = add(value, EPSILON) if epsilon else value
    return n // d


@lru_cache(maxsize=12000)
def probability(k, luck, buff):
    if k == 4:
        return 0, 0
    bonus = minimum(rounded(1, 10), mul((luck, 1), rounded(1, 1000)))
    base = add(rounded(BASE[k], 100), bonus)
    actual = minimum(ONE, mul(base, rounded(buff, 100))) if buff else base
    return bits(base), bits(actual)


def forge(row):
    k, luck, skill, need, known, buff, protection, draw = row
    fee = discount(PRICES[k], max(0, skill-need)) if known else PRICES[k]
    base, adjusted = probability(k, luck, buff)
    hit = draw < adjusted
    available = k != 4
    status = 0 if not available else 1 if hit else 2 if protection else 3
    remaining = (k, k+1, k, 5)[status]
    lucky = int(buff > 0)
    consumed = (0, lucky, lucky + 2, lucky)[status]
    reported = (0, lucky or 2*protection, 2, lucky)[status]
    return [k, k+1, PRICES[k], REROLL[k], fee, base, adjusted, status,
            remaining, int(available), (0, 3, 1, 1)[status], consumed, reported]


def records(name):
    with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.expected").open("rb") as answers:
        for i, (row, answer) in enumerate(zip_longest(rows, answers), 1):
            if not row or not answer:
                raise ValueError(f"Missing row {i} in {name}")
            j, *inputs = map(int, row.split())
            k, *outputs = map(int, answer.split())
            if i != j or i != k:
                raise ValueError(f"Unexpected ID in {name} at row {i}")
            yield i, inputs, outputs


def compare():
    coverage = {}
    distinct = {}
    witnesses = {}
    without_epsilon = discount_changes = 0
    for grid in ("drop", "select", "price", "forge"):
        seen = set()
        def example(name, expected, wrong):
            if expected != wrong and name not in witnesses:
                witnesses[name] = dict(grid=grid, row=i, expected=expected, changed=wrong)

        for i, row, actual in records(grid):
            seen.add(tuple(row))
            if grid == "drop":
                level, scale, supplied, draw = row
                values = weights(level, scale)
                want = [*map(bits, values), *choose(values, supplied, draw)]
                if level == 325:
                    example("early-shift", want[0], 0)
                if not want[5] and not supplied:
                    example("draw-on-empty", want[7], 1)
                if "open-common" not in witnesses:
                    example("open-common", want[6], choose(values, supplied, draw, open_common=True)[1])
            elif grid == "select":
                *parts, supplied, draw = row
                values = [(n, 1) for n in parts]
                want = choose(values, supplied, draw)
                if not supplied and "always-clip" not in witnesses:
                    example("always-clip", want[1], choose(values, 1, draw)[1])
            elif grid == "price":
                base, skill, need, slots = row
                surplus = max(0, skill-need)
                want = [discount(base, surplus), min(slots, 4)]
                plain = discount(base, surplus, False)
                without_epsilon += plain != want[0]
                discount_changes += want[0] != (base * max(0, 5-surplus)) // 5
                example("no-epsilon", want[0], plain)
                example("cap-at-rare", want[1], min(slots, 2))
            else:
                k, luck, skill, need, known, buff, protection, draw = row
                want = forge(row)
                if not known:
                    example("discount-unknown", want[4], discount(PRICES[k], max(0, skill-need)))
                if k < 4 and draw == want[6]:
                    example("win-on-tie", want[7], 1)
                if want[7] == 1 and protection:
                    example("spend-protection", want[11], want[11]+2)
                    example("hide-protection", want[12], int(buff > 0))
            if actual != want:
                raise ValueError(f"{grid} row {i} {row}: {actual}, expected {want}")
            coverage[grid] = i
        distinct[grid] = len(seen)
    if coverage != dict(drop=112884, select=55372, price=160056, forge=200000) or len(witnesses) != 10:
        raise ValueError("Incomplete replay")
    return dict(coverage=coverage, distinct=distinct, mismatches=0, witnesses=witnesses, discount_changes=discount_changes,
                removing_epsilon_changes=without_epsilon)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
