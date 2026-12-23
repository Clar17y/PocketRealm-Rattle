"""Recompute the bonuses measurements, coverage and table entries without a compiler."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game projection", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("31001eec9eda99ed13956f02096c6a45bd6315fda0614585bc69676898fe0f85",
                "d2050f2f256dc029a4a45f938e12c90a691f7c740913384d6e312551cc02af2b"),
    "shuffled": ("b65710069aad8056d9c720a7c5f4337c2d8e0438ada619097316422ab8591945",
                 "e776c61a28fa7911b956ef77cc31cc9e2791484714f03c0facc7d836a59d8b74"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "rolls/game.mjs"}
SOURCES.update("bonuses/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 100000, 472470474540605, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if (summary["rows"], summary["directed"], summary["checksum"], model["mismatches"]) != (
            100000, 39924, data["checksum"], 0):
        raise ValueError("Incorrect replay coverage")
    for key, expected in (("rows", 100000), ("empty", 17782), ("repeated", 47466),
                          ("consumed", 247012), ("widths", [4160, 0, 6008, 6546, 14318, 49123, 11960, 7885])):
        if summary[key] != expected or model[key] != expected:
            raise ValueError(f"Incorrect {key}")
    if (model["reverse_order_changes"], model["literal_span_changes"], model["re_rounded_changes"],
            summary["nonDecimal"]) != (1099, 3588, 1680, 1680):
        raise ValueError("Unexpected rounding changes")
    if model["mixed"] != {"order": 41, "rounded": 271, "span": 0}:
        raise ValueError("Unexpected mixed comparisons")
    if (summary["totalDraws"] != 9 or summary["linked"] != dict(first=["epic", "attack", 7], stored={"luck": 9})
            or summary["examples"]["reRounded"]["actual"] != {"critChance": 0.11000000000000001}):
        raise ValueError("Incorrect linked or duplicate item")
    if len(summary["frequencies"]) != 12 or min(summary["frequencies"]) < 1:
        raise ValueError("Missing stat")
    if len(model["witnesses"]) != 11 or any(w["expected"] == w["changed"] for w in model["witnesses"].values()):
        raise ValueError("Missing fault example")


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
        if (build["kernel_sha256"] != data["source_sha256"]["bonuses/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
