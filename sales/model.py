"""Check calculator and sale outputs without executing JavaScript or Rattle."""
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from raid.model import binary64

DATA = ROOT / "ordered/sales"
LIMIT = 2**31 - 1


def price(base, rank, current, maximum, rational=False):
    if not base:
        return 0
    scaled = base << rank
    if current * 2 >= maximum:
        return scaled
    if rational:
        return max(1, scaled * current // maximum)
    a, b = binary64(current, maximum)
    n, d = binary64(scaled * a, b)
    return max(1, n // d)


def sale(row, rational=False):
    owned, equipped, stashed, bound, *rest = row
    base, rank, current, maximum, stock, qty, whole, gold = rest
    want = stock if whole else qty
    errors = (not owned, equipped, stashed, bound, not base, not 0 < want <= stock)
    first = next((i for i, reject in enumerate(errors, 1) if reject), 0)
    sold = 0 if first else want
    left = stock - sold
    earned = sold * price(base, rank, current, maximum, rational)
    after = gold + earned
    action = 0 if first else 1 if left else 2
    return first, sold, left, earned, after, action, int(after <= LIMIT)


def rows(name, suffix):
    with (DATA / f"{name}.in").open("rb") as src, (DATA / f"{name}.{suffix}").open("rb") as answers:
        for i, (a, b) in enumerate(zip_longest(src, answers), 1):
            if a is None or b is None:
                raise ValueError(f"{name} row count mismatch at {i}")
            fields = tuple(map(int, a.split()))
            observed = tuple(map(int, b.split()))
            if fields[0] != i or observed[0] != i:
                raise ValueError(f"Wrong {name} ID at {i}")
            yield i, fields[1:], observed[1:]


def compare(suffix):
    result = {}
    witnesses = {}

    def witness(index, fault, field, before, wrong):
        if before != wrong and fault not in witnesses:
            witnesses[fault] = dict(row=index, field=field, actual=before, changed=wrong)

    for name in ("quote", "sale", "bulk"):
        differences = 0
        first = None
        count = 0
        for i, inputs, actual in rows(name, suffix):
            expected = (price(*inputs),) if name == "quote" else sale(inputs)
            if expected != actual:
                raise ValueError(f"{name} row {i}, {inputs}, observed {actual}, expected {expected}")
            if name == "sale" and len(witnesses) < 8:
                # Demonstrate an affected wire field on an actual input for
                # each local edit. The rejected Rattle programs never run.
                owned, equip, stash, _, base, rank, cur, maximum, stock, qty, whole, _ = inputs
                status, sold, left, earned, after, action, fits = actual

                if status == 0:
                    if maximum and 2 * cur == maximum:
                        witness(i, "half-inclusive", "earned", earned, max(1, (base << rank) // 2) * sold)
                    if cur == 0 and maximum:
                        witness(i, "no-minimum", "earned", earned, 0)
                    if whole and qty == 0:
                        witness(i, "ignore-whole", "status", status, 6)
                    if sold == stock:
                        witness(i, "exact-rejected", "status", status, 6)
                    witness(i, "underpay", "earned", earned, earned // 2)
                    witness(i, "reverse-write", "action", action, 2 if left else 1)
                if owned and equip and stash:
                    witness(i, "wrong-priority", "status", status, 3)
                if after == LIMIT + 1:
                    witness(i, "limit-inclusive", "fits", fits, 1)
            rational = (price(*inputs, rational=True),) if name == "quote" else sale(inputs, rational=True)
            if rational != actual:
                differences += 1
                if first is None:
                    first = dict(row=i, inputs=inputs, actual=actual, rational=rational)
            count = i
        if count != {"quote": 520260, "sale": 181926, "bulk": 103912}[name]:
            raise ValueError(f"Unexpected size of {name} grid")
        result[name] = dict(rows=count, rational_differences=differences, first=first, mismatches=0)

    # The batch file comes from the real bulk call, not the line function.
    lines = rows("bulk", suffix)
    batches = 0
    with (DATA / "batches.tsv").open() as f:
        for batches, record in enumerate(f, 1):
            length, balance, final, count = map(int, record.split())
            if not 1 <= length <= 50:
                raise ValueError("Invalid batch length")
            sold = 0
            for _ in range(length):
                _, fields, actual = next(lines)
                if fields[-2:] != (1, balance):
                    raise ValueError(f"Broken bulk chain for batch {batches}")
                if actual[0] == 0:
                    sold += 1
                balance = actual[4]
            if (sold, balance) != (count, final):
                raise ValueError(f"Bulk result differs for batch {batches}")
    if batches != 4098 or next(lines, None) is not None:
        raise ValueError("Invalid batch coverage")
    result["batches"] = batches
    if len(witnesses) != 8:
        raise ValueError("Missing fault witness")
    result["witnesses"] = witnesses
    return result


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "expected"
    if target not in ("expected", "actual"):
        raise SystemExit("usage: python3 sales/model.py [expected|actual]")
    print(json.dumps(compare(target), indent=2))
