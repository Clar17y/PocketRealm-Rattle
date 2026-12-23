"""Alter one schedule, identity, field or state transition at a time."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "mean-ceiling": ("compute_base", "sum / 2", "(sum + 1) / 2"),
    "min-not-max": ("compute_base", "kind == 1", "kind == 2"),
    "drop-minimum": ("compute_amount", "factor, 1)", "factor, 0)"),
    "lose-hundred": ("following", "100 < q", "100 <= q"),
    "delay-first": ("following", "if last < first", "if last + 1 < first"),
    "prefer-later": ("better", "best < r", "best <= r"),
    "allow-repeat": ("better", "last < r", "last <= r"),
    "reset-position": ("earliest", "pos + 1, rest", "pos, rest"),
    "lose-damage": ("earliest", "(s.0, pos, s.1)", "(s.0, pos, 0)"),
    "base-first": ("next_spell", "better(last, g, b.0) == 1", "better(last, g, b.0) == 1 && g != b.0"),
    "generated-source": ("next_spell", "(g, 0, damage)", "(g, 1, damage)"),
    "drop-raw": ("original", "1 + tail.0", "tail.0"),
    "lose-original": ("original", "*slot = (s.0, pos, s.1);", ""),
    "stale-row": ("merge", "*slot = row;", ""),
    "no-advance": ("merge", "damage, row.0, base, rest", "damage, last, base, rest"),
    "wrong-level": ("apply", "        s.9,", "        s.0,"),
    "report-truncation": ("apply", "p.drop_rate, count, complete)", "p.drop_rate, count, 0)"),
}

ALTERNATE = [
    ("compute_base", "(low as u64) + (high as u64)", "(high as u64) + (low as u64)"),
    ("better", "if best == 0 {\n            1\n        } else if best < r {\n            0\n        } else {\n            1\n        }",
               "if best == 0 || r <= best { 1 } else { 0 }"),
    ("merge", "(1 + tail.0, tail.1)", "(tail.0 + 1, tail.1)"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    if name == "drop-minimum":
        expected.append("returns-clause-floor_bound")
    if name == "delay-first":
        expected.append("overflow_sub-q")
    if name == "report-truncation":
        expected.append("returns-clause-complete")
    witnesses = expected if name in ("lose-hundred", "delay-first", "prefer-later") else []
    return expected, witnesses


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "spellbook", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("spellbook"),alt], "spellbook", {"list":"list"})
        for name, edit in FAULTS.items():
            reject(folder, "spellbook", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/spellbook/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
