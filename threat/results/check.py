"""Recompute the threat measurements, coverage and table entries without a compiler."""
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
    "ordered": ("1ca3777e9a4cd2c92f6fbad0a9d9996d8c84598bc89bba2005c7cca4b56f374c",
                "fe042493b1b70a2470c46b80c2afc8cdf9ffd3b6eb77de141848129322ab2146"),
    "shuffled": ("61a0bbf8204f5b38a12bbd55acca225c5d9dc1ce117f7e2a355dc6a05a4432a2",
                 "d43165293dff7ae46aea01739aeefd6e5246a4f4b8dbe772345572161fd55ff6"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "threat/proofs/Invariants.antt"}
SOURCES.update("threat/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 100000, 305691475425967, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if summary["checksum"] != data["checksum"] or model["mismatches"]:
        raise ValueError("Incorrect checksum or model mismatch")
    if model["coverage"] != dict(party=100000,table=8209) or (summary["party"], summary["table"]) != (100000,8209):
        raise ValueError("Incorrect replay sizes")
    if [summary[k] for k in ("directed", "duplicates", "missing", "nullTargets", "refreshing",
                              "oddHeals", "expired", "aboveU32", "nonIntegral")] != [
            43010,21505,24518,9895,13058,8293,119565,2561,163765]:
        raise ValueError("Unexpected threat cases")
    if model["single_changes"] != dict(last_tie=14215, no_action=3998, no_tick=14206, drop_timer=11281):
        raise ValueError("Incorrect single-change comparison")
    expected = {
        "retained": ("AABB", [500,0,0,0], [1,0,0,0]),
        "rebuilt": ("ABBB", [500,500,500,500], [1,0,0,0]),
        "refreshed": ("AAAB", [500,1000,500,500], [1,1,0,0]),
        "refreshedRebuilt": ("AAAA", [500,1000,1000,1000], [1,1,0,0]),
    }
    for key, (targets, scores, timers) in expected.items():
        rows = summary["replay"][key]
        if ("".join(r["target"] for r in rows) != targets or [r["score"] for r in rows] != scores
                or [r["timer"] for r in rows] != timers):
            raise ValueError(f"Incorrect linked result for {key}")
    if summary["replay"]["oddHeal"] != dict(target="A",score=0.5,timer=0,healed=1):
        raise ValueError("Missing fractional healing evidence")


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
        if (build["kernel_sha256"] != data["source_sha256"]["threat/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
