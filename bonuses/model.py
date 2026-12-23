"""Independent, ordered lists and integer fractions for equipment bonuses."""
from functools import lru_cache
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/bonuses"
sys.path.insert(0, str(ROOT))
from measure.ieee import ZERO, add, bits, decode, minimum, mul, rounded, sub

POOLS = {
    2: (4, 9, 6, 5, 8), 3: (4, 9, 5, 7, 8), 4: (4, 9, 5, 8), 5: (4, 9, 5, 6, 8),
    6: (6, 4, 9, 8), 7: (10, 7, 11, 1, 8), 8: (5, 8, 7), 9: (4, 9, 5, 8, 12),
    10: (8, 7, 10, 11, 6), 11: (8, 7, 6, 10, 11, 5), 12: (12, 8),
}
CLIP = rounded(999999999, 1000000000)
RANGES = {
    10: (rounded(3, 100), rounded(5, 100)), 11: (rounded(1, 10), rounded(2, 10)),
    0: (rounded(1, 10), rounded(3, 10)),
}


def eligible(kind, slot, base):
    if kind == 0:
        return ()
    if slot in POOLS:
        return POOLS[slot]
    keys = (1, 2, 3) if slot == 1 or kind == 1 else (4, 5)
    active = tuple(k for k in keys if base[k] > 0) or keys
    return active + ((10, 11, 7, 8) if slot else (6, 7, 8))


def nearest(value):
    n, d = value
    return (2*n+d) // (2*d)


def unit(raw, supplied):
    draw = decode(raw)
    return minimum(CLIP, draw) if supplied else draw


@lru_cache(maxsize=8192)
def value(key, base, u, simplify=False):
    fixed = key in (10, 11)
    lo, hi = RANGES[key if fixed else 0]
    span = rounded(1, 5) if simplify and not fixed else sub(hi, lo)
    percent = add(lo, mul(u, span))
    if fixed:
        return rounded(nearest(mul(percent, (100, 1))), 100)
    return max(1, nearest(mul(percent, (base, 1)))), 1


def compare():
    rows = DATA / "bonus.in"
    answers = DATA / "bonus.expected"
    widths = [0]*8
    repeated = different_order = re_rounded = different_span = empty = calls = 0
    witnesses = {}
    mixed = dict(order=0, rounded=0, span=0)

    def witness(name, row, correct, wrong):
        if name not in witnesses and correct != wrong:
            witnesses[name] = dict(row=row, expected=correct, changed=wrong)

    with rows.open("rb") as f, answers.open("rb") as g:
        for i, (inputs, results) in enumerate(zip_longest(f, g), 1):
            if inputs is None or results is None:
                raise ValueError("Different grid lengths")
            index, kind, slot, tier, supplied, *fields = map(int, inputs.split())
            if index != i or len(fields) != 18:
                raise ValueError(f"Malformed input at {i}")
            base = [0, *fields[:9], 0, 0, fields[9]]
            tape = fields[10:]
            pool = eligible(kind, slot, base)
            n = tier if pool else 0
            used = 0 if supplied else 2*n
            calls += used
            widths[len(pool)] += 1
            code = sum(k << (4*j) for j, k in enumerate(pool))
            expected = [i, code, len(pool), n, used]
            if kind == 1 and slot == 0 and not any(base[1:4]):
                witness("omit-ranged", i, code, 0x87621)
            if kind and slot == 7:
                witness("reorder-gloves", i, code, 0x81ba7)
            if not pool:
                witness("roll-empty", i, n, tier)
            if not supplied:
                witness("one-draw", i, used, n)
            if n < 4 and pool:
                x, y = mul(unit(tape[2*n], supplied), (len(pool), 1))
                witness("extra-pick", i, 0, pool[x // y])
            grouped = [[] for _ in range(13)]
            span_change = False
            for j in range(n):
                num, den = mul(unit(tape[2*j], supplied), (len(pool), 1))
                key = pool[num // den]
                changed = nearest((num, den))
                if changed < len(pool):
                    witness("round-index", i, key, pool[changed])
                u = unit(tape[2*j+1], supplied)
                amount = value(key, base[key], u)
                literal = value(key, base[key], u, True)
                span_change |= amount != literal
                if amount != literal:
                    witness("literal-span", i, bits(amount), bits(literal))
                if key in (10, 11) and "floor-fixed" not in witnesses:
                    lo, hi = RANGES[key]
                    x, y = mul(add(lo, mul(u, sub(hi, lo))), (100, 1))
                    witness("floor-fixed", i, bits(amount), bits(rounded(x // y, 100)))
                if key not in (10, 11) and base[key] == 0:
                    witness("zero-minimum", i, bits(amount), 0)
                grouped[key].append(amount)
                expected.extend([key, bits(amount)])
            expected.extend([0, 0]*(4-n))
            totals = []
            reverse = []
            pennies = []
            for group in grouped[1:]:
                total = backward = ZERO
                for p, q in zip(group, reversed(group)):
                    total = add(total, p)
                    backward = add(backward, q)
                totals.append(bits(total))
                reverse.append(bits(backward))
                if len(group) > 1:
                    witness("overwrite", i, totals[-1], bits(group[-1]))
                    witness("reverse", i, totals[-1], reverse[-1])
                pennies.append(bits(rounded(nearest(mul(total, (100, 1))), 100)))
            expected.extend(totals)
            if expected != list(map(int, results.split())):
                raise ValueError(f"Different item at {i}: {expected}, got {results!r}")
            repeated += any(len(group)>1 for group in grouped)
            empty += n == 0
            different_order += totals != reverse
            re_rounded += totals != pennies
            different_span += span_change
            if i > 39924:
                mixed["order"] += totals != reverse
                mixed["rounded"] += totals != pennies
                mixed["span"] += span_change
    if i != 100000 or len(witnesses) != 11:
        raise ValueError("Incomplete bonus grid")
    return dict(rows=i, mismatches=0, repeated=repeated, widths=widths, empty=empty, consumed=calls,
                reverse_order_changes=different_order, re_rounded_changes=re_rounded,
                literal_span_changes=different_span, mixed=mixed, witnesses=witnesses)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
