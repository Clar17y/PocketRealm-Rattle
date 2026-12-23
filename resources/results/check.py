"""Recompute resource timings, source provenance and counts without a compiler."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game calculators", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("68df170f6dc3f675486036e98881d47e231e01db204f073a1f37d1312913019a",
                "8e94af69a0eae4553a3f85a699d6c801abed4748e098b5bde6ad6273962f277c"),
    "shuffled": ("8d7a8e35b317d29ededb578d15355695a3c15a055d40f2268f2545b868821106",
                 "ae66e091ad17856202ee84b2664fcbbf5a669e0257d8a84ac387f9c9f2c7fe6b"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("resources/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 362994, 912243599654445, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = {"pools": 1161197, "rest": 362994, "tax": 1995924}
    if model["checked"] != counts or model["differences"] or any(summary[k] != n for k, n in counts.items()):
        raise ValueError("Unexpected grid coverage")
    if len(model["witnesses"]) != 8 or any(a == b for a, b in model["witnesses"].values()):
        raise ValueError("Missing fault witness")
    if (summary["ceiling"], summary["sweepPerKind"], summary["floorChanges"], summary["ceilChanges"]) != (
            [5058, 614, 312], 101000, 298, 270):
        raise ValueError("Unexpected rounding observations")
    if (summary["fractional"] != 72585 or
            summary["floorExample"] != dict(turns=2150, rate=6, net=2020, idealNet=2021) or
            summary["ceilExample"] != dict(turns=3807, rate=6, price=4051, idealPrice=4050)):
        raise ValueError("Inconsistent fractional or tax observations")
    for kind in ("stamina", "mana"):
        probe = summary["probes"][kind]
        if (probe["turns"], probe["charged"], probe["turnsLeft"]) != (15, 16, 84):
            raise ValueError("Unexpected service charge")


def audit_text(data, text):
    verify_tables(data, LABELS, text)
    for grid in GRIDS:
        values = data[grid]["warm_ns"]
        baseline = median(row["rattle"] for row in values)
        for engine in ("game", "numeric"):
            ratio = median(row[engine] for row in values) / baseline
            if f"{ratio:.2f}×" not in text:
                raise ValueError(f"Missing {grid} {engine} ratio")
        wins = sum(row["rattle"] < row["rust"] for row in values)
        if f"{wins} of {len(values)} {grid}" not in text:
            raise ValueError(f"Incorrect {grid} comparison count")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data, summary, model = [json.loads((args.directory / f"{name}.json").read_text())
                            for name in ("timing", "summary", "model")]
    validate(data, summary, model, args.verify_sources)
    report(data, tuple(LABELS))
    if args.directory == HERE:
        build = json.loads((HERE / "build.json").read_text())
        if (build["kernel_sha256"] != data["source_sha256"]["resources/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS all recorded tables")
