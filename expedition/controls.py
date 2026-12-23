"""Check room placement, draws and phase transition obligations."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "shuffle-boss": ("layout","size - 2","size - 1"),
    "short-index": ("index","top + 1","top"),
    "skip-swap": ("compute_source","let b = swap_pos(a, 2, j2);","let b = a;"),
    "tier-middle": ("compute_room_kind","origin < 3","origin < 2"),
    "no-middle-extra": ("compute_choices","if tier == 0","if tier < 2"),
    "missing-event": ("compute_event","if kind == 3","if kind == 2"),
    "fixed-consumes": ("compute_uses","if slot < fixed","if slot > fixed"),
    "wrong-boss": ("compute_member_code","if kind == 4 {\n        7","if kind == 4 {\n        6"),
    "trash-add": ("compute_member_code","5 + x","x"),
    "ignore-identity": ("compute_same","if linked == 0","if linked == 1"),
    "quarter-tie": ("phase","cap < 4 * hp","cap <= 4 * hp"),
    "half-tie": ("phase","cap < 2 * hp","cap <= 2 * hp"),
    "sticky-last": ("phase","linked, 3) == 1 {\n        second","linked, 3) == 1 {\n        3"),
}

ALTERNATE = [
    ("index","if top < chosen { top } else { chosen }","chosen.min(top)"),
    ("swap_pos","if p == i {\n        j\n    } else if p == j {\n        i",
     "if p == j {\n        i\n    } else if p == i {\n        j"),
    ("compute_same","if linked == 0 {\n        0\n    } else if current == target",
     "if linked != 0 && current == target"),
]


def goals(name):
    if name == "shuffle-boss":
        return ["returns-clause-draws","returns-clause-draws_bound"],["returns-clause-draws"]
    simple = {"short-index","quarter-tie","half-tie","sticky-last"}
    expected = ["returns" if name in simple else "returns-clause-exact"]
    return expected,expected if name in ("skip-swap","missing-event","half-tie") else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"expedition","alternate",ALTERNATE,replay=True)
        modes = {name:name for name in ("layout","phase")}
        prove_and_replay([Path("expedition"),alt],"expedition",modes)
        for name,edit in FAULTS.items():
            reject(parent,"expedition",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/expedition/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
