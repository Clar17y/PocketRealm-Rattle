"""Compare custom chances against the original set-based model on exact roll bits."""
from collections import Counter
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from measure.paired import records
from roles.model import assign, MINI, SITE, bits, rounded

DATA = ROOT / "ordered/assignment"
HIGH = bits(rounded(20, 100))


def check_raw(row):
    n, a, b, c, d, chance, boss_chance, promotion, *rolls = row
    if len(rolls) != a+b+c+d:
        raise ValueError("Wrong draw count")
    # Unsigned order agrees after identifying the two encodings of zero.
    def value(bits):
        return 0 if bits == 1 << 63 else bits
    initial = sum((value(x) < value(chance)) << j for j, x in enumerate(rolls))
    # Use the fixed-rate set model on either side of the boss threshold.
    won = value(promotion) < value(boss_chance)
    used, elites, bosses, early, last, _ = assign([n, a, b, c, d, initial, 0 if won else MINI])
    codes = [((elites >> j) & 1) + 2*((bosses >> j) & 1) for j in range(len(rolls))]
    return [used, early, last, int(bool(bosses)), *codes]


def compare():
    counts = {}
    for grid in ("site", "mask"):
        for i, row, result in records(DATA, grid):
            if assign(row) != result:
                raise ValueError(f"Different reconstructed assignment at {grid} {i}")
        counts[grid] = i
    groups = {n: Counter(pairs=0, changed=0, sameTotal=0, lost=0, fewer=0, extra=0) for n in range(1, 5)}
    seen = Counter()
    total = promoted = lost_with_more = 0
    previous = None
    for i, row, answer in records(DATA, "raw"):
        if check_raw(row) != answer:
            raise ValueError(f"Different ordered codes at raw row {i}")
        total += answer[0]
        promoted += answer[3]
        # Rows 1–2 are the directed example. Each generated layout then has
        # 32 low/high pairs and two zero-chance controls.
        if not 3 <= i <= 2+332*66:
            continue
        _, pos = divmod(i-3, 66)
        layout = tuple(row[:5])
        if pos == 0:
            current = layout
        if current != layout:
            raise ValueError("Changed layout within comparison")
        if pos >= 64:
            rooms = row[0]
            if (row[5] != 0 or row[6] != (0 if pos == 64 else bits((1, 1)))
                    or sum(answer[1:3]) != max(rooms-2, 0) or answer[3] != int(pos == 65 and rooms >= 3)):
                raise ValueError("Zero-chance control changed")
            continue
        if pos % 2 == 0:
            if row[5:7] != [SITE, MINI]:
                raise ValueError("Incorrect low rates")
            previous, low = row, answer
            continue
        if row[5] != HIGH or previous[6:] != row[6:] or (low[0], low[3]) != (answer[0], answer[3]):
            raise ValueError("Different draws or promotion between rates")
        seen[layout] += 1
        before = {j for j, x in enumerate(low[4:]) if x == 1}
        after = {j for j, x in enumerate(answer[4:]) if x == 1}
        lost, delta = bool(before - after), len(after)-len(before)
        groups[row[0]].update(pairs=1, changed=int(before!=after), lost=int(lost),
                              sameTotal=int(delta==0 and before!=after), fewer=int(delta<0), extra=delta)
        lost_with_more += lost and delta > 0
    if len(seen) != 332 or set(seen.values()) != {32}:
        raise ValueError("Missing ordered layouts")
    return dict(rows=i, originals=counts, mismatches=0, draws=total, bosses=promoted,
                layouts=len(seen), bySize=groups, more_elites_but_lost_a_slot=lost_with_more)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
