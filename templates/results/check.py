"""Recompute the templates measurements, coverage and table entries without a compiler."""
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
    "ordered": ("f9b920ce868d98a98718d39642b246fc9410793835c2d45e856b34e46b1ce971",
                "5a599466729bb4c68318383c945239338590c9a935936eb5a73cf8081a7de655"),
    "shuffled": ("523699cb5b40fb50bade9e20902f2a8815c9c3531237476b4aa3c36783d1528d",
                 "7d69b63b07cf42cb63f07fa9cf3ba99e9cf420651f1b562c5c85353e3bd8a94d"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "threat/game.mjs", "measure/combat.mjs", "templates/proofs/Invariants.antt", "damage/BUILD.bazel", "damage/specs/Lib.antt", "damage/src/lib.rt", "damage/proofs/Lib.antt"}
SOURCES.update("templates/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 60000, 38813637453162, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    sizes = dict(definition=60000,rotation=30001,name=4230,mob=20000)
    if model["counts"] != sizes or model["mismatches"] or any(summary[k]!=v for k,v in sizes.items()):
        raise ValueError("Unexpected grids")
    if (summary["checksum"],summary["unbounded"]) != (data["checksum"],20000):
        raise ValueError("Unexpected checksum or combatant count")
    if (summary["channelEmpty"],model["empty_channel"],summary["damageAndHeal"]) != (6056,6056,10416):
        raise ValueError("Wrong channeling count")
    if (summary["replaced"],model["replaced"],summary["overwrittenUnused"]) != (5755,5755,3416):
        raise ValueError("Wrong replacement count")
    if (summary["noSlots"],summary["normal"],summary["selected"],summary["repeat"],summary["maxSlots"]) != (
            606,14259,15136,27617,1000000):
        raise ValueError("Wrong slot counts")


def battles(probe):
    for name,outcome,hp,draws in (("distinct","victory",[5,0],18),("collision","defeat",[0,14],14)):
        row = probe[name]
        if (row["outcome"],row["hp"],row["draws"],row["rounds"]) != (outcome,hp,draws,3):
            raise ValueError(f"Unexpected combat result for {name}")
    if probe["roll"] != 0.25 or not probe["flare"]["identicalResults"] or probe["flare"]["damageInputs"] != [1,1000]:
        raise ValueError("Unexpected fixed damage control")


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
    battles(json.loads((args.directory / "battles.json").read_text(encoding="utf-8")))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["templates/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        audit_text(data, text)
        repeat = json.loads((HERE / "repeat.json").read_text(encoding="utf-8"))
        validate(repeat, summary, model, args.verify_sources)
        for field in ("cpu","node","rustc","rust_flags","compiler_sha256","binary_sha256","source_sha256"):
            if repeat[field] != data[field]:
                raise ValueError(f"Repeat changed {field}")
        for order in GRIDS:
            rows = repeat[order]["warm_ns"]
            for label in ("rust","rattle"):
                mid = median(group[label] for group in rows)/1e6
                if f"{LABELS[label]} {order} {mid:.3f} ms" not in text:
                    raise ValueError(f"Repeat median mismatch for {label} {order}")
        print("PASS timing tables and selected summary counts")
