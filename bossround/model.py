"""Check the ordered pairs both as complete boss rounds and as a threat inequality."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from boss.model import resolve
from measure.paired import records


def compare():
    data = records(ROOT / "ordered/bossround", "order")
    first = last = changes = pairs = 0
    for missing in range(301):
        for gap in range(301):
            pairs += 1
            for index in (0, 1):
                i, inputs, expected = next(data)
                if inputs[:5] != [2, 1, 10000, 0, 100]:
                    raise ValueError(f"Boss frame changed at {i}")
                actors = [inputs[5:19], inputs[19:]]
                healer, patient = actors[index], actors[1-index]
                if (healer[:10] != [20,100,100,6,0,0,0,2-index,0,0]
                        or patient[:10] != [1000-missing,100,100,0,0,0,0,0,gap,0]):
                    raise ValueError(f"Pair inputs changed at {i}")
                if resolve(inputs) != expected:
                    raise ValueError(f"Model and game differ at {i}")
                target = missing > gap or (missing == gap and index == 0)
                start = 10 + index * 18
                if expected[start + 15] != target or expected[start + 12] != target:
                    raise ValueError(f"Healer selection or death differs at {i}")
                if index == 0:
                    first += target
                else:
                    last += target
            changes += missing == gap
    if next(data, None) is not None:
        raise ValueError("Unexpected trailing pairs")
    return dict(rows=i, pairs=pairs, changes=changes, healerFirst=first, healerLast=last, mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
