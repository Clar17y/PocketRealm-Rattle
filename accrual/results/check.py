"""Recompute the accrual measurements, coverage and table entries without a compiler."""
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
    "ordered": ("04d670c67e2752a99e00c132d9cc3518f35e968e351f355f829c5c6d1956358b",
                "eda9f34156162138c9d57468be1b207037d5fec92eaf64676370617313b36499"),
    "shuffled": ("b13a4a683bd2c08abc5b26664ea6daf737aab5e3f953a21fbbdd12962e8bbd1c",
                 "fe72f2bc8ee6b4b9bf77f2d69eae5f6ffe8abb6a9581763dc696a094e6775499"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "bank/game.mjs"}
SOURCES.update("accrual/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 200000, 316772886148198, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if model["counts"] != dict(time=200000,rate=300000,valid=100000) or model["mismatches"]:
        raise ValueError("Model coverage")
    if (summary["time"],summary["rates"],summary["validations"],summary["valid"],summary["checksum"]) != (
            200000,300000,100000,46970,data["checksum"]):
        raise ValueError("Grid counts")
    if (summary["negative"],summary["positive"],summary["zero"],summary["backward"]) != (87632,83101,29267,100303):
        raise ValueError("Unexpected direction or signed counts")
    if (model["truncating_elapsed"],model["adding_half"],model["exact_product"]) != (89966,1,54824):
        raise ValueError("Unexpected control counts")
    if (summary["attempts"],summary["written"],summary["negativeWrites"]) != (192,161,7):
        raise ValueError("Unexpected number of synthetic proposals")
    if summary["boundary"][-1] != ["-0","0","0",True]:
        raise ValueError("Missing negative-zero boundary")
    cases = {(x["tier"],x["stored"],x["elapsed"],x["refund"]):x["receipt"] for x in summary["service"]}
    if len(cases)!=16 or cases[1,0,-1,1]!=dict(before=-2,after=-1,progress=90,wait=86401000):
        raise ValueError("Missing signed refund")
    if cases[1,100,-1,0]["after"]!=97 or cases[1,100,0,0]["after"]!=99:
        raise ValueError("Unexpected spending controls")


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
    data, summary, model = [json.loads((args.directory / f"{name}.json").read_text(encoding="utf-8"))
                            for name in ("timing", "reference", "model")]
    validate(data, summary, model, args.verify_sources)
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["accrual/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
