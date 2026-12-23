"""Check both orderings analytically and replay the supplied previous fields."""
from collections import Counter
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from measure.paired import records
from support.model import apply, compare as original_comparison

DATA = ROOT / "ordered/healing"


def pair(c, d, manual_first):
    # Both casters have 100 HP. When everyone is full, any choice adds zero.
    if manual_first:
        c = min(100, c + 30)
    if c <= d:
        c = min(100, c + 30)
    else:
        d = min(100, d + 30)
    if not manual_first:
        c = min(100, c + 30)
    return c, d


def compare():
    original = original_comparison()
    differences = Counter()
    changed_hp = changed_fields = stale_totals = linked = actors = 0
    first_equal = None
    for i, (n, *raw), result in records(DATA, "carry"):
        if len(raw) != 12*n:
            raise ValueError(f"Bad actor count at {i}")
        rows = [raw[k:k+12] for k in range(0, len(raw), 12)]
        actors += n
        expected = apply([r[:9] for r in rows])
        changed_fields += expected != result
        for j, r in enumerate(rows):
            at = 1+6*j
            if not (r[0] and r[2] and r[3] in (1, 2)):
                expected[at+1:at+4] = r[9:]
            elif r[3] == 1:
                expected[at+1] = r[9]
        if result != expected:
            raise ValueError(f"Ordered party mismatch at {i}")
        if i <= 20000:
            x, y = divmod((i-1)//2, 100)
            c, d = x+1, y+1
            manual_first = i % 2 == 1
            hp = pair(c, d, manual_first)
            if (rows[2][0], rows[3][0]) != (c, d) or (result[13], result[19]) != hp:
                raise ValueError(f"Unexpected caster comparison at {i}")
            if manual_first:
                previous = hp
            else:
                gap = sum(previous) - sum(hp)
                differences[gap] += 1
                changed_hp += previous != hp
                if not gap and hp != previous and first_equal is None:
                    first_equal = [c, d, *previous, *hp]
        elif i > 20003:
            if i % 2 == 0:
                saved = result
            else:
                if n != saved[0]:
                    raise ValueError("Party size changed between calls")
                for j, r in enumerate(rows):
                    k = 1+6*j
                    if [r[0], *r[9:], r[8], 0] != saved[k:k+6]:
                        raise ValueError(f"Unlinked previous state at {i}")
                linked += 1
                actual = sum(result[1::6]) - sum(saved[1::6])
                naive = sum(result[3::6]) - sum(result[4::6])
                stale_totals += actual != naive
    return dict(original=original, rows=i, actors=actors, mismatches=0, pairs=sum(differences.values()),
                different_hp=changed_hp, by_gap=dict(sorted(differences.items())), first_equal=first_equal,
                changed_by_clearing=changed_fields, linked=linked, stale_totals=stale_totals)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
