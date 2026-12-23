"""Recompute the raw wheel validation measurements, coverage and table entries without a compiler."""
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
    "ordered": ("2a5b1b9219a85e4286145bace575e50fdcf9982b5f75a08c0006f86bd8882c83",
                "7102f6d504b174e93ec8d3a1b0e5b03492518bc304029b1a95067757347e0dde"),
    "shuffled": ("2a4133fbb04bf37eec422e2559745e0963e6cf65455da781de5ab144d67a38f8",
                 "06613bf1cfd85f4441179c2b19960aedb29df4d0d2fdbe0c657e9e3476a784d5"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "roulette/game.mjs", "bets/proofs/Invariants.antt", "numerals/proofs/Invariants.antt"}
for crate in ("roulette", "numerals"):
    SOURCES.update(crate + "/" + path for path in ("BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt"))
SOURCES.update("bets/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 120000, 342999, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if (summary["tokens"], summary["rows"], summary["maxLength"], summary["edges"],
            summary["underflow"], model["mismatches"]) != (200000,120000,2197,2217,163,0):
        raise ValueError("Incorrect bounded input counts")
    if (model["units"],model["split_orders"],model["corner_orders"]) != (65536,120,528):
        raise ValueError("Missing code unit or ordered layout")
    if (int(model["tiny_floor"]) != 10**355 // 2**1075 or model["classes"] != summary["classes"]
            or len(model["classes"]) != 39 or min(model["classes"]) <= 0
            or sum(model["classes"]) != summary["tokens"] or model["classes"][37:] != [4532,190627]):
        raise ValueError("Different numerical decisions")
    if model["reasons"] != [49703,8917,2713,1863,28534,6936,4727,4549,1992,2550,7516]:
        raise ValueError("Different validation outcomes")
    if (summary["checksum"] != data["checksum"] or sum(summary["kinds"]) != summary["rows"]
            or summary["reasons"] != model["reasons"]
            or sum(i*v for i,v in enumerate(summary["reasons"])) != data["checksum"]):
        raise ValueError("Wrong counts or checksum")
    examples = summary["examples"]
    if [r["reason"] for r in examples] != [0,5,0,0,0,0,5,0,5,5,4,0,7,1,2,1,1]:
        raise ValueError("Changed examples")
    if [r["text"] for r in examples[5:9]] != [
            "1.0000000000000001,2","1.0000000000000002,2","1e-324,1","3e-324,1"]:
        raise ValueError("Changed rounding examples")


def audit_text(data, text):
    verify_tables(data, LABELS, text)
    def ratios(engine):
        result = []
        for grid in GRIDS:
            values = data[grid]["warm_ns"]
            ratio = median(row[engine] for row in values) / median(row["rattle"] for row in values)
            result.append(f"**{ratio:.2f}×**")
        return " and ".join(result)

    sentence = (f"The original game validation and error projection took {ratios('game')} "
                f"the Rattle time for ordered and shuffled inputs. Direct numeric Node took {ratios('numeric')}.")
    if text.count(sentence) != 1:
        raise ValueError("Wrong engine or grid in the reported timing ratios")
    for grid in GRIDS:
        values = data[grid]["warm_ns"]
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
        if (build["token_sha256"] != data["source_sha256"]["numerals/src/lib.rt"]
                or build["replay_sha256"] != data["source_sha256"]["bets/replay/src/main.rt"]
                or build["kernel_sha256"] != data["source_sha256"]["bets/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        audit_text(data, text)
        labels = ("Accepted","Minimum","Maximum","Straight","Split syntax","Split adjacency",
                  "Dozen","Column","Corner syntax","Corner layout","Unknown type")
        for i,(label, count) in enumerate(zip(labels, model["reasons"], strict=True)):
            if text.splitlines().count(f"| {i} | {label} | {count:,} |") != 1:
                raise ValueError(f"Expected one report row for {label}")
        print("PASS timing tables and selected summary counts")
