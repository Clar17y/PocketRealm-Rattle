"""Check the initial target, proposed action, tick and final target in integer half units."""
from itertools import zip_longest
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/threat"


def target(rows, alive, *, latest=False):
    candidates = [(timer > 0, half, i if latest else -i, player)
                  for i, (player, half, timer) in enumerate(rows) if player in alive]
    return max(candidates)[-1] if candidates else 0


def evaluate(row, stats, examples, i):
    actor, operation, amount, n, *fields = row
    if len(fields) != 4*n:
        raise ValueError("Invalid table length")
    slots = [fields[j:j+4] for j in range(0, len(fields), 4)]
    alive = [{player for player, _, _, mask in slots if mask & bit} for bit in (1,2,4)]
    before = [(player, half, timer) for player, half, timer, _ in slots]
    match = next((j for j, (player, _, _) in enumerate(before) if player == actor), None)
    action, ticked, values = [], [], []
    for j, (player, half, timer) in enumerate(before):
        if j == match:
            half += [0, 2*amount, amount, 1000][operation]
            if operation == 3:
                timer = amount
        if half >= 1 << 34:
            raise ValueError("Priority overflow")
        action.append((player, half, timer))
        final = max(0, half-1000) if timer == 1 else half
        left = max(0, timer-1)
        ticked.append((player, final, left))
        values.extend((half,timer,final,left))
    targets = [target(table, ids) for table, ids in zip((before, action, ticked), alive)]
    if stats is not None:
        # Freeze the live set at the point of comparison to separate life
        # changes from the action and expiry effects.
        alternative = {
            "last_tie": target(before, alive[0], latest=True),
            "no_action": target(before, alive[1]),
            "no_tick": target(action, alive[2]),
            "drop_timer": target([(player, half, 0) for player, half, _ in action], alive[1]),
        }
        for name, expected in zip(alternative, (targets[0], targets[1], targets[2], targets[1])):
            if alternative[name] != expected:
                stats[name] += 1
                examples.setdefault(name, dict(row=i, expected=expected, changed=alternative[name]))
    return targets + values


def compare():
    stats = dict(last_tie=0, no_action=0, no_tick=0, drop_timer=0)
    examples, counts = {}, {}
    sizes = set()
    for name in ("party", "table"):
        with (DATA / f"{name}.in").open("rb") as a, (DATA / f"{name}.expected").open("rb") as b:
            for i, (row, answer) in enumerate(zip_longest(a,b),1):
                if not row or not answer:
                    raise ValueError("Unequal grid lengths")
                j, *fields = map(int,row.split())
                k, *results = map(int,answer.split())
                expected = evaluate(fields, stats if name == "party" else None, examples, i)
                if j != i or k != i or expected != results:
                    raise ValueError(f"Mismatch on {name} row {i}")
                counts[name] = i
                sizes.add(fields[3])
    if counts != dict(party=100000,table=8209) or sizes != set(range(33)) | {4096}:
        raise ValueError("Unexpected threat coverage")
    return dict(coverage=counts, mismatches=0, single_changes=stats, examples=examples)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
