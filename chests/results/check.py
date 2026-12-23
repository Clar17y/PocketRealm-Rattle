"""Recompute the chests measurements, coverage and table entries without a compiler."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game calculators", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("1180345c12b13bfe874399633b6e48e739600d8cc77d03f3dd6d56f6599efd7b",
                "4d1400ac402c66c351fecb33f7b2f112db01d06c0af2e0118e698bafe7ff9388"),
    "shuffled": ("b133f32141c90103b795523904cc322fb0e48ff2c9ac3560b396dccdfeeeb61a",
                 "c53236426e3611112d6ae9c83bdf0d7d2728be17b930c88e926e42eb2bd66943"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("chests/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 120000, 675010736535138, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if (summary["lookups"], summary["rewards"], summary["controlled"], summary["directed"],
            summary["checksum"]) != (100000, 120000, 2970, 39966, data["checksum"]):
        raise ValueError("Incorrect sample")
    if model["coverage"] != dict(lookup=100000, rewards=120000) or model["mismatches"]:
        raise ValueError("Incomplete replay")
    if summary["tiers"] != [22141,10961,10989,55909,0]:
        raise ValueError("Unexpected reachable ranks")
    if (summary["above"], summary["legacyAbove"], model["above_range"]) != (180,180,180):
        raise ValueError("Incorrect injected callback outcomes")
    if (summary["reportedGap"], model["reported_gap"], summary["fallback"]) != (55007,55007,30015):
        raise ValueError("Unexpected call counts")
    if (summary["knownHit"], summary["knownGrant"], model["all_known_advanced"],
            model["passed_without_candidates"]) != (6119,1885,1885,2999):
        raise ValueError("Unexpected recipe or advanced outcomes")
    if summary["traces"] != model["traces"] or summary["traces"] != {"123":9544, "124":91949, "1245":18507}:
        raise ValueError("Trace mismatch")
    if [r[9:] for r in summary["chain"]] != [[1,1,1,1,123], [1,1,1,2,123], [1,0,2,1,1245]]:
        raise ValueError("Linked unlock sequence changed")
    if (model["exact_material_changes"] != 224 or model["examples"]["ceiling"] !=
            dict(row=40158, inputs=[3,1,0,2,1,1,15,6], rolls=6, reported=14, exact=13)):
        raise ValueError("Incorrect arithmetic comparison")
    if len(model["witnesses"]) != 11 or any(w["expected"] == w["changed"] for w in model["witnesses"].values()):
        raise ValueError("Missing challenge example")


def audit_text(data, repeat, text):
    verify_tables(data, LABELS, text)
    for key in ("source_sha256", "binary_sha256", "cpu", "compiler_sha256", "rustc", "rust_flags"):
        if data[key] != repeat[key]:
            raise ValueError(f"Unmatched repeat: {key}")
    for order in GRIDS:
        runs = repeat[order]["warm_ns"]
        cells = [f"{median(row[key] for row in runs) / 1e6:.3f}" for key in LABELS]
        wins = sum(row["rust"] < row["rattle"] for row in runs)
        if "| " + " | ".join([order, *cells, str(wins)]) + " |" not in text.splitlines():
            raise ValueError("Incorrect repeat table")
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
        if (build["kernel_sha256"] != data["source_sha256"]["chests/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        repeat = json.loads((HERE / "repeat.json").read_text())
        validate(repeat, summary, model, args.verify_sources)
        audit_text(data, repeat, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
