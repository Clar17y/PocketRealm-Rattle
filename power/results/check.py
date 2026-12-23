"""Audit the saved runtime checks and both paired timing runs without building."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from check_series import check,report
from tables import verify_tables

LABELS = {"game":"Game projection","rust":"Rust","native":"Built-in Rattle","rattle":"Compatibility Rattle"}
GRIDS = {
    "ordered": ("34757506362bc781a7f9a4615a7d390128dd3542328e559a2198807fe268a1b9",
                "50313d3bbcd6782d942c8ccae5b47f92c75840d7350c70a3e477ff42df48246b"),
    "shuffled": ("af7d8469cb209b83f2bfd7f2b2d9d7121e5ce61d29805167e349594d93f29640",
                 "bd46523062fa1d265ef6b3faf7f4786be1f21d45157256db56cdfe21051ad343"),
}
SOURCES = {"measure/compare.py","measure/matched.py","inventory/pinned.mjs","threat/game.mjs",
           "measure/combat.mjs","accuracy/bench.mjs","accuracy/bench.rs","accuracy/game.mjs",
           "power/benchmark.py"}
for crate in ("power","accuracy","exploration"):
    SOURCES.update(crate+"/"+p for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
for crate in ("power","accuracy"):
    SOURCES.update(crate+"/replay/"+p for p in ("BUILD.bazel","src/main.rt","proofs/Lib.antt"))


def read(folder,name):
    return json.loads((folder / (name+".json")).read_text(encoding="utf-8"))


def validate(folder,verify):
    data = read(folder,"timing")
    check(data,tuple(LABELS),200000,932308358592981,GRIDS,SOURCES,verify_files=verify)
    ref = read(folder,"reference")
    if ref!=dict(freshHits=131072,previews=62500,raw=301608,zero=133040,subnormal=385,
                 ordinary=168183,square=56,tableEdges=9216):
        raise ValueError("Incorrect supplemental coverage")
    model,std,legacy = (read(folder,k) for k in ("model","runtime","legacy"))
    expected = {"prior":(200000,200000,19443), "fresh":(131072,131072,13004),
                "curve":(200098,190068,17048), "forecast":(62500,62500,1932), "raw":(301608,301608,16035)}
    if set(model["counts"])!=set(expected) or set(std)!=set(expected) or set(legacy)!=set(expected):
        raise ValueError("Missing or extra runtime groups")
    for name,(size,computed,different) in expected.items():
        squares = int(name in ("curve","raw"))
        if (model["counts"][name]!=dict(rows=size,computed=computed,squares_differ=squares,differences=0)
                or std[name]!=dict(powers=computed,different=0)
                or (legacy[name]["powers"],legacy[name]["different"])!=(computed,different)):
            raise ValueError(f"Unexpected comparisons for {name}")
    if model["examples"] or model["squares"]["curve"]!=dict(id=90424,base=0.9054154238579476,
            square=0.8197770897598669,pow=0.819777089759867):
        raise ValueError("Host model or square witness changed")
    return data


def audit_saved(data,verify):
    build = read(HERE,"build")
    original = read(ROOT / "accuracy/results","timing")
    arm = read(HERE,"arm")
    if (arm["table_words"],arm["scalars"])!=(640,17):
        raise ValueError("Wrong table or coefficient count")
    for name,n,plain,off in (("prior",200000,0,122),("curve",190068,1,109)):
        if (arm["fast"][name]!=dict(rows=n,plain=plain,with_square=0)
                or arm["off"][name]!=dict(rows=n,plain=off,with_square=off)):
            raise ValueError("Unexpected C arithmetic comparison")
    if (build["kernel_sha256"]!=data["source_sha256"]["power/src/lib.rt"]
            or build["binary_sha256"]!=data["binary_sha256"]["rattle"]
            or data["binary_sha256"]["native"]!=original["binary_sha256"]["rattle"]
            or data["binary_sha256"]["rust"]!=original["binary_sha256"]["rust"]):
        raise ValueError("Unexpected measured source or executable")
    repeat = read(HERE,"repeat")
    check(repeat,tuple(LABELS),200000,932308358592981,GRIDS,SOURCES,verify_files=verify)
    for field in ("cpu","node","rustc","rust_flags","compiler_sha256","binary_sha256","source_sha256"):
        if repeat[field]!=data[field]:
            raise ValueError(f"Changed between runs: {field}")
    text = (HERE / "REPORT.md").read_text(encoding="utf-8")
    verify_tables(data,LABELS,text)
    for grid in GRIDS:
        first = data[grid]["warm_ns"]
        follow = repeat[grid]["warm_ns"]
        for rows in (first,follow):
            if not all(row["native"]<row["rattle"]<row["game"] for row in rows):
                raise ValueError("Unexpected paired timing order")
            premium = median(r["rattle"] for r in rows)/median(r["native"] for r in rows)-1
            if f"{100*premium:.1f}%" not in text:
                raise ValueError(f"Incorrect {grid} slowdown")
        for label in ("native","rattle"):
            mid = median(r[label] for r in follow)/1e6
            if f"{LABELS[label]} {grid} {mid:.3f} ms" not in text:
                raise ValueError(f"Repeat median mismatch for {label} {grid}")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory",nargs="?",type=Path,default=HERE)
    parser.add_argument("--verify-sources",action="store_true")
    args = parser.parse_args()
    data = validate(args.directory,args.verify_sources)
    report(data,tuple(LABELS))
    if args.directory.resolve()==HERE:
        audit_saved(data,args.verify_sources)
        print("PASS runtime comparisons, original controls and two timing series")
