"""Recompute the duel measurements, coverage and table entries without a compiler."""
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
    "ordered": ("c6f1c1102c583997a70aae39909e5f0175fdf2cec326aca5ebd47b2041b937fc",
                "cdeaaf570ba4a3fc040e844659b34753a2dfa634d277e6c67e57ac5bdaf6de45"),
    "shuffled": ("76572cd3550075198b309df98ee610615b63f0c2dff1922350004677dd17c6fb",
                 "3f155ffbb745264b0f361d165693a6bd4748b9745b1bda3bd51122979f068184"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "measure/combat.mjs", "threat/game.mjs", "actions/proofs/Invariants.antt"}
for crate in ("actions","damage"):
    SOURCES.update(crate + "/" + path for path in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
SOURCES.update("duel/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 2048, 30044506, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(battles=2048,rounds=79895,draws=64514,checksum=data["checksum"])
    if any(summary[k]!=n or model[k]!=n for k,n in counts.items()) or model["mismatches"]:
        raise ValueError("Battle, draw or replay coverage differs")
    stats = dict(aFirst=1065,ties=303,skipped=717,postLogCost=306,simultaneous=3,timeouts=542,poison=3824,
                 regeneration=5505,critical=513,leech=585,damage=97821,outcomes=[741,762,545],effectRows=1920)
    if any(summary[k]!=v for k,v in stats.items()) or sum(summary["choices"])!=2*79895:
        raise ValueError("Combat summary mismatch")
    for name,total in dict(skip_debit=306,early_zero=5,append_refresh=5,limit_leech=74).items():
        if model["changes"][name]!=dict(battles=total,outcomes=0):
            raise ValueError(f"Unexpected sensitivity to {name}")
    examples = summary["examples"]
    if (examples["paidAfterDeath"]["snapshot"]!=[80,100,100,100]
            or examples["paidAfterDeath"]["last"]!=[1,6,1,0,15,0,0,0,100,0,80,65,100,100]
            or examples["reverseLethal"]["last"][-2]!=80
            or examples["doubleKnockout"]["header"]!=[3,1,8,15]
            or examples["overkillLeech"]["first"][4:8]!=[90,0,22,0]
            or examples["timeout"]["header"]!=[3,100,2,0]):
        raise ValueError("Directed battle changed")
    effects = model["effects"]
    if (effects["rows"],effects["rounds"])!=(1920,6131) or effects["outcome_changes"]!=dict(early_zero=215,append_refresh=122):
        raise ValueError("Wrong number of directed effect cases")
    for name,key,i,a,b in (("early_zero","signed",106,1,2),("append_refresh","refresh",724,2,1)):
        game,probe = summary["effects"][key],effects["examples"][name]
        if (game["id"]!=i or probe["id"]!=i or game["record"]!=probe["original"]
                or (probe["original"][0],probe["changed"][0])!=(a,b)):
            raise ValueError(f"Inconsistent winner in {key}")
    signed,refresh = (effects["examples"][k] for k in ("early_zero","append_refresh"))
    if ([signed[k][13] for k in ("original","changed")]!=[3,8]
            or [refresh[k][27] for k in ("original","changed")]!=[100,95]
            or [refresh[k][41] for k in ("original","changed")]!=[6,1]):
        raise ValueError("Incorrect intermediate HP")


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
        if (build["kernel_sha256"] != data["source_sha256"]["duel/src/lib.rt"]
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
