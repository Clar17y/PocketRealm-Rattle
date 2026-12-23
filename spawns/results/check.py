"""Recompute the spawns measurements, coverage and table entries without a compiler."""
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
    "ordered": ("103eff550e5eb79318b26a130e02aa1a87957901c316a475509bf2fd819f38f9",
                "592ed59d1ced6f1d4914e82cafe74c1ff6c6d354fce433922d018d02db29da5f"),
    "shuffled": ("4e4b12aee4bdefb7eb2f68353a518d944d4e4015984127fec67ed73912fad2ad",
                 "e42b919bc05fc4bf953c5e779f30399654fc75dfb5dc89d1ffe442064fc58462"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "spawns/proofs/Invariants.antt"}
SOURCES.update("spawns/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 100000, 540403, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    sizes = dict(shift=1176,pool=50000,pick=100000)
    if model["counts"] != sizes or model["mismatches"] or any(summary[k] != count for k,count in sizes.items()):
        raise ValueError("Unexpected grid totals")
    if summary["checksum"] != data["checksum"] or summary["noDraw"] != 7664:
        raise ValueError("Unexpected checksum or empty choices")
    if (summary["zeroWeight"],summary["zeroDraw"],summary["nonzeroDraw"],summary["changedByStrict"]) != (
            1207,1160,47,12549):
        raise ValueError("Wrong selection counts")
    if (model["nonpositive"],model["underflow"],model["fallthrough"],model["strict_changes"]) != (1207,6,41,12549):
        raise ValueError("Wrong model control counts")
    if (summary["different"],model["different"],summary["bothPicked"],summary["differentNonempty"],
            model["direct_without_unlock"],summary["missingTop"]) != (23868,23868,25504,7063,21444,8920):
        raise ValueError("Wrong policy counts")
    e = model["example"]
    if e != dict(id=49468,weights=[0.1,0.1,0.1,0.3,0.0],draw=1-2**-53,total=0.6000000000000001,
                 remaining=2**-54,index=5):
        raise ValueError("Wrong fallback witness")


def check_routes(routes):
    for key,expected in (("lockedHigherTier095",("m3","m1")), ("lockedHigherTier080",("m2","m1")),
                         ("configuredHoles",("m1","m2")),("zeroDraw",("z0","z0"))):
        pair = routes["cases"][key]
        for mode,mob in zip(("directCombat","ambush"),expected,strict=True):
            if pair[mode]["chosenMobId"] != mob or pair[mode]["drawCount"] != 2:
                raise ValueError(f"Unexpected choice in {key}/{mode}")
    if routes["cases"]["emptyEligibleAmbush"]["ambush"]["drawCount"] != 0:
        raise ValueError("Draw on an empty ambush")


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
    check_routes(json.loads((args.directory / "routes.json").read_text()))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text())
        if (build["kernel_sha256"] != data["source_sha256"]["spawns/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
