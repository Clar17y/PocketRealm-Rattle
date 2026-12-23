"""Recompute the accuracy measurements, coverage and table entries without a compiler."""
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
    "ordered": ("34757506362bc781a7f9a4615a7d390128dd3542328e559a2198807fe268a1b9",
                "50313d3bbcd6782d942c8ccae5b47f92c75840d7350c70a3e477ff42df48246b"),
    "shuffled": ("af7d8469cb209b83f2bfd7f2b2d9d7121e5ce61d29805167e349594d93f29640",
                 "bd46523062fa1d265ef6b3faf7f4786be1f21d45157256db56cdfe21051ad343"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "threat/game.mjs", "measure/combat.mjs"}
SOURCES.update("accuracy/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 200000, 932308358592981, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(hit=200000, recorded=200000, utility=59895, integer=160000, boundary=400,
                  fractional=39600, low=53017, high=17504, landed=104463, unitDraws=15972)
    if any(summary[k] != n for k,n in counts.items()) or summary["checksum"] != data["checksum"]:
        raise ValueError("Unexpected fixture counts")
    if model != dict(rows=200000, rolls=800000, landed=104463, utility=59895, unit_draws=15972,
                     inverted=27225, recorded_mismatches=0):
        raise ValueError("Incorrect recorded-power or utility result")


MODES = {"pvp":"PvP", "pve_open_world":"Open world", "pve_expedition":"Expedition", "pve_boss":"Boss"}


def validate_native(d):
    from collections import Counter
    from struct import pack, unpack

    def bits(x):
        return unpack(">Q",pack(">d",x))[0]

    def stop(p):
        n,q = p.as_integer_ratio()
        return ((n << 53) + q - 1)//q

    total = dict(rows=200000, power=104, chance=24, mixed=0, below=8, equal=16, above=8,
                 grid_pairs=16, grid_rolls=19)
    if d["total"] != total or d["nearest_at_differing_powers"] != {"v8":64,"rattle":40} or d["power_steps"] != {"1":104}:
        raise ValueError("Unexpected power comparison")
    if {k:sum(v[k] for v in d["modes"].values()) for k in total} != total:
        raise ValueError("Invalid mode totals")
    cases = d["chance_examples"]
    if len(cases) != total["chance"] or len({x["id"] for x in cases}) != len(cases):
        raise ValueError("Wrong number of distinct cases")
    if set(d["modes"]) != set(MODES) or any(m["rows"] != 50000 for m in d["modes"].values()):
        raise ValueError("Wrong score grid by mode")
    groups = {m:Counter() for m in MODES}
    numerators = set()
    for x in cases:
        counts = groups[x["mode"]]
        counts["chance"] += 1
        a,b = x["v8_chance"],x["rattle_chance"]
        start,end = sorted([stop(a),stop(b)])
        if ([start,end] != [x["grid_start"],x["grid_end"]] or bits(b)-bits(a) != x["steps"]
                or abs(x["steps"]) not in (1,2) or not 0 <= start <= end <= 2**53 or end-start > 2):
            raise ValueError("Invalid interval or bit distance")
        numerators.update(range(start,end))
        if x["v8_flags"][1:] != [1,0,0] or x["rattle_flags"][1:] != [int(bits(a)+i < bits(b)) for i in (-1,0,1)]:
            raise ValueError("Directed hit result disagrees with the cutoffs")
        counts["grid_pairs"] += int(end > start)
        counts["grid_rolls"] += end-start
        for k,old,new in zip(("mixed","below","equal","above"),x["v8_flags"],x["rattle_flags"],strict=True):
            counts[k] += int(old != new)
    if len(numerators) != 17:
        raise ValueError("Unexpected number of distinct grid values")
    for mode,counts in groups.items():
        if any(counts[k] != d["modes"][mode][k] for k in total if k not in ("rows","power")):
            raise ValueError(f"Inconsistent {mode} decisions")


def audit_text(data, native, text):
    verify_tables(data, LABELS, text)
    keys = ("power","chance","below","equal","above","grid_pairs","grid_rolls")
    for mode,label in {**MODES, "total":"Total"}.items():
        row = native["total"] if mode == "total" else native["modes"][mode]
        rendered = "| " + " | ".join([label, *(str(row[k]) for k in keys)]) + " |"
        if text.splitlines().count(rendered) != 1:
            raise ValueError(f"Missing or incorrect {label} counts")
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
    native = json.loads((args.directory / "native.json").read_text())
    validate_native(native)
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text())
        if (build["kernel_sha256"] != data["source_sha256"]["accuracy/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        audit_text(data, native, (HERE / "REPORT.md").read_text(encoding="utf-8"))
        print("PASS data audit. Native hit compatibility failed as recorded.")
