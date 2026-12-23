"""Use separate name and round dictionaries to reconstruct the game projection."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/rotation"
sys.path.insert(0, str(ROOT))
from damage.model import mob
from measure.paired import records
from templates.model import action, name

INFINITY = 0x7ff0000000000000


def key(row):
    return b"mob_spell_" + bytes(name(row)[1:])


def unpack(words):
    count = words[14] + words[15]
    tail = iter(words[17:])
    spells = []
    for _ in range(count):
        round_, n = next(tail), next(tail)
        label = key([n, *(next(tail) for _ in range(n))])
        fields = [next(tail) for _ in range(7)]
        spells.append((round_, label, action(fields)))
    if next(tail, None) is not None:
        raise ValueError("Excess spell fields")
    return spells


def project(words, counts):
    split, capacity = words[14], words[16]
    spells = unpack(words)
    first, last, by_round = {}, {}, {}
    for i, (r, label, _) in enumerate(spells, 1):
        first.setdefault(label, i)
        last[label] = i
        if r > 0:
            by_round.setdefault(r, i)
    size = max(by_round, default=0 if spells else 1)
    fits = size <= capacity
    counts["sources"] += len(spells)
    counts["empty"] += not spells
    counts["unavailable"] += size == 0
    counts["tooSmall"] += not fits
    counts["slots"] += size
    counts["places"] += size if fits else 0
    counts["selected"] += len(by_round)
    counts["normal"] += size - len(by_round)
    output = [*words[:2], *mob(words[2:14]), INFINITY, INFINITY, 0, INFINITY, INFINITY, 0, size, int(fits)]
    for _, label, _ in spells:
        winner = last[label]
        output.extend([first[label], winner, *spells[winner - 1][2]])

    selected = set(by_round.values())
    for index in range(size):
        source = by_round.get(index + 1, 0)
        handle = winner = 0
        if source:
            label = spells[source - 1][1]
            handle, winner = first[label], last[label]
            if source != winner:
                counts["changedSource"] += 1
                counts["unusedWinner"] += winner not in selected
                counts["crossList"] += source <= split < winner
                counts["zeroRoundWinner"] += spells[winner - 1][0] == 0
                counts["refusedChanges"] += not fits
        if fits:
            output.extend([index, source, handle, winner])
    return output


def compare():
    counts = dict.fromkeys(("sources", "slots", "places", "unavailable", "empty", "tooSmall",
                            "selected", "changedSource", "unusedWinner", "crossList", "normal",
                            "zeroRoundWinner", "refusedChanges"), 0)
    for n, words, expected in records(DATA, "id"):
        label = key(words)
        if [len(label), *label] != expected:
            raise ValueError(f"Incorrect identifier at {n}")
    for i, words, expected in records(DATA, "build"):
        if project(words, counts) != expected:
            raise ValueError(f"Incorrect combatant at {i}")
    if (n, i) != (2182, 8192):
        raise ValueError("Unexpected grid lengths")
    return dict(names=n, rows=i, **counts, mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
