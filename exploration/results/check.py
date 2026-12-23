"""Recompute the exploration measurements, coverage and table entries without a compiler."""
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
    "ordered": ("cc9cd12a160ac7f6ab89f51d0dc2ffe712c0826926b2c59a81d13121a1989ece",
                "5e6f76581a5d68b7467847bf7525ff5b32337e57f67a4e72eec7a047ea8da1b3"),
    "shuffled": ("462fe315c6269c68c62dc1f811fe8f3616a75866284e3c05b5d050c297b6f568",
                 "c308e6a56f23150a3411e4806ae4d4e71683014b5269e6b31624282a5fd0ace7"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("exploration/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 4096, 1307279, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    sizes = dict(tours=4096,travel=1024,rates=40000,curve=200098,validate=2512)
    if model["counts"] != sizes or model["mismatches"] or any(summary[k] != v for k,v in sizes.items()):
        raise ValueError("Incorrect grid counts")
    if (model["turns"],model["used"],model["fixed_changed_sessions"],model["fixed_changed_turns"],
            model["first_fixed_difference"],model["rounded_to_zero"]) != (213480,1087043,1692,25396,4,572):
        raise ValueError("Incorrect model coverage")
    if (summary["turns"],summary["draws"],summary["checksum"]) != (model["turns"],model["used"],data["checksum"]):
        raise ValueError("Simulation projection or checksum")
    if (summary["sameTurn"],summary["exitFirst"],summary["eventFirst"],summary["overOne"],
            summary["travelTurns"],summary["travelAmbushes"]) != (183,15,163,867,104625,4224):
        raise ValueError("Incorrect linked coverage")


def extra_checks(routes, native):
    if native["counts"] != dict(rows=200098,powered=190068,powers_differ=72,probabilities_differ=17):
        raise ValueError("Incorrect native power comparison")
    if native["nearest"] != dict(v8=35,rattle=37,neither=0) or native["changed_channels"] != dict(
            ambush=5,site=7,cache=1,resource=3,exit=1):
        raise ValueError("Incorrect rounding or channel counts")
    cases = routes["cases"]
    if [c["start"]["drawsConsumed"] for c in cases] != [501,402,402,500,501,501]:
        raise ValueError("Unexpected route draw counts")
    if any(c["estimate"]["zoneExitChance"] != 0.09520785288629108 for c in cases):
        raise ValueError("Incorrect exit preview")
    if [round(100*c["start"]["actualZoneExitChance"],2) for c in cases[:4]] != [9.52,43.82,86.74,0]:
        raise ValueError("Unexpected probabilities for start arguments")
    if cases[3]["start"]["outcomes"][-1] != dict(type="ambush",turnOccurred=2):
        raise ValueError("Unexpected draw following the skipped exit")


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
    extra_checks(*(json.loads((args.directory / f"{name}.json").read_text()) for name in ("routes","native")))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text())
        if (build["kernel_sha256"] != data["source_sha256"]["exploration/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
