"""Recompute the expedition measurements, coverage and table entries without a compiler."""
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
    "ordered": ("6c294739565d197727b20b723c9c97ee6c7fcde20c758343a03d333c25fa9def",
                "aece6a7e9e730c281b1ee2016af68d629fbb7ad990abf5e00b270497fc259f18"),
    "shuffled": ("4fecb176508ce802e9315a354e5cc505e6f82d4cdca38150217df04298628a44",
                 "60bfb32733b470f114011aaecec43bf9cb8fa9720b51cd13fdb4f294abbca836"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("expedition/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 24000, 3328573, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    if model["counts"] != dict(layout=24000,phase=100000) or model["mismatches"] or model["phase_identity_changes"]!=2616:
        raise ValueError("Wrong comparison counts")
    if (summary["layout"],summary["phase"],summary["exhaustive"],summary["checksum"])!=(24000,100000,20736,data["checksum"]):
        raise ValueError("Unexpected grid or checksum")
    if summary["distinctOrders"] != [4,20,420] or model["order_counts"]!=summary["distinctOrders"]:
        raise ValueError("Distinct room orders")
    sizes = summary["compositions"]
    if sizes != [1168,1588,21244] or sum(sizes)!=24000:
        raise ValueError("Wrong sample mix")
    for key,per in {"draws":[18,26,36],"rooms":[5,6,8],"mobs":[16,24,32]}.items():
        if summary[key] != sum(x*y for x,y in zip(sizes,per,strict=True)):
            raise ValueError(f"Unexpected {key}")
    if summary["mapped"] + summary["unmapped"] != summary["mobs"] or model["draws"]!=summary["draws"]:
        raise ValueError("Mismatched instance coverage")
    if len(summary["handoffs"])!=4 or len({r["theme"] for r in summary["handoffs"]})!=4:
        raise ValueError("Incomplete themes")
    for row in summary["handoffs"]:
        for mode,want in (("retained",[3,2,3,2]),("copied",[3,3,3,3])):
            if [step["phase"] for step in row[mode]]!=want or len({s["hp"] for s in row[mode]})!=1:
                raise ValueError("Phase identity result")
        if row["retained"][1]["action"] == row["copied"][1]["action"]:
            raise ValueError("Expected a distinct second action")


def check_routes(data):
    cases = data["cases"]
    for i in (0,2,3,4):
        c = cases[f"tier{i}"]
        expected = "NO_THEMES" if i in (2,3) else "INVALID_TIER"
        if c["drawsConsumed"] or c["error"]["code"]!=expected or c["transactionReached"]:
            raise ValueError("Wrong service rejection")
    for key,draws in (("tier1",19),("wipeRetry",18)):
        r = cases[key]
        if not r["transactionReached"] or r["drawsConsumed"]!=draws or r["generatorCall"]["themeId"]!="wolf_pack":
            raise ValueError("Unexpected launch or retry")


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
    check_routes(json.loads((args.directory / "routes.json").read_text(encoding="utf-8")))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["expedition/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
