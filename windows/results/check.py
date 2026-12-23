"""Recompute the windows measurements, coverage and table entries without a compiler."""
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
    "ordered": ("aeea282400663f79a5521a2aa2b9cb7c54fe06415a888879b898c524703d717d",
                "a62ba156e9b68bb374ce66aeedb09d993072eb82fe22d1953e38ebe8b960ea6f"),
    "shuffled": ("3dcbc8d177e013e4ba8354585dd0ea233c4d15f3e2982c5806c1bea50b1d8712",
                 "ddff14683c41dbda132a22108f8f45671a0345ec671954795705358453ebe9c1"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "progression/BUILD.bazel", "progression/src/lib.rt", "progression/specs/Lib.antt", "progression/proofs/Lib.antt", "progression/proofs/Invariants.antt", "windows/proofs/Invariants.antt"}
SOURCES.update("windows/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 12000, 119155793992502, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(rows=12000,events=74687,reset=39204,late=34320,uses=33621,noBase=9526,
                  zeroRaw=3931,zeroEfficiency=5374,noExtra=14251,overshoot=10174)
    if summary["windows"] != 2 or summary["checksum"] != data["checksum"] or model["mismatches"]:
        raise ValueError("Different day, checksum or model comparison")
    if any(summary[k] != v or model[k] != v for k,v in counts.items()):
        raise ValueError("Changed coverage counts")
    reasons = model["no_base_reasons"]
    if (reasons != dict(zero_raw=3931,capped_nonzero=4799,rounded_nonzero=796)
            or sum(reasons.values()) != summary["noBase"]):
        raise ValueError("Inconsistent zero-credit breakdown")
    if (model["different"] != dict(calendar=4619,aligned=9850,keep=5819)
            or model["credited_totals"] != dict(calendar=2865,aligned=1216,keep=2281)):
        raise ValueError("Different alternative outcomes")
    traces,split = summary["examples"],summary["split"]
    if split["cappedSplit"] != traces["cappedFirst"]["log"]:
        raise ValueError("Capped split and ordered calls disagree")
    for label,expected in (("cappedFirst",[("melee",0,1),("ranged",100,0)]),
                          ("freshFirst",[("ranged",110,1),("melee",0,0)])):
        if [(x["skill"],x["credited"],x["spent"]) for x in traces[label]["log"]] != expected:
            raise ValueError(f"Unexpected boost order {label}")
    if [(x["skill"],x["credited"],x["remaining"]) for x in split["three"]] != [
            ("melee",110,99),("ranged",110,98),("magic",110,97)]:
        raise ValueError("Different three-skill allocation")
    if (split["zeroTwo"] or split["zeroFallback"] != split["zeroOne"]
            or [(x["raw"],x["remaining"]) for x in split["zeroOne"]] != [(0,99)]):
        raise ValueError("Different zero-amount split")
    if [(x["anchor"],x["base"]) for x in traces["late"]["log"]] != [
            (129605000,7000),(129605000,0),(172805000,500)]:
        raise ValueError("Delayed renewal no longer matches")
    if [(x["balance"],x["base"],x["credited"]) for x in traces["rounded"]["log"]] != [
            (6999,0,0),(0,0,0),(8000,8000,8800)]:
        raise ValueError("Rounding or overshoot changed")


def observations(summary, model):
    first = summary["split"]["cappedSplit"]
    other = summary["examples"]["freshFirst"]["log"]
    for label, events in (("Game split, melee first",first), ("Same two grants in reverse order",other)):
        amounts = {x["skill"]:x["credited"] for x in events}
        xp = sum(x["character"] for x in events)
        yield f"| {label} | {amounts['melee']} | {amounts['ranged']} | {xp} | {events[-1]['remaining']} |"
    for key,label in (("zero_raw","Zero raw request, including capped cases"),
                      ("capped_nonzero","Positive raw request at zero efficiency"),
                      ("rounded_nonzero","Positive raw request and efficiency, rounded to zero")):
        yield f"| {label} | {model['no_base_reasons'][key]:,} |"
    yield f"| Total | {model['noBase']:,} |"
    for key,label in (("calendar","Reset on a change of epoch-aligned 12-hour bucket"),
                      ("aligned","Advance by whole elapsed windows on reset"),
                      ("keep","Preserve a use when base XP is zero")):
        yield f"| {label} | {model['different'][key]:,} | {model['credited_totals'][key]:,} |"


def audit_text(data, text, summary, model):
    for row in observations(summary, model):
        if text.splitlines().count(row) != 1:
            raise ValueError(f"Wrong service or model row {row}")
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
        if (build["kernel_sha256"] != data["source_sha256"]["windows/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]
                or build["replay_sha256"] != data["source_sha256"]["windows/replay/src/main.rt"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, (HERE / "REPORT.md").read_text(encoding="utf-8"), summary, model)
        print("PASS timing tables and selected summary counts")
