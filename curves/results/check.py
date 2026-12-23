"""Recompute the curves measurements, coverage and table entries without a compiler."""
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
    "ordered": ("6a3ab90d0a2e0caa860129ac2cd6669ab2a82290062764cf58efbf58db9698eb",
                "c9e87ec5e130168ff416a8a03bd9a9eb82a6f632d886eaaca1b2a33b9aad4ea2"),
    "shuffled": ("5231cfcd2afbf3c6fb302445535ea357ebaf7b3ab2aa4ae4adf95e254e063273",
                 "c9a50ed9c475f5dc8e275a102386a5d9199d9b7db626fd1dc37248eeb5aae301"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "accuracy/game.mjs","exploration/game.mjs","measure/combat.mjs","threat/game.mjs"}
for crate in ("accuracy","exploration","power"):
    SOURCES.update(crate+"/"+p for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
SOURCES.update("curves/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 100000, 1400401225443675, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    expected = dict(scores=50000,draws=22717,nonfinitePresent=1729,negativeAvoid=961,negativeDraw=1153,
                    combined=97,estimates=100000,original=40000,checksum=data["checksum"],numeric=30023,
                    missing=30187,uncapped=972)
    if any(summary[k]!=v for k,v in expected.items()):
        raise ValueError("Unexpected reference coverage")
    if (model["scores"],model["prior"],model["cumulative"],model["estimates"],model["mismatches"],
            model["swapped_cache"])!=(50000,800000,200098,100000,0,64480):
        raise ValueError("Model or caller comparison changed")
    v1 = json.loads((HERE/"v1.json").read_text(encoding="utf-8"))
    if (not v1["checked_verdict"] or v1["actual_sha256"]!=model["v1"]["sha256"]
            or v1["adapter_sha256"]!=data["source_sha256"]["curves/replay/src/main.rt"]
            or (v1["avoid_only"],v1["roll_only"],v1["both"],v1["mismatches"],v1["changed_decisions"])!=(
                864,1056,97,2017,0)):
        raise ValueError("Historical failure changed")
    if (model["v1"]["count"]!=v1["mismatches"] or model["v1"]["both"]!=summary["combined"]
            or model["v1"]["avoid"]!=summary["negativeAvoid"] or model["v1"]["roll"]!=summary["negativeDraw"]):
        raise ValueError("Historical model mismatch")
    ex = summary["examples"]
    if ex["bothZeros"]["output"][1::2]!=["0","0","0"] or ex["generatedTie"]["output"][-2:]!=["0","1"]:
        raise ValueError("Incorrect zero or generated tie")
    if ex["suppliedInfinity"]["output"][3:]!=["0","1","0"]:
        raise ValueError("Unexpected fallback or draw charge")
    numeric,options = ex["number"]["result"],ex["object"]["result"]
    if any(numeric[k]!=ex["omitted"]["result"][k] for k in numeric if k!="zoneExitChance"):
        raise ValueError("Legacy default behavior changed")
    if ((numeric["hiddenCacheChance"],options["hiddenCacheChance"])!=(0.9999999997962964,0)
            or (numeric["expectedEncounterSites"],options["expectedEncounterSites"])!=(0.15,14.85)
            or ex["maximum"]["result"]["expectedEncounterSites"]!=3750000):
        raise ValueError("Wrong projection of cache or uncapped expectations")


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
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["curves/src/lib.rt"]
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
