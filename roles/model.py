"""Independent set-based replay of room layouts and encounter roles."""
from itertools import zip_longest
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/roles"
sys.path.insert(0, str(ROOT))
from measure.ieee import bits, decode, mul, rounded

NORMAL, SITE, MINI = [bits(rounded(n, 100)) for n in (5, 10, 35)]


def single(row):
    draw, = row
    return [int(draw < NORMAL), int(draw < SITE)]


def layout(row):
    size, draw, *per_room = row
    count = [1, 2, 3 + int(draw >= bits((1, 2)))][size]
    minimum, width = [(2, 3), (3, 3), (2, 4)][size]
    lengths = [0]*4
    for i in range(count):
        n, d = mul((width, 1), decode(per_room[i]))
        lengths[i] = minimum + n//d
    return [count, *lengths, sum(lengths), count+int(size == 2)]


def assign(row, *, change=None):
    rooms, *lengths, initial, draw = row
    total = sum(lengths)
    if not 0 <= rooms <= 4 or any(lengths[rooms:]) or total > 20 or initial >> total:
        raise ValueError("Invalid room description")
    start = total - (lengths[rooms-1] if rooms else 0)
    all_slots = set(range(total))
    last = set(range(start, total))
    elite = {i for i in all_slots if initial & (1 << i)}
    boss = set()
    enabled = rooms >= 3 and total > 0
    if enabled:
        if len(last) >= 2 and draw < MINI:
            boss.add(total-1)
            elite -= boss
        if not last:
            if all_slots - elite and change != "skip-empty":
                elite.add(max(all_slots - elite))
        elif not last & elite:
            if not boss and len(elite) == 1 and change != "copy-single":
                elite.clear()
            elite.add(max(last - boss))
        if rooms >= 4 and change != "no-quota":
            while len(elite) < 2 and all_slots - elite - boss:
                elite.add(max(all_slots - elite - boss))
        if change != "no-move":
            while last - elite - boss and elite - last:
                dst = max(last - elite - boss)
                src = max(elite - last)
                elite.remove(src)
                elite.add(dst)
    if elite & boss or (elite | boss) - all_slots:
        raise ValueError("Invalid occupancy")
    return [total + int(enabled), sum(1 << i for i in elite), sum(1 << i for i in boss),
            len(elite-last), len(elite & last), len(elite)]


def records(name):
    with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.expected").open("rb") as answers:
        for i, (a, b) in enumerate(zip_longest(rows, answers), 1):
            if not a or not b:
                raise ValueError(f"Missing {name} row")
            j, *row = map(int, a.split())
            k, *actual = map(int, b.split())
            if i != j or i != k:
                raise ValueError(f"Unexpected {name} ID")
            yield i, row, actual


def compare():
    coverage, examples = {}, {}
    changed = dict.fromkeys(("skip-empty", "copy-single", "no-quota", "no-move"), 0)
    linked = 0
    lengths = []
    for name, fn in (("single", single), ("layout", layout), ("quarters", layout), ("site", assign), ("mask", assign)):
        for i, row, actual in records(name):
            expected = fn(row)
            if expected != actual:
                raise ValueError(f"{name} {i} {row}: {actual}, expected {expected}")
            coverage[name] = i
            if name == "layout":
                lengths.append(actual[:5])
                linked += actual[-1]
            if name == "site":
                if lengths[i-1] != row[:5]:
                    raise ValueError("The role input differs from its layout")
                linked += actual[0]
            if name == "mask":
                for fault in changed:
                    other = assign(row, change=fault)
                    if other != expected:
                        changed[fault] += 1
                        examples.setdefault(fault, dict(row=i, expected=expected, altered=other))
    if coverage != {"single":10008, "layout":50000, "quarters":6, "site":50000, "mask":393226}:
        raise ValueError("Incomplete replay")
    return dict(coverage=coverage, mismatches=0, distinct_layouts=len(set(map(tuple,lengths))),
                linked_draws=linked, sensitivity=changed, examples=examples)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
