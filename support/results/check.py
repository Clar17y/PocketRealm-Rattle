"""Recompute the support measurements, coverage and table entries without a compiler."""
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
    "ordered": ("db2a7e66d6d09594e370cceca20c66dda6f6dee38cc6d6fe26479a625e39ca52",
                "225e714d6f5bc22c494fe4e6991dd910ed14afa5650b419ad09e9b96b2b1a43e"),
    "shuffled": ("b20a39bfebcfcc350a556077bd1deb83dabdd9e53fa71dc4e94e74631e34ba83",
                 "f860bca704fab53a5b07aa12c60e6277230a640ddd238a951d71986a70fa9fcb"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "measure/combat.mjs", "threat/game.mjs", "support/proofs/Invariants.antt"}
SOURCES.update("support/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 30000, 975498089, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if (summary["groups"],summary["participants"],summary["linked"],summary["checksum"]) != (
            30000,147096,8828,data["checksum"]):
        raise ValueError("Incorrect sample size or checksum")
    if (model["rows"],model["participants"],model["mismatches"],model["heals_with_change"]) != (
            30000,147096,0,52338):
        raise ValueError("Model comparison counts")
    if model["different_groups"] != dict(snapshot=1210,relative=5848,target=12758):
        raise ValueError("Incorrect rule sensitivity")
    if (summary["negative"],summary["negativeThreat"],summary["missing"],summary["unchangedAlly"]) != (
            316,316,9996,10102):
        raise ValueError("Unexpected signed or missing outcomes")
    expected = {"ordinary":[60,40],"isolated":[90],"fullManual":[60,100,1],"overCap":[15,100],
                "retarget":[60,70,40,41],"newTie":[60,70,70,40],"absolute":[60,11,11]}
    for name,values in expected.items():
        if summary["examples"][name]["out"][1::6] != values:
            raise ValueError(f"Unexpected final HP in {name}")


def check_raid(results):
    probes = {(r["mode"],r["mana"]):r for r in results}
    if len(probes) != 16 or len(results) != 16:
        raise ValueError("Missing or duplicate raid probe")
    expected = {"ordinary":([60,40],50,70,"B",15,0), "available":([80,10],45,100,"A",0,1),
                "empty":([90,10],60,40,"A",15,0), "sick":([90,10],60,40,"A",15,0)}
    for mode,fields in expected.items():
        r = probes[mode,100]
        if (r["after"],r["staminaAfter"],r["manaAfter"],r["target"],r["threat"],r["potions"]) != fields:
            raise ValueError(f"Unexpected raid result in {mode}")
    for mode in ("empty","sick"):
        if [probes[mode,m]["manaAfter"] for m in (34,35,50,100)] != [39,0,0,40]:
            raise ValueError("Unexpected fallback gating or debit")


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
    check_raid(json.loads((args.directory / "raid.json").read_text(encoding="utf-8")))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["support/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        audit_text(data,text)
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
