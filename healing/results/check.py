"""Check the saved healing results and both benchmark panels."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from check_phase import panels, read, show

GRIDS = {
    "ordered": ("db2a7e66d6d09594e370cceca20c66dda6f6dee38cc6d6fe26479a625e39ca52",
                "225e714d6f5bc22c494fe4e6991dd910ed14afa5650b419ad09e9b96b2b1a43e"),
    "shuffled": ("b20a39bfebcfcc350a556077bd1deb83dabdd9e53fa71dc4e94e74631e34ba83",
                 "f860bca704fab53a5b07aa12c60e6277230a640ddd238a951d71986a70fa9fcb"),
}
NAMES = {"rust": "Rust", "native": "Rattle step", "rattle": "Rattle phase"}
EXTRA = ["measure/combat.mjs", "threat/game.mjs", "support/proofs/Invariants.antt", "healing/proofs/Invariants.antt"]


def coverage(ref, model):
    if model["original"] != read(ROOT / "support/results", "model"):
        raise ValueError("Original groups changed")
    if any(ref[key] != model[key] for key in ("actors", "rows", "pairs")):
        raise ValueError("Different sample sizes")
    if (model["rows"], model["actors"], model["pairs"], model["mismatches"]) != (24099, 102510, 10000, 0):
        raise ValueError("Unexpected supplemental coverage")
    gaps = {int(k): v for k, v in model["by_gap"].items()}
    if (sum(gaps.values()) != ref["pairs"] or min(gaps) != 0 or max(gaps) != ref["largestGap"]
            or max(gaps) != 30 or gaps[30] != 1 or gaps[0] != 8665
            or ref["byOrder"] != dict(manual=1335, equal=8665, automatic=0)
            or ref["differentHp"] != model["different_hp"] or model["different_hp"] != 2535
            or ref["sameTotalDifferentHp"] != model["different_hp"] - 1335):
        raise ValueError("Incorrect order comparison")
    if (ref["negativeHeals"], ref["negativeThreat"]) != (1, 1):
        raise ValueError("Unexpected negative values in the supplemental grid")
    if (model["first_equal"] != [1, 1, 31, 31, 61, 1] or model["linked"] != ref["pairedRounds"]
            or (model["linked"], model["stale_totals"], model["changed_by_clearing"]) != (2048, 1861, 1981)
            or (ref["preservedOnSkip"], ref["preservedOnSelf"]) != (9626, 1751)):
        raise ValueError("Incorrect linked call or equal-total result")
    if ref["examples"]["oldState"]["answer"] != [
            4, 20, 42, 10, 0, 14, 0, 0, 17, 8, 0, 1, 0, 90, 4, 0, 20, 0, 17, 100, 3, 7, 0, 4, 0]:
        raise ValueError("Old fields or negative healing changed")
    for name, manual in (("manualFirst", True), ("automaticFirst", False)):
        raid = ref["raid"][name]
        expected = {"A": [100, 30, 70, 15] if manual else [100, 0, 70, 0],
                    "B": [100, 30, 70, 15], "C": [100, 0, 100, 0], "D": [100 if manual else 70, 0, 100, 0]}
        log = [["A", "C", 30], ["B", "D", 30]] if manual else [["B", "C", 30]]
        if raid != dict(draws=1, result=expected, log=log):
            raise ValueError(f"Unexpected raid observation for {name}")


def audit(folder, verify):
    ref, model = (read(folder, name) for name in ("reference", "model"))
    coverage(ref, model)
    if folder.resolve() == HERE:
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        winners = ref["byOrder"]
        rows = {"More total HP restored": winners["manual"],
                "Equal total, different distribution": ref["sameTotalDifferentHp"],
                "Same final HP for both recipients": ref["pairs"] - ref["differentHp"],
                "Less total HP restored": winners["automatic"]}
        for label, value in rows.items():
            if text.splitlines().count(f"| {label} | {value:,} |") != 1:
                raise ValueError(f"Missing comparison for {label}")
    return panels(folder, HERE, "support", "healing", GRIDS, 975498089, 30000, EXTRA, NAMES, verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    show(*audit(args.directory, args.verify_sources))
    print("PASS healing coverage and both panels")
