"""Recompute the escape measurements, coverage and table entries without a compiler."""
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
    "ordered": ("488f60219c12578563ae625a48514414949f50b650c35856eeefb6eeb8f2fddb",
                "b11917bdadade9f54a36542c160e745aeb775fbe4d0c98154c58069ed45da4bc"),
    "shuffled": ("230c4dbe8dfefbf9c9865169c58e10abecfc23a430885cba36a6a76d1016427c",
                 "c50c520a415d0376764c1dbf087527fd6a0aa52bfbf9ae86204f7ab2938382ac"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs"}
SOURCES.update("escape/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 200000, 455080741442134, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    expected = dict(defeat=200000, enemy=120000, score=100000, edge=2, healing=290271)
    if model["coverage"] != expected or model["mismatches"] or any(summary[k] != n for k, n in expected.items()):
        raise ValueError("Incomplete post-combat replay")
    if (summary["directed"], summary["checksum"], summary["chanceTies"], summary["zeroDebits"]) != (
            101307, data["checksum"], 12664, 49190):
        raise ValueError("Unexpected player input counts")
    if (summary["outcomes"] != [87218, 65020, 47762] or summary["states"] != [27841, 45782, 31399, 14978]
            or summary["traces"] != {"124": 36526, "1234": 76256, "12567": 12664, "123567": 74554}):
        raise ValueError("Incorrect states or call traces")
    if (summary["thresholdChanges"], model["product"], model["mixed_product"], model["score_once"]) != (
            252, 252, 0, 287):
        raise ValueError("Incorrect arithmetic contrasts")
    if (summary["equalReturn"], summary["subminute"], model["whole_minutes"], model["rational_hp"]) != (
            697, 911, 44359, 0):
        raise ValueError("Unexpected persisted enemy observations")
    exact = dict(targets=96757, missed=2087, before=0, after=0)
    if summary["exact"] != exact or model["exact"] != exact:
        raise ValueError("Unexpected full-heal boundaries")
    if summary["examples"]["healing"] != dict(id=3038, row=[1, 28, 105, 0, 4400000, 0.3],
                                             result=[104, 3, 0, 1, 104]):
        raise ValueError("Expected the 105-HP boundary")
    if [x["result"] for x in summary["examples"]["adjacent"]] != [
            [0.35, 1, 1, 0, 15, 85, 1234], [0.35, 2, 30, 0, 5, 95, 1234]]:
        raise ValueError("Wrong adjacent draw outcomes")
    if len(model["witnesses"]) != 12 or any(w["expected"] == w["changed"] for w in model["witnesses"].values()):
        raise ValueError("Missing negative control example")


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
        if (build["kernel_sha256"] != data["source_sha256"]["escape/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS timing tables and selected summary counts")
