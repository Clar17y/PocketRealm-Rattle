"""Recompute the actions measurements, coverage and table entries without a compiler."""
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
    "ordered": ("55ea8b9ce2b97e60502c27bddca89507981bf1a93af8e71c26b6dfccceb333b1",
                "73d35cb41feea958fbf7b8023e5e3e2eab16765ee45bb11ec6d43c068de5d38a"),
    "shuffled": ("f244a737ccc03c3800aeaf44c68f91f8a5de0b8b95ecd94fbe51d0a517022036",
                 "b8f6adfff22e772e5485786427057dc27e5bf849dcf2a091989301249b048a83"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "threat/game.mjs", "measure/combat.mjs", "actions/proofs/Invariants.antt"}
SOURCES.update("actions/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 160000, 3056695, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(condition=36784, choose=160000, pair=12288, cost=21600)
    if model["coverage"] != counts or model["mismatches"] or any(summary[k] != n for k,n in counts.items()):
        raise ValueError("Unexpected sample counts")
    if (summary["participantRows"],summary["forced"],summary["pinnedInvalid"],
            summary["alternate"],summary["checksum"]) != (8640,23176,7657,4828,data["checksum"]):
        raise ValueError("Incorrect pinned or branch conditions")
    if summary["reasons"] != [67155,10905,21861,14353,45726]:
        raise ValueError("Incorrect reasons")
    for key, name, value in (("positiveNamed","positive_named",267), ("percentageDifferences","crossed",64),
                             ("suppressed","suppressed",6272), ("negative","negative",790)):
        if summary[key] != value or model[name] != value:
            raise ValueError(f"Unexpected {key}")
    if (summary["bothMiss"], summary["bonusMiss"]) != (1728,2880):
        raise ValueError("Wrong interaction counts")
    if summary["examples"]["potion"] != dict(id="use_stamina_potion",exhausted=False,cost=5,
                                               starting=0,regen=10,after=5):
        raise ValueError("Wrong potion behavior")
    ex = summary["examples"]["percentage"]
    if ex != dict(row=2643,kind=1,current=29,cap=100,threshold=29,met=True,exact=False):
        raise ValueError("Missing threshold observation")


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
        if (build["kernel_sha256"] != data["source_sha256"]["actions/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
