"""Recompute the roulette measurements, coverage and table entries without a compiler."""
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
    "ordered": ("bd47d3b3e7a319ef9497b6ce593dc04c2312ec1915317aa15ef8ff4757092577",
                "5ad659e13355698b7b461f0c9c895f8f31094a7c73aef3326a28cc9af7ad2045"),
    "shuffled": ("606ad2673e267c6ef27d2a0f977267127662a68e35514e0008d25bba44568080",
                 "bbbba71c21b241d053ce9ab5c18b0859bea2ad68f6178d8180092197bbc4e891"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("roulette/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 120000, 50122215, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    sizes = dict(bet=120000,spin=100000,ledger=19200)
    if model["counts"] != sizes or model["mismatches"] or any(summary[k] != n for k,n in sizes.items()):
        raise ValueError("Grid size mismatch")
    if (summary["canonical"],summary["splits"],summary["corners"],summary["permutationRows"]) != (129,60,22,25715):
        raise ValueError("Position totals")
    if (summary["admitted"],summary["won"],model["wins"],summary["checksum"]) != (76673,21941,21941,data["checksum"]):
        raise ValueError("Incorrect validation totals or checksum")
    if sum(summary["slots"]) != 100000 or model["exact_changes"] != 14 or model["example"]["binary64"] != 9:
        raise ValueError("Incorrect spin totals")
    if sum(summary["limits"]) != 19200 or summary["limits"][0] != 768:
        raise ValueError("Admission totals")


def service(d):
    s = d["settlement"]
    if d["sweep"] != dict(calls=14400,accepted=768) or [r["accepted"] for r in d["boundaryChecks"]] != [True,False]:
        raise ValueError("Wrong service admission counts")
    if (s["result"],s["drawCount"],s["totalSpinCalls"],len(s["storedBets"])) != (12,1,1,19):
        raise ValueError("Incorrect settlement observations")
    winners = {}
    for bet in s["storedBets"]:
        if bet["payout"] > 0:
            k = bet["playerId"]
            winners[k] = winners.get(k,0)+bet["payout"]
    if winners != {"p1":430,"p2":90} or s["creditCalls"] != [dict(playerId=k,amount=v) for k,v in winners.items()]:
        raise ValueError("Aggregates do not match individual payouts")
    for k,gold in s["preSettlementBalances"].items():
        if s["postSettlementBalances"][k] != gold+winners.get(k,0):
            raise ValueError("Balance mismatch")
    if not s["repeatedDisplay"]["balancesUnchanged"] or s["repeatedDisplay"]["totalSpinCallsAfterRepeat"] != 1:
        raise ValueError("Unexpected repeat")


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
    service(json.loads((args.directory / "routes.json").read_text(encoding="utf-8")))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["roulette/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
