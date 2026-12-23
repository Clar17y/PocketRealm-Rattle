"""Challenge the complete draw-to-slot proof and check an alternate traversal."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "elite-equality": ("rolled", "draw < chance", "draw <= chance"),
    "boss-equality": ("gate", "draw < chance", "draw <= chance"),
    "reset-last": ("tally", "(x, 0, x)", "(x, 0, 0)"),
    "drop-first": ("tally", "x + s.0", "s.0"),
    "forget-previous": ("tally", "x + s.1", "x"),
    "ignore-clear": ("section", "0 < clear", "1 < clear"),
    "swap-ranks": ("section", "later_elites } else { later_trash", "later_trash } else { later_elites"),
    "boss-one-early": ("section", "rest_draws.len() == 0", "rest_draws.len() == 1"),
    "ignore-reservation": ("section", "roles::place(x, later, before, after, boss)", "roles::place(x, later, before, after, 0)"),
    "count-boss": ("section", "if 0 < boss { 0 } else { x }", "if 0 < boss { 1 } else { x }"),
    "stale-trash-count": ("section", "later_trash + trash", "later_trash"),
    "wrong-promotion": ("assign", "gate(boss_chance, draw)", "gate(chance, draw)"),
    "lost-prefix": ("assign", "chance, p.clear, 0, p.before_early", "chance, 1, 0, p.before_early"),
    "wrong-suffix": ("assign", "chance, 0, p.mini, p.before_final", "chance, 1, p.mini, p.before_final"),
    "skip-boss-draw": ("assign", "(p.used, p.after_early", "(a + b, p.after_early"),
}

# Use opposite branch order, compute both flags from the comparison and
# evaluate the two disjoint sections in reverse order.
ALTERNATE = [
    ("rolled", "if draw < chance { 1 } else { 0 }", "if !(draw < chance) { 0 } else { 1 }"),
    ("gate", "if draw < chance {", "if rolled(chance, draw) == 1 {"),
    ("assign", """    let _ = section(chance, p.clear, 0, p.before_early, p.after_early, early, prefix);
    let _ = section(chance, 0, p.mini, p.before_final, p.after_final, final_draws, suffix);""",
     """    let _ = section(chance, 0, p.mini, p.before_final, p.after_final, final_draws, suffix);
    let _ = section(chance, p.clear, 0, p.before_early, p.after_early, early, prefix);"""),
]


def goals(_name):
    return ["returns-clause-exact"], []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "assignment", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("roles")], "roles", {"site": "site", "mask": "site"})
        prove_and_replay([Path("assignment"), alt], "assignment", {"site": "site", "mask": "site", "raw": "raw"})
        for name, edit in FAULTS.items():
            reject(folder, "assignment", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/assignment/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
