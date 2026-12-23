"""Recompute the prefixes measurements, coverage and table entries without a compiler."""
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
    "ordered": ("a4d1a15a00cb36ce6b24297864628d7799d74a8dfc6daedb6a0da2e3f8f8a5cf",
                "f196840f579fcd85e78aec68968ebb29be68fb4f6282378f1bcee4df31965594"),
    "shuffled": ("0af4c25fa6b6f3d3db721f3e0bf765038b76132935c4331157ef1e9383e0e8cd",
                 "164827a218f077949a194c48d99860ac02a5443747ce947a85da01bf95efd2f5"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "prefixes/proofs/Invariants.antt"}
SOURCES.update("prefixes/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 100000, 128144294197866, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    sizes = dict(stats=100000,edge=50,spell=50000,query=1031,raid=50000)
    if summary["early"] != [135,149,154]:
        raise ValueError("Changed prefix boundaries")
    if model["counts"] != sizes or model["mismatches"] or any(summary[k] != v for k,v in sizes.items()):
        raise ValueError("Unexpected grid counts")
    if (sum(summary["frequencies"]),summary["frequencies"][0],summary["checksum"]) != (100000,63925,data["checksum"]):
        raise ValueError("Unexpected key or checksum totals")
    if (summary["statsDiffer"],summary["ratiosDiffer"],model["changed_rows"],model["changed_fields"]) != (
            1046,1254,1046,1254):
        raise ValueError("Unexpected multiplier sensitivity")
    if (summary["hpOrder"],summary["damageOrder"],summary["spellOrder"]) != (2259,3400,1800):
        raise ValueError("Unexpected event order differences")
    examples = summary["examples"]
    if (examples["weak"]["direct"][0],examples["weak"]["room"][0]) != (76,77):
        raise ValueError("HP example mismatch")
    if (examples["shaman"]["direct"],examples["shaman"]["room"]) != ([128,6,16,13],[128,6,15,8]):
        raise ValueError("Spell example mismatch")
    if examples["floor"] != dict(id=69,key="weak",field="defence",raw=90,rate=0.7,actual=62,exact=63):
        raise ValueError("Floor example mismatch")
    if (summary["generatedWins"],summary["firstBaseWins"]) != (7,9):
        raise ValueError("Priority counts mismatch")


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
        if (build["kernel_sha256"] != data["source_sha256"]["prefixes/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
