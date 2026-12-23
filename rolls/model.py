"""Independently round signed rational chances and follow the recorded draw tape."""
from functools import lru_cache
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/rolls"
DIRECTED = 129319
LINKED = 4096
sys.path.insert(0, str(ROOT))
from raid.model import binary64
from resources.model import bits


def rounded(n, d):
    x, y = binary64(abs(n), d)
    return (-x if n < 0 else x), y


def add(a, b):
    x, y = a
    p, q = b
    return rounded(x*q + p*y, y*q)


def mul(a, b):
    return rounded(a[0]*b[0], a[1]*b[1])


# Coefficients in units of one hundred-thousandth, in the order
# base, level slope, luck slope, lower bound and upper bound.
RATES = [(3000, 500, 300, 0, 25000), (5000, 1000, 200, 1000, 50000),
         (500, 100, 50, 0, 4000), (50, 10, 5, 0, 400)]
VALUES = [[binary64(n, 100000) for n in row] for row in RATES]


def clamp(x, lo, hi):
    if x[0]*lo[1] < lo[0]*x[1]:
        return lo
    if x[0]*hi[1] > hi[0]*x[1]:
        return hi
    return x


@lru_cache(maxsize=20000)
def chances(delta, luck, champion):
    factor = binary64(10 + champion, 10)
    pre, final, once = [], [], []
    for k, (base, level, per_luck, low, high) in enumerate(VALUES):
        gap = max(0, delta) if k == 0 else delta
        value = add(add(base, mul((gap, 1), level)), mul((luck, 1), per_luck))
        if k:
            value = clamp(value, low, high)
            pre.append(bits(value))
        final.append(bits(clamp(mul(value, factor), low, high)))

        # Counterfactual: exact decimal rates until the final comparison.
        b, lv, lk, lo, hi = RATES[k]
        raw = b + lv*gap + lk*luck
        if k:
            raw = min(hi, max(lo, raw))
        adjusted = min(hi*10, max(lo*10, raw*(10+champion)))
        once.append(bits(binary64(adjusted, 1000000)))
    return pre, final, once


def outcome(draw, eligible, cutoffs):
    # Positive binary64 bit patterns have the same order as their values.
    gem, crit, rare, epic = cutoffs
    if not eligible or draw >= crit:
        tier = 0
    else:
        tier = 3 if draw < epic else 2 if draw < rare else 1
    return int(draw < gem), tier


def records(name):
    with (DATA / f"{name}.in").open("rb") as inputs, (DATA / f"{name}.expected").open("rb") as outputs:
        for i, (a, b) in enumerate(zip_longest(inputs, outputs), 1):
            if not a or not b:
                raise ValueError("Unequal grid lengths")
            j, *row = map(int, a.split())
            k, *observed = map(int, b.split())
            if j != i or k != i:
                raise ValueError(f"Non-sequential ID {name} row {i}")
            yield i, row, observed


def generator():
    state = 20261222
    while True:
        state ^= (state << 13) & 0xffffffff
        state ^= state >> 17
        state ^= (state << 5) & 0xffffffff
        yield state


def trace():
    raw = generator()
    return [bits((((next(raw) >> 5) << 26) + (next(raw) >> 6), 1 << 53)) for _ in range(LINKED*9)]


def compare():
    tape = trace()
    cursor = changes = gem_changes = tier_changes = ties = 0
    first, witnesses = {}, {}
    by_source = {name: [0, 0, 0] for name in ("directed", "linked", "mixed")}

    def witness(name, row, expected, changed):
        if name not in witnesses and expected != changed:
            witnesses[name] = dict(row=row, expected=expected, changed=changed)

    for i, row, observed in records("roll"):
        skill, need, luck, champion, eligible, draw = row
        pre, cutoffs, once = chances(skill-need, luck, champion)
        gem, crit, rare, epic = cutoffs
        found, tier = outcome(draw, eligible, cutoffs)
        success = int(tier > 0)
        initial = (0 if not eligible else 3 if success else 1)
        draws = initial + 2*tier
        expected = [gem, found, *pre, crit, rare, epic, tier, success, initial, draws]
        if expected != observed:
            raise ValueError(f"Roll {i}: {row}, wanted {expected}, observed {observed}")
        source = "directed" if i <= DIRECTED else "linked" if i <= DIRECTED + LINKED else "mixed"
        if source == "linked":
            if draw != tape[cursor]:
                raise ValueError(f"Tape drift at row {i} (draw {cursor})")
            cursor += draws
        alternate = outcome(draw, eligible, once)
        changes += cutoffs != once
        gem_changes += found != alternate[0]
        tier_changes += tier != alternate[1]
        group = by_source[source]
        group[0] += 1
        group[1] += found != alternate[0]
        group[2] += tier != alternate[1]
        ties += bool(eligible and draw in (crit, rare, epic))
        witness("closed-gem", i, found, int(draw <= gem))
        if skill > need and "ignore-surplus" not in witnesses:
            witness("ignore-surplus", i, gem, chances(0, luck, champion)[1][0])
        if skill < need and "unsigned-gap" not in witnesses:
            witness("unsigned-gap", i, pre[0], chances(0, luck, champion)[0][0])
        if champion and pre[0] == bits((1, 2)):
            witness("uncapped-boost", i, crit, bits(binary64(11, 20)))
        if not eligible:
            witness("ignore-eligibility", i, tier, outcome(draw, 1, cutoffs)[1])
        else:
            if draw == crit:
                witness("closed-critical", i, tier, 3 if draw < epic else 2 if draw < rare else 1)
            if draw < crit and draw == epic:
                witness("closed-epic", i, tier, 3)
            if epic <= draw < crit and draw == rare:
                witness("closed-rare", i, tier, 2)
            witness("skip-discard", i, draws, eligible + 2*tier)
        for name, applies in (("gem_equal", draw == gem), ("crit_equal", eligible and draw == crit),
                              ("rare_equal", eligible and rare > 0 and draw == rare),
                              ("epic_equal", eligible and epic > 0 and draw == epic),
                              ("floor_then_boost", champion and skill+5 < need and luck == 0),
                              ("ineligible", not eligible and draw < crit),
                              ("changed_gem", found != alternate[0]), ("changed_tier", tier != alternate[1])):
            if applies and name not in first:
                first[name] = dict(row=i, input=row, actual=[found, tier], rounded_once=list(alternate))
    if i != 240000 or cursor != 6618:
        raise ValueError("Incomplete decision or draw trace")
    rolls = i
    actions = gems = 0
    sizes = set()
    for i, row, observed in records("batch"):
        skill, need, luck, champion, n, *tape = row
        chance = chances(skill-need, luck, champion)[1][0]
        count = sum(x < chance for x in tape)
        witness("closed-batch", i, count, sum(x <= chance for x in tape))
        if len(tape) != n or [chance, count] != observed:
            raise ValueError(f"Gem batch mismatch at {i}")
        sizes.add(n)
        actions += n
        gems += count
    if i != 4096 or sizes != set(range(129)) | {65536} or len(witnesses) != 10:
        raise ValueError("Incomplete batch coverage")
    return dict(rolls=rolls, linked_draws=cursor, batches=i, actions=actions, gems=gems,
                eligible_threshold_ties=ties, changed_cutoffs=changes, changed_gems=gem_changes,
                changed_tiers=tier_changes, by_source=by_source, witnesses=witnesses, examples=first, mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
