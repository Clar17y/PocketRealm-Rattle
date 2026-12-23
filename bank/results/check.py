"""Recompute turn-bank timings and validate the saved traces and report."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game calculator", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("415c7280c0afbd3b282f25f174e9477962a56f7f78ff68393be72bcbd2ea71ed",
                "138e3a7e23b072502c7c7c704dbaa9eec0e3e1fa6a1bf48fc0e47d05bfd88b2d"),
    "shuffled": ("1fa6121a93dfcb06ea39665af1532d6ad43f82e8aa2b493581bb85c6dddde21d",
                 "5175d82f9d745d412bad49eeda3c8d97dad4610e106e48a358e07a664df9eef3"),
}
SOURCES = {
    "bank/bench.mjs", "bank/bench.rs", "bank/game.mjs", "bank/benchmark.py",
    "bank/replay/BUILD.bazel", "bank/replay/proofs/Lib.antt", "bank/replay/src/main.rt",
    "measure/compare.py", "measure/matched.py", "inventory/pinned.mjs",
}
SOURCES.update(base + name for base in ("", "regen/", "bank/")
               for name in ("src/lib.rt", "proofs/Lib.antt", "specs/Lib.antt", "BUILD.bazel"))


def validate(data, summary, sources):
    check(data, tuple(LABELS), 313584, 4409211101647, GRIDS, SOURCES, verify_files=sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Node engine mismatch")
    counts = summary["counts"]
    if any(len(counts[k]) != n or sum(counts[k]) != summary["calls"]
           for k, n in (("statuses", 5), ("reads", 4), ("updates", 4))):
        raise ValueError("Call counts do not reconcile")
    updates = sum(i*n for i, n in enumerate(counts["updates"]))
    if (updates != summary["proposals"] or updates != counts["statuses"][0] + counts["lostComparisons"]
            or summary["calls"] != 313584 or summary["distinctCalls"] != 313560
            or summary["choices"] != 125 or summary["mismatches"] != 0):
        raise ValueError("Inconsistent proposal or selector counts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data = json.loads((args.directory / "timing.json").read_text())
    summary = json.loads((args.directory / "summary.json").read_text())
    validate(data, summary, args.verify_sources)
    report(data, tuple(LABELS))
    if args.directory == HERE:
        build = json.loads((HERE / "build.json").read_text())
        if (build["kernel_sha256"] != data["source_sha256"]["bank/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build and measured sources or executables differ")
        verify_tables(data, LABELS, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS all saved timing cells")
