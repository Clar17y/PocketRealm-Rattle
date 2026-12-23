"""Check the saved bossround results and both benchmark panels."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from check_phase import panels, read, show

GRIDS = {
    "ordered": ("9f34f3933205cbefeb445e807ef70a6b573c0bdb9d987a3b75ba6de8ec598ff1",
                "5de2e9e2feb4d9833bb1603134fb5a75b5d385b47082a1e82e15d2a8d7e84174"),
    "shuffled": ("d4d474511581627063c3b24da5c77ed3a4c2034eb7243dc626d7c8a0853a78c8",
                 "4c894cc4e341ef20b741fa91feba951a3f8ee97460c78e1153f8ad5f974dfb74"),
}
NAMES = {"rust": "Rust", "native": "Rattle step", "rattle": "Rattle round"}
EXTRA = ["bossround/proofs/Invariants.antt", "measure/combat.mjs", "threat/game.mjs", "actions/BUILD.bazel", "actions/src/lib.rt", "actions/specs/Lib.antt", "actions/proofs/Lib.antt", "actions/proofs/Invariants.antt", "damage/BUILD.bazel", "damage/src/lib.rt", "damage/specs/Lib.antt", "damage/proofs/Lib.antt", "support/BUILD.bazel", "support/src/lib.rt", "support/specs/Lib.antt", "support/proofs/Lib.antt", "support/proofs/Invariants.antt", "threat/BUILD.bazel", "threat/src/lib.rt", "threat/specs/Lib.antt", "threat/proofs/Lib.antt", "threat/proofs/Invariants.antt", "healing/BUILD.bazel", "healing/src/lib.rt", "healing/specs/Lib.antt", "healing/proofs/Lib.antt", "healing/proofs/Invariants.antt"]


def coverage(ref, model):
    # For every integer gain, a tied healer wins priority only if placed first.
    totals = {"pairs": 301**2, "rows": 2 * 301**2, "changes": 301,
              "healerFirst": sum(range(1,302)), "healerLast": sum(range(301))}
    if model != {**totals, "mismatches": 0} or any(ref[k] != v for k,v in totals.items()):
        raise ValueError("Change in grid size, ties or targeted healer count")
    cases = []
    for missing in (199, 200, 201):
        for first in (True, False):
            selected = missing > 200 or (missing == 200 and first)
            cases.append(dict(id=2*(301*missing+200)+2-int(first), missing=missing,
                              healerFirst=first, playerThreat=100, healerThreat=missing/2,
                              target="healer" if selected else "patient",
                              endingHP=[0,1000] if selected else [20,935]))
    if ref["examples"] != cases:
        raise ValueError("Changed order or healing example")
    old = read(ROOT / "boss/results", "model")
    if (old["rounds"], old["potion_rows"], old["limit_rows"], old["v1_mismatches"],
            old["linked"], old["mismatches"]) != (24000,505,4032,183,15449,0):
        raise ValueError("Earlier grid coverage changed")


def example_rows(ref):
    for missing in (199, 200, 201):
        a,b = [case for case in ref["examples"] if case["missing"] == missing]
        yield (f"| {1000-missing} | {missing} | {a['healerThreat']:.1f} | "
               f"{a['target'].title()} | {b['target'].title()} |")


def audit(folder, verify):
    ref, model = (read(folder, name) for name in ("reference", "model"))
    coverage(ref, model)
    if folder.resolve() == HERE:
        lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        for entry in example_rows(ref):
            if lines.count(entry) != 1:
                raise ValueError(f"Wrong or repeated example {entry}")
    return panels(folder, HERE, "boss", "bossround", GRIDS, 661928085, 24000, EXTRA, NAMES, verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    show(*audit(args.directory, args.verify_sources))
    print("PASS bossround coverage and both panels")
