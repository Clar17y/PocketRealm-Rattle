"""Recompute the events measurements, coverage and table entries without a compiler."""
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
    "ordered": ("7cfc2eda51e9080ce40ea0144e21017408a37cc0d27f5efc6d3e86e03c5aa5bc",
                "cb83e11dfcfb7ef8015becbd1d7e53096622b331a63b926a0f223b4ac6ee6318"),
    "shuffled": ("99310721a4d7c498c0ea63d54501c32a31f965e0d5d9d1dfa9067bb1976f08b4",
                 "6d815e41cbf43a098898a1b06bb60f1c7d04e3f107fbb746fd8b24e69e287905"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "events/proofs/Invariants.antt"}
SOURCES.update("events/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 160000, 499539683394, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(target=256, effects=55623, mob=32851, gather=160000)
    if model["coverage"] != counts or model["mismatches"] or any(summary[k] != n for k, n in counts.items()):
        raise ValueError("Unexpected grid counts")
    if (summary["checksum"], summary["requests"], summary["matches"], summary["identity"]) != (
            data["checksum"], 100000, 85, 91):
        raise ValueError("Unexpected matched sample")
    if (summary["overshoot"], summary["unflaggedExcess"], model["reclip_changes"],
            model["per_action_floor_changes"]) != (28162, 5368, 28162, 53833):
        raise ValueError("Unexpected bonus comparison")
    if (summary["orderChanges"], summary["costChanges"], model["reversed_yield"],
            model["reversed_cost"]) != (1714, 68, 1714, 68):
        raise ValueError("Unexpected order comparison")
    if (summary["denied"], summary["deletions"], summary["updates"]) != (6817, 46036, 47147):
        raise ValueError("Unexpected service outcomes")
    examples = summary["examples"]
    if (examples["excess"]["result"] != [30,1,1,30,4,4,6,0,2,1]
            or examples["excess"]["capacityLimited"] or examples["label"]["title"] != "Wood shortage"
            or examples["label"]["inputs"] != [30,8,2,1.5]):
        raise ValueError("Unexpected service examples")
    if model["examples"]["cost"] != dict(row=1023, actual=250, changed=251):
        raise ValueError("Missing event order example")
    for key, step in (("conflict", "spend-update"), ("last", "spend-delete")):
        if summary[key] != dict(error="NODE_STATE_CHANGED", steps=step):
            raise ValueError("Conditional write handling differs")
    if len(model["witnesses"]) != 11 or any(w["expected"] == w["changed"] for w in model["witnesses"].values()):
        raise ValueError("Missing challenged expression")


def audit_text(data, text):
    verify_tables(data, LABELS, text)
    for grid in GRIDS:
        values = data[grid]["warm_ns"]
        baseline = median(row["rattle"] for row in values)
        for engine in ("game", "numeric"):
            ratio = median(row[engine] for row in values) / baseline
            if f"{ratio:.2f}×" not in text:
                raise ValueError(f"Missing {grid} {engine} ratio")
        rust = median(row["rust"] for row in values)
        if f"{rust/baseline:.2f}×" not in text:
            raise ValueError(f"Missing {grid} Rust ratio")
        wins = sum(row["rattle"] < row["rust"] for row in values)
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
        if (build["kernel_sha256"] != data["source_sha256"]["events/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
