"""Recompute the damage measurements, coverage and table entries without a compiler."""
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
    "ordered": ("c0dc542296f48f576a4fb3ffeddbb8f4544b018d5e961eb7a0f9f21af4f27be9",
                "ec4d84f58b3663a0d650002c7b7c92dbc7a08a84f6bab10076670451c64948f0"),
    "shuffled": ("818111b66f9e76c1d362661d7002a3d15324b2a033eb2e82c01926343e0895f9",
                 "b2d5d1b8e19f7c8171907fb5a908d6d70152860f994207ebfa8e304e8a3a72d7"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "threat/game.mjs", "measure/combat.mjs"}
SOURCES.update("damage/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 200000, 707424773190494, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(player=100002, mob=50000, strike=200000, edge=130)
    if model["coverage"] != counts or model["mismatches"] or any(summary[k] != n for k, n in counts.items()):
        raise ValueError("Unexpected grid sizes or mismatch")
    if summary["checksum"] != data["checksum"] or (summary["critical"], summary["ties"]) != (101364, 7202):
        raise ValueError("Unexpected critical or checksum counts")
    if (summary["floorChanges"], summary["exactChanges"]) != (7636, 667) or (
            model["late_changes"], model["integral"], model["exact_changes"]) != (7636, 193664, 667):
        raise ValueError("Wrong rounding comparison")
    if (summary["playerCapped"], summary["mobUncapped"], summary["directed"]) != (58104, 18458, 31739):
        raise ValueError("Unexpected cap or directed counts")
    gloves = summary["examples"]["gloves"]
    if ([g["bonus"] for g in gloves] != [0.19, 0.19000000000000003] or
            [g["threshold"] for g in gloves] != [0.24, 0.24000000000000005] or
            [g["result"][8] for g in gloves] != [100, 150]):
        raise ValueError("Incorrect glove order example")
    damage = summary["examples"]["damageGloves"]
    if ([g["bonus"] for g in damage] != [0.53, 0.5299999999999999] or
            [g["result"][8] for g in damage] != [203, 202]):
        raise ValueError("Incorrect critical damage example")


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
        if (build["kernel_sha256"] != data["source_sha256"]["damage/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
