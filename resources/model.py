"""Check the full replay with integer-only, ties-to-even binary64 arithmetic."""
from functools import lru_cache
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/resources"
sys.path.insert(0, str(ROOT))
from raid.model import binary64


def bits(x):
    """Encode a nonnegative, normal dyadic or positive zero without converting to float."""
    n, d = x
    if not n:
        return 0
    if d & (d - 1):
        raise ValueError("Expected a power-of-two denominator")
    exponent = n.bit_length() - d.bit_length()
    shift = 53 - n.bit_length()
    significand = n << shift if shift >= 0 else n >> -shift
    if not -1022 <= exponent <= 1023 or significand * (1 << max(0, -shift)) != n << max(0, shift):
        raise ValueError("Not an exact normal binary64")
    return ((exponent + 1023) << 52) + significand - (1 << 52)


def scaled(x, factor):
    return binary64(x[0] * factor, x[1])


def add(x, y):
    return binary64(x[0]*y[1] + x[1]*y[0], x[1]*y[1])


def ceil_ratio(x, y):
    n, d = binary64(x[0] * y[1], x[1] * y[0])
    return (n + d - 1) // d


def linear(base, slope, level):
    return add(binary64(*base), scaled(binary64(*slope), level))


@lru_cache(maxsize=303)
def rates(kind, level):
    passive = linear(*[((2, 5), (1, 25)), ((1, 1), (1, 50)), ((1, 2), (3, 200))][kind], level)
    combat = linear(*[((0, 1), (0, 1)), ((10, 1), (1, 5)), ((5, 1), (3, 20))][kind], level)
    heal = linear(*[((2, 1), (1, 5)), ((5, 1), (3, 10)), ((3, 1), (1, 5))][kind], level)
    return passive, combat, heal


@lru_cache(maxsize=8192)
def gain(kind, level, elapsed):
    n, d = binary64(elapsed, 1000)
    a, b = rates(kind, level)[0]
    credit, denominator = binary64(n*a, d*b)
    return credit // denominator


def pool(kind, a, b, c, bonus, stored, elapsed, recovering):
    level = (a + b + c) // 3 if kind == 1 else a
    cap = [100, 100, 50][kind] + [5, 3, 3][kind]*level + bonus
    amount = stored if recovering and not kind else min(cap, stored + gain(kind, level, elapsed))
    return (level, cap, *map(bits, rates(kind, level)), amount, 0 if kind else cap, 0 if kind else cap//4)


def rest(kind, level, cap, current, turns):
    rate = rates(kind, level)[2]
    n, d = scaled(rate, turns)
    n = min(n, (cap-current)*d)
    credit = (n//d, 1) if kind else (n, d)
    used = max(int(turns > 0), ceil_ratio(credit, rate))
    restored = add((current, 1), credit)
    if restored[0] > cap * restored[1]:
        restored = cap, 1
    return used, bits(credit), bits(restored)


@lru_cache(maxsize=21)
def factor(rate):
    n, d = binary64(rate, 100)
    return binary64(d - n, d)


def tax(turns, rate):
    retention = factor(rate)
    n, d = scaled(retention, turns)
    return n//d, ceil_ratio((turns, 1), retention)


def validate(name, model, count, suffix):
    checked = 0
    with (DATA / f"{name}.in").open("rb") as source, (DATA / f"{name}.{suffix}").open("rb") as actual:
        for i, (row, observed) in enumerate(zip_longest(source, actual), 1):
            if row is None or observed is None:
                raise ValueError(f"Unequal lengths for {name} at {i}")
            idx, *args = map(int, row.split())
            got = tuple(map(int, observed.split()))
            expected = (i, *model(*args))
            if idx != i or got != expected:
                raise ValueError(f"{name} row {i} input {args}, observed {got}, model {expected}")
            checked += 1
    if checked != count:
        raise ValueError(f"Incomplete {name} grid")
    return checked


def witnesses():
    # Each pair is the specified integer or binary64 bit pattern, then the
    # changed expression on the same input. No rejected executable is run.
    hp_amount = rest(0, 1, 50, 0, 1)[1]
    denominator = factor(1)
    divided = binary64(denominator[1], denominator[0])
    examples = {
        "round-level": [pool(1, 1, 0, 0, 7, 9, 1667, 0)[0], (1 + 0 + 0 + 2) // 3],
        "floor-elapsed": [pool(0, 100, 100, 100, 0, 0, 500, 0)[5], gain(0, 100, 0)],
        "all-recovering": [pool(1, 0, 0, 0, 0, 0, 1000, 1)[5], 0],
        "fifth-hp": [pool(0, 0, 0, 0, 0, 0, 0, 0)[7], 100 // 5],
        "floor-hp": [hp_amount, bits((2, 1))],
        "free-full": [rest(1, 0, 50, 50, 1)[0], 0],
        "cap-used": [rest(1, 2, 1_000_000, 0, 15)[0], 15],
        "tax-down": [tax(1, 1)[1], divided[0] // divided[1]],
    }
    if any(original == changed for original, changed in examples.values()):
        raise ValueError("Missing distinguishing input")
    return examples


if __name__ == "__main__":
    suffix = sys.argv[1] if len(sys.argv) > 1 else "expected"
    if suffix not in ("actual", "expected"):
        raise SystemExit("usage: python3 resources/model.py [expected|actual]")
    counts = {name: validate(name, algorithm, count, suffix)
              for name, algorithm, count in [("pools", pool, 1161197), ("rest", rest, 362994), ("tax", tax, 1995924)]}
    print(json.dumps({"checked": counts, "differences": 0, "witnesses": witnesses()}, indent=2))
