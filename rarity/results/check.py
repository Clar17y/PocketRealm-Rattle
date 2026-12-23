"""Recompute the forge measurements, coverage and table entries without a compiler."""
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
    "ordered": ("e0834f3fb64daf0233004bb3d3bb360602d550cd38a125162032a670c893aad9",
                "5e2a4d25846728701e59284e89d6f768a2c827450a5b132fbf3be758ada08c4c"),
    "shuffled": ("d3e4e32be7ed4609f994dbb6615df192eccf541de5cc803d319540ab0777f621",
                 "d4bbf3ca2194530b4d0bb1f474997cf78d672db1e3f32c70de0c980d0060351b"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "rolls/game.mjs"}
SOURCES.update("rarity/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 200000, 617795313332871, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(drop=112884, select=55372, price=160056, forge=200000)
    if model["coverage"] != counts or model["mismatches"] or any(summary[k] != v for k, v in counts.items()):
        raise ValueError("Incorrect grid coverage")
    if model["distinct"] != {**counts, "select": 55344}:
        raise ValueError("Unexpected distinct input counts")
    if (summary["directed"], summary["checksum"], summary["codes"]) != (
            27840, data["checksum"], [38368, 71655, 44979, 44998]):
        raise ValueError("Unexpected forge outcomes")
    if summary["counters"] != dict(freeAttempt=34168, namedUnspent=13257, bothConsumed=21378,
                                   ties=4352, zeroCommon=168, empty=28):
        raise ValueError("Unexpected conditions")
    for name, tier, used in (("supplied", 0, 0), ("generated", 4, 1)):
        ex = summary["examples"][name]
        if (ex["tier"], ex["used"]) != (tier, used):
            raise ValueError("Wrong near-one boundary outcome")
    if (summary["discountChanges"], model["discount_changes"], model["removing_epsilon_changes"]) != (6, 6, 8006):
        raise ValueError("Discount differences changed")
    if summary["examples"]["discount"] != dict(id=160037, base=100000000, skill=13,
                                               need=10, cost=39999999, ideal=40000000):
        raise ValueError("Wrong first price change")
    if len(model["witnesses"]) != 10 or any(w["expected"] == w["changed"] for w in model["witnesses"].values()):
        raise ValueError("Missing mutation example")
    probes = summary["probes"]
    if probes["lateFailureWithBuffs"] != dict(quote=500, consumed=[], transactionReturned=True,
                                              draws=3, error="fixture write failed"):
        raise ValueError("Unexpected buff handling before a failed target update")
    for name, quoted, paid, draws, write, error in (
        ("lost", 500, False, 0, False, "FORGE_SACRIFICE_UNAVAILABLE"),
        ("lateFailure", 500, True, 3, False, "fixture write failed"),
        ("reroll", 150, True, 4, True, None),
        ("advanced", 0, True, 3, True, None),
        ("standard", 0, True, 3, True, None),
        ("missing", 500, True, 3, True, None),
    ):
        if probes[name] != dict(quoted=quoted, transactionReturned=paid, draws=draws, targetWrite=write, error=error):
            raise ValueError(f"Inconsistent probe: {name}")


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
        if (build["kernel_sha256"] != data["source_sha256"]["rarity/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
