"""Recompute the craft measurements, coverage and table entries without a compiler."""
import argparse
from hashlib import sha256
import re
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
    "ordered": ("2f28a6f42688129b25c2a20fef18081dcffafc3b0581c8baa20c3b008bba2414",
                "29c6e209a2c6eb062ec83f01aa49b08a1431357b91f574f9cdad8b533fb714ee"),
    "shuffled": ("6980606e8dc21dd87d6aa5ab9cbf3846c543689c6c542648bbcec5719aea257f",
                 "c3641e3e3134916979934a08c645dba51954c31bc7644e5cf37cb3b889f07cfe"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "rolls/game.mjs","bonuses/game.mjs","rolls/proofs/Invariants.antt"}
for crate in ("accuracy","bonuses","rolls"):
    SOURCES.update(crate+"/"+file for file in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
SOURCES.update("craft/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 100000, 711688648157091, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    coverage = dict(chains=100000,checksum=data["checksum"],series=25293,continuations=74707,
                    tiers=[68576,28540,2511,373],initialCalls=150350,allCalls=219712,afterCrit=23365,
                    nextTiersDiffer=12173,earlierTotalsDiffer=29030,awards=65536,duplicates=14108,
                    criticals=50003,oddDrawCounts=19640,costs=[18833,16946,10702,3522])
    if any(summary[k]!=v for k,v in coverage.items()):
        raise ValueError("Unexpected sample or consumption counts")
    if (summary["initialCalls"]+2*sum(k*n for k,n in enumerate(summary["tiers"]))!=summary["allCalls"]
            or sum(summary["costs"])!=summary["criticals"] or sum(summary["tiers"])!=summary["chains"]):
        raise ValueError("Inconsistent slot and draw counts")
    for key,ref in (("awards","awards"),("criticals","criticals"),("chains","chains"),
                    ("continuations","continuations"),("after_crit","afterCrit"),
                    ("next_tiers_differ","nextTiersDiffer"),("earlier_totals_differ","earlierTotalsDiffer")):
        if model[key]!=summary[ref]:
            raise ValueError(f"Model disagrees on {key}")
    if (model["mismatches"],model["partial_masks_change_totals"],model["input_over_option_changes_tiers"])!=(0,34999,1731):
        raise ValueError("Wrong model comparison")
    if (model["mixed_masks"],model["both_multipliers"],model["after_epic"])!=(65030,12359,211):
        raise ValueError("Unexpected comparison denominators")
    ex = summary["examples"]
    first,second = ex["discard"]["rows"]
    if (first["result"][5:10]!=[8,8,3,5,1] or first["result"][19]!=0.05 or second["pos"]!=5
            or second["result"][0]!=0 or ex["discard"]["earlierTier"]!="epic"
            or (model["first"]["id"],model["first"]["original"],model["first"]["changed"])!=(2,0,3)):
        raise ValueError("Broken two-item example")
    if (ex["partial"]["mask"]!=153 or ex["partial"]["picks"]!=[10,0.05,11,0.19,8,11,10,0.05]
            or ex["partial"]["used"]!=4 or ex["partial"]["totals"][9]!=0.1):
        raise ValueError("Incorrect mixed-supply example")
    if ((ex["nonfinite"]["factor"],ex["inputOnly"]["factor"])!=(1,10)
            or ex["halfStep"]["result"]["critChance"]!=0.37500000000000006
            or ex["halfStep"]["result"]["rarity"]!="uncommon"):
        raise ValueError("Unexpected multiplier or rounded threshold")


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


def contrast(data,initial,build,verify,*,legacy=False):
    check(initial,("numeric","rust","initial","rattle"),100000,711688648157091,GRIDS,SOURCES,
          verify_files=verify)
    for key in ("source_sha256","compiler_sha256","cpu","node","rustc","rust_flags"):
        if initial[key]!=data[key]:
            raise ValueError(f"Changed comparison setting {key}")
    for key in ("rust","rattle","numeric"):
        if initial["binary_sha256"][key]!=data["binary_sha256"][key]:
            raise ValueError(f"Different executables for {key}")
    if initial["initial_sha256"]!=build["initial_kernel_sha256"]:
        raise ValueError("Different original source")
    if not legacy:
        builders = initial["builder_sha256"]
        if set(builders)!={"craft/contrast.py","craft/controls.py","measure/mutations.py"}:
            raise ValueError("Unexpected comparison builders")
        for name,digest in builders.items():
            if not re.fullmatch("[0-9a-f]{64}",digest):
                raise ValueError(f"Invalid comparison builder digest {name}")
            if verify and sha256((HERE.parents[1]/name).read_bytes()).hexdigest()!=digest:
                raise ValueError(f"Changed comparison builder {name}")
    return initial["binary_sha256"]["initial"]==build["initial_binary_sha256"]


def comparison_row(label,order,data):
    samples = data[order]["warm_ns"]
    def times(rows):
        return [median(s[k] for s in rows)/1e6 for k in ("initial","rattle")]
    before,after = times(samples)
    blocks = (times(samples[i:i+16]) for i in range(0,128,16))
    gains = [100*(1-b/a) for a,b in blocks]
    wins = sum(s["rattle"]<s["initial"] for s in samples)
    return (f"| {label} | {order.title()} | {before:.3f} | {after:.3f} | {100*(1-after/before):.1f}% | "
            f"{min(gains):.1f}–{max(gains):.1f}% | {wins}/128 |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data, summary, model = [json.loads((args.directory / f"{name}.json").read_text(encoding="utf-8"))
                            for name in ("timing", "reference", "model")]
    validate(data, summary, model, args.verify_sources)
    build = json.loads((HERE/"build.json").read_bytes())
    repeat = json.loads((args.directory/"contrast.json").read_bytes())
    matched = contrast(data,repeat,build,args.verify_sources)
    print("Initial executable matches original link",matched)
    report(data,tuple(LABELS))
    if args.directory.resolve()==HERE:
        first = json.loads((HERE/"contrast-first.json").read_bytes())
        if not contrast(data,first,build,args.verify_sources,legacy=True) or not matched:
            raise ValueError("Different original binary")
        if (build["kernel_sha256"]!=data["source_sha256"]["craft/src/lib.rt"]
                or build["binary_sha256"]!=data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        text = (HERE/"REPORT.md").read_text(encoding="utf-8")
        audit_text(data,text)
        for label,study in (("First",first),("Repeat",repeat)):
            for order in GRIDS:
                if text.splitlines().count(comparison_row(label,order,study))!=1:
                    raise ValueError(f"Unexpected {order} comparison row")
        for key in ("next_tiers_differ","earlier_totals_differ","mixed_masks","both_multipliers","after_epic"):
            if f"{model[key]:,}" not in text:
                raise ValueError(f"Missing count for {key}")
        print("PASS timing tables, comparison panels and coverage")
