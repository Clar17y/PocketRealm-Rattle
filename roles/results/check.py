"""Recompute the roles measurements, coverage and table entries without a compiler."""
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
    "ordered": ("050baea956453ed26d81d8996a48312483bbb00e5b1ac4d3a80b5b129da42b78",
                "e0f6b063a5d026144c417903f502df57c154a3fb528f4e0d0bd600bd5eab0d67"),
    "shuffled": ("9f365d987c424b930ccb377bc4276458a91d5de866c4697df8f36a935fab558c",
                 "22bb93f5eb7d25051a05a5e0cb826e6e90ea803d1b462b785efc6f3cd8fd5e0d"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("roles/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 50000, 378906151, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    coverage = {"single":10008, "layout":50000, "quarters":6, "site":50000, "mask":393226}
    if (model["coverage"] != coverage or model["mismatches"] or
            [summary[k] for k in ("single", "layouts", "quarters", "sites", "masks")] != list(coverage.values())):
        raise ValueError("Unexpected role coverage")
    if (model["distinct_layouts"], summary["layoutCount"], summary["maxMobs"], summary["checksum"]) != (
            332, 332, 20, data["checksum"]):
        raise ValueError("Unexpected layout range")
    if (summary["linkedUsed"], model["linked_draws"], summary["changed"]) != (533825,533825,16164):
        raise ValueError("Linked tape mismatch")
    if summary["flags"] != dict(mini=5844, replaced=607, earlierMoved=9218, finalFull=5694, belowTwo=0):
        raise ValueError("Unexpected assignments")
    if model["sensitivity"] != {"skip-empty":32535, "copy-single":463, "no-quota":1537, "no-move":229682}:
        raise ValueError("Model alternatives changed")
    if (summary["examples"]["clearThenReplace"]["output"] != [5,12,0,1,1,2]
            or model["examples"]["copy-single"]["altered"] != [5,9,0,1,1,2]):
        raise ValueError("Wrong slot example")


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
        if (build["kernel_sha256"] != data["source_sha256"]["roles/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
