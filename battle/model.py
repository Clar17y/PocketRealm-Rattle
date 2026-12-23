"""Check all threshold traces against a simulator and the first-hit inequality."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from duel.model import simulate
from measure.paired import records

DATA = ROOT / "ordered/battle"


def compare():
    ref = json.loads((DATA / "reference.json").read_bytes())
    stream = records(DATA, "threshold")
    total = rounds = draws = 0
    counts = {}
    for label, resource, code, cost in (("devastating_blow", 1, 6, 35), ("minor_heal", 2, 5, 20)):
        group = dict(pairs=0, bothWin=0, bothLose=0, lostWithMore=0, wonWithMore=0, byDamage=[])
        for damage in range(1, 61):
            defended = max(1, int(damage * (1 - 0.35)))
            channelled = damage * 3 // 2
            group["byDamage"].append(channelled - defended)
            for hp in range(1, 101):
                group["pairs"] += 1
                outcomes = []
                for n, hit in ((cost - 1, defended), (cost, channelled)):
                    i, row, trace = next(stream)
                    start = [hp, 100, 100, 0, 0, 0, 1, 1, code, 1]
                    start[resource] = n
                    other = [1, 100, 100, 1, 0, 0, damage, damage, 1, 0]
                    tape = [500, 500, 950, 0, 50, 950, 0, 50] + [500] * 794
                    if row != start + other + tape or simulate(row) != trace:
                        raise ValueError(f"Wrong input or projected trace at {i}")
                    alive = hp > hit
                    if trace[9] != hit or trace[6] != int(alive) or trace[0] != (1 if alive else 2):
                        raise ValueError(f"First-hit prediction failed at {i}")
                    if trace[2] != (8 if alive else 5):
                        raise ValueError(f"Wrong draw count at {i}")
                    if n == cost and not alive and trace[12 + 2*resource] != 0:
                        raise ValueError(f"Unpaid second action at {i}")
                    total += 1
                    rounds += trace[1]
                    draws += trace[2]
                    outcomes.append(trace[0])
                key = {(1, 1): "bothWin", (2, 2): "bothLose",
                       (1, 2): "lostWithMore", (2, 1): "wonWithMore"}[tuple(outcomes)]
                group[key] += 1
        if any(ref["byAction"][label][k] != v for k, v in group.items()):
            raise ValueError(f"Incorrect game counts for {label}")
        if group["lostWithMore"] != sum(group["byDamage"]):
            raise ValueError("Threshold count differs from the inequality")
        counts[label] = group
    if next(stream, None) is not None or (total, rounds, draws) != (ref["rows"], ref["rounds"], ref["draws"]):
        raise ValueError("Incorrect grid length or totals")
    return dict(rows=total, rounds=rounds, draws=draws, byAction=counts, mismatches=0)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
