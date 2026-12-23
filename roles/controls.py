"""Require the intended rejection for each table, placement or draw edit."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "inclusive": ("below", "draw < fp(n)", "draw <= fp(n)"),
    "site-rate": ("elite", "below(draw, 1, 10)", "below(draw, 1, 20)"),
    "three-only": ("room_count", "3 + ordinal(2, draw)", "3"),
    "fixed-draw": ("layout_draws", "count + if size < 2 { 0 } else { 1 }", "count + 1"),
    "no-third": ("promotion_active", "count >= 3", "count >= 4"),
    "skip-pair": ("select_boss", "final_size >= 2", "final_size > 2"),
    "copy-single": ("compute_clear", "        1\n", "        0\n"),
    "skip-empty": ("compute_pressure", "early.min(before_early + 1)", "early.min(before_early)"),
    "no-quota": ("compute_desired", "if count < 4 { 0 } else { 2 }", "0"),
    "wrong-slot": ("place", "later < after.saturating_sub(before)", "later <= after.saturating_sub(before)"),
    "no-demotion": ("place", "later < before.saturating_sub(after)", "later < 0"),
}

ALTERNATE = [
    ("promotion_active", "if count >= 3 && mobs > 0 { 1 } else { 0 }",
     "if count < 3 { 0 } else if mobs == 0 { 0 } else { 1 }"),
    ("place", "if later < before.saturating_sub(after)", "if before > after && later < before - after"),
    ("place", "if later < after.saturating_sub(before)", "if after > before && later < after - before"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    witnesses = ("copy-single", "fixed-draw", "no-quota", "no-third", "skip-empty")
    return expected, expected if name in witnesses else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, "roles", "alternate", ALTERNATE, replay=True)
        modes = {"single":"single", "layout":"layout", "quarters":"layout", "site":"site", "mask":"site"}
        prove_and_replay([Path("roles"), alt], "roles", modes)
        for name, edit in FAULTS.items():
            reject(parent, "roles", name, edit, *goals(name))


if __name__ == "__main__":
    main()
