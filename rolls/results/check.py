"""Recompute the roll measurements, coverage and table entries without a compiler."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game functions", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("df75361f002975557eb704c3f9936ccb4def4aaafbd11df7d0643182f9a4e2e2",
                "edfa84734df6a7f6d6f1d1e450f4463c8e8372ffabc872ea6c82d50c9bb2b290"),
    "shuffled": ("beedcca04bd7b63b0ea399440cd146f029690ff26c42234169b2e5d54512a5b6",
                 "a1cc262c8e78a60fedcfc1f090c556ae28ce2c78c0126a35bdaf7707289b4dc9"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "rolls/proofs/Invariants.antt"}
SOURCES.update("rolls/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 240000, 3307324167197714, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if (summary["rolls"], summary["batches"], summary["actions"], summary["gems"]) != (240000, 4096, 326032, 65422):
        raise ValueError("Unexpected replay counts")
    if any(model[k] != summary[k] for k in ("rolls", "batches", "actions", "gems")) or model["mismatches"]:
        raise ValueError("Model disagrees with the fixture")
    if (summary["checksum"] != data["checksum"] or summary["usage"] != {
            "0": 118638, "1": 64816, "5": 37199, "7": 12105, "9": 7242}):
        raise ValueError("Unexpected checksum or draw counts")
    if (summary["directed"], summary["linkedStart"], summary["linkedCount"],
            summary["linkedDraws"], model["linked_draws"]) != (129319, 129320, 4096, 6618, 6618):
        raise ValueError("Incorrect tape bounds")
    if (summary["equal"] != dict(gem=10452, crit=5227, rare=5226, epic=5226)
            or summary["counts"]["gem"] != 106321 or model["eligible_threshold_ties"] != 13985):
        raise ValueError("Unexpected win or equality counts")
    if model["by_source"] != dict(directed=[129319, 608, 2620], linked=[4096, 0, 0], mixed=[106585, 0, 0]):
        raise ValueError("Unexpected comparison by source")
    if (model["changed_cutoffs"], model["changed_gems"], model["changed_tiers"]) != (95305, 608, 2620):
        raise ValueError("Unexpected rounding differences")
    if len(model["witnesses"]) != 10 or any(w["expected"] == w["changed"] for w in model["witnesses"].values()):
        raise ValueError("Missing fault example")
    for i, count in enumerate((5, 7, 9), 1):
        ex = summary["examples"][str(count)]
        if (ex["firstStat"], ex["firstValue"], ex["stored"]) != ("attack", 7, {"luck": 3*i}):
            raise ValueError("Unexpected second roll")


def audit_text(data, text):
    verify_tables(data, LABELS, text)
    for grid in GRIDS:
        values = data[grid]["warm_ns"]
        baseline = median(row["rattle"] for row in values)
        for engine in ("game", "numeric"):
            ratio = median(row[engine] for row in values) / baseline
            if f"{ratio:.2f}×" not in text:
                raise ValueError(f"Missing {grid} {engine} ratio")
        wins = sum(row["rust"] < row["rattle"] for row in values)
        if f"{wins} of {len(values)} {grid}" not in text:
            raise ValueError(f"Incorrect {grid} comparison count")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data, summary, model = [json.loads((args.directory / f"{name}.json").read_text())
                            for name in ("timing", "reference", "model")]
    validate(data, summary, model, args.verify_sources)
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text())
        if (build["kernel_sha256"] != data["source_sha256"]["rolls/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
