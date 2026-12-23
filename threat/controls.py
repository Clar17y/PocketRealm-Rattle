"""Deliberately break search, row accounting and target priority separately."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "nonzero-start": ("fresh", "half: 0", "half: 1"),
    "last-match": ("first", "found == 0 && x == player", "x == player"),
    "last-tie": ("winner", "best < x", "best <= x"),
    "half-damage": ("delta_half", "2 * amt", "amt"),
    "double-heal": ("delta_half", "        amt\n", "        2 * amt\n"),
    "unmatched-update": ("transition", "if 0 < matched { delta_half", "if 0 <= matched { delta_half"),
    "stack-time": ("transition", "{ amount } else { timer }", "{ timer.saturating_add(amount) } else { timer }"),
    "early-expiry": ("transition", "if duration == 1", "if duration == 2"),
    "keep-bonus": ("transition", "updated.saturating_sub(1000)", "updated"),
    "frozen-timer": ("transition", "duration.saturating_sub(1)", "duration"),
    "ignore-taunt": ("priority", "base + 17179869184", "base"),
    "dead-live": ("priority", "if 0 < alive", "if 0 <= alive"),
}

ALTERNATE = [
    ("first", "if found == 0 && x == player", "if x == player && found == 0"),
    ("transition", "updated.saturating_sub(1000)", "if updated < 1000 { 0 } else { updated - 1000 }"),
    ("transition", "duration.saturating_sub(1)", "if duration == 0 { 0 } else { duration - 1 }"),
]


def goals(name):
    if name in ("last-match", "last-tie"):
        return ["loop-x-preserved"], []
    fields = {
        "nonzero-start": ["half"], "unmatched-update": ["updated"], "stack-time": ["duration"],
        "early-expiry": ["ticked"], "keep-bonus": ["ticked"], "frozen-timer": ["left"],
        "ignore-taunt": ["exact", "live_taunter_bound"], "dead-live": ["exact", "dead_zero"],
    }.get(name, ["exact"])
    clauses = ["returns-clause-" + field for field in fields]
    return clauses, [] if name in ("dead-live", "double-heal") else clauses


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "threat", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("threat"), other], "threat", {"party":"party", "table":"table"})
        for name, edit in FAULTS.items():
            reject(parent, "threat", name, edit, *goals(name))


if __name__ == "__main__":
    main()
