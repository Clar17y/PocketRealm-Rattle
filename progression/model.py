"""Check XP grants with integer binary64 rounding and an independent threshold index."""
from bisect import bisect_right
from functools import lru_cache
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/progression"
sys.path.insert(0, str(ROOT))
from raid.model import binary64
from resources.model import add, bits, scaled

THRESHOLDS = [0] + [10 * n**3 if n < 10 else 100 * n**2 for n in range(2, 101)]
if not all(a < b for a, b in zip(THRESHOLDS, THRESHOLDS[1:])):
    raise ValueError("Non-increasing curve")


def level(total):
    return bisect_right(THRESHOLDS, total)


@lru_cache(maxsize=20000)
def efficiency(active, limit):
    if active >= limit:
        return 0, 1
    n, d = binary64(active, limit)
    square, denom = binary64(n*n, d*d)
    return binary64(denom - square, denom)


@lru_cache(maxsize=10201)
def multiplier(guild, shop):
    n, d = add(binary64(guild, 100), binary64(shop, 100))
    return binary64(3, 2) if 2*n >= d else binary64(d+n, d)


def grant(row):
    group, total, stored, window, raw, guild, shop, character, old, points, last, now, hour = row
    limit = 7000 if group == 0 else 10000
    reset = now - last >= 43_200_000
    active = 0 if reset else window
    factor = efficiency(active, limit)
    n, d = scaled(factor, raw)
    base = (2*n+d) // (2*d)
    p, q = scaled(multiplier(guild, shop), base)
    credit = p // q
    c, e = scaled(binary64(3, 10), credit)
    earned = c // e
    final, current = level(total+credit), level(character+earned)
    return (limit, hour//12, int(reset), bits(factor), base, level(total+base), active+base,
            int(active+base >= limit), credit, total+credit, final, max(0, final-stored),
            earned, character+earned, current, points+max(0, current-old))


def records(name):
    with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.expected").open("rb") as answers:
        for i, (row, answer) in enumerate(zip_longest(rows, answers), 1):
            if row is None or answer is None:
                raise ValueError(f"Unequal grid lengths at {name} {i}")
            row_id, *inputs = map(int, row.split())
            values = tuple(map(int, answer.split()))
            if row_id != i or values[0] != i:
                raise ValueError(f"Unexpected {name} ID at row {i}")
            yield i, inputs, values[1:]


def compare():
    witnesses = {}

    def witness(name, i, field, value, wrong):
        if value != wrong and name not in witnesses:
            witnesses[name] = dict(row=i, field=field, expected=value, changed=wrong)

    i = 0
    for i, (xp, supplied), observed in records("curve"):
        gap = 0 if supplied == 100 else max(0, THRESHOLDS[supplied] - xp)
        wanted = THRESHOLDS[supplied-1], level(xp), gap
        if wanted != observed or (i <= 1_000_002 and xp != i-1):
            raise ValueError(f"Curve {i}: {observed}, expected {wanted}")
        if supplied == 1:
            witness("charge-level-one", i, "threshold", wanted[0], 10)
        if xp == THRESHOLDS[1]:
            witness("reject-equal", i, "level", wanted[1], 1)
    if i != 1_000_502:
        raise ValueError("Incomplete XP curve")
    size = i

    rounded_boost_disagreements = changed_levels = changed_character = 0
    low_levels = max_levels = 0
    first_change = None
    for i, inputs, actual in records("grant"):
        expected = grant(inputs)
        if expected != actual:
            raise ValueError(f"Grant {i}: {inputs}, observed {actual}, model {expected}")
        _, _, _, window, raw, guild, shop, _, _, _, last, now, _ = inputs
        limit, _, reset, _, base, unboosted, new_window, _, boosted, _, final, _, character = actual[:13]
        n, d = scaled(efficiency(0 if reset else window, limit), raw)
        if now-last == 43_200_000:
            witness("late-reset", i, "reset", reset, 0)
        witness("floor-gain", i, "base_gain", base, n // d)
        witness("boost-window", i, "window_after", new_window, (0 if reset else window)+boosted)
        witness("clamp-window", i, "window_after", new_window, min(limit, new_window))
        witness("skip-relevel", i, "level", final, unboosted)
        c, e = scaled(binary64(3, 10), base)
        witness("base-character", i, "character_gain", character, c // e)
        for bracket in (unboosted, final, actual[14]):
            low_levels += bracket <= 10
            max_levels += bracket == 100
        ideal = base * (100 + min(50, guild + shop)) // 100
        if ideal != boosted:
            rounded_boost_disagreements += 1
            changed_levels += final != level(inputs[1] + ideal)
            n, d = scaled(binary64(3, 10), ideal)
            changed_character += n // d != character
            if first_change is None:
                first_change = dict(row=i, base=base, guild=guild, shop=shop, actual=boosted, ideal=ideal)
    if i != 200000 or len(witnesses) != 8:
        raise ValueError("Incomplete grant or witness coverage")
    probes = list(records("threshold"))
    if len(probes) != 2 or any(grant(row) != result for _, row, result in probes):
        raise ValueError("Supplemental level threshold checks failed")
    return dict(curve=size, grants=i, exact_percent_changes=rounded_boost_disagreements,
                threshold_probes=len(probes),
                skill_level_changes=changed_levels, character_gain_changes=changed_character,
                first_change=first_change, lookups_at_most_10=low_levels, lookups_at_100=max_levels,
                witnesses=witnesses, mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
