"""Audit the original, fully checked and accumulator versions of exploration."""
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

LABELS = {"game":"Original game","rust":"Rust","native":"Rattle step","rattle":"Rattle traversal"}
GRIDS = {
    "ordered": ("cc9cd12a160ac7f6ab89f51d0dc2ffe712c0826926b2c59a81d13121a1989ece",
                "5e6f76581a5d68b7467847bf7525ff5b32337e57f67a4e72eec7a047ea8da1b3"),
    "shuffled": ("462fe315c6269c68c62dc1f811fe8f3616a75866284e3c05b5d050c297b6f568",
                 "c308e6a56f23150a3411e4806ae4d4e71683014b5269e6b31624282a5fd0ace7"),
}
SOURCES = {"measure/compare.py","measure/matched.py","inventory/pinned.mjs","exploration/bench.mjs",
           "exploration/bench.rs","exploration/game.mjs","traversal/benchmark.py","traversal/proofs/Invariants.antt"}
for crate in ("exploration","traversal"):
    SOURCES.update(crate+"/"+p for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt",
                                       "replay/BUILD.bazel","replay/src/main.rt","replay/proofs/Lib.antt"))
EXTRA = {"traversal/variant.py","traversal/initial.rt","traversal/cost.py","measure/mutations.py"}


def read(folder,name):
    return json.loads((folder/(name+".json")).read_bytes())


def check_trace(ref,model):
    if (ref["rows"],ref["turns"],ref["states"])!=(2363,359954,[114,1169,188,892]):
        raise ValueError("Wrong split coverage")
    expected = dict(tours=4096,turns=213480,draws=1087043,travel=1024,travel_turns=104625,ambushes=4224,
                    split=ref["rows"],split_turns=ref["turns"],mismatches=0)
    if any(model[k]!=v for k,v in expected.items()):
        raise ValueError("Unexpected replay results")
    differences = model["changes"]
    if differences!=dict(masks=468,cursor=953,hidden=485,flags=582,extra=40688):
        raise ValueError("Incorrect restart comparison")
    groups = ref["groups"]
    for key,wanted in (("rows",ref["rows"]),("masks",differences["masks"]),("cursors",differences["cursor"]),
                       ("extraDraws",differences["extra"])):
        if sum(g[key] for g in groups.values())!=wanted:
            raise ValueError(f"Different split totals for {key}")
    samples = {"directed":(827,1,460,1,1),"absent":(512,4,4,0,0),
               "ordinary":(512,33,46,3,0),"high":(512,430,443,391,0)}
    for name,values in samples.items():
        if tuple(groups[name][k] for k in ("rows","masks","cursors","duplicateExit","duplicateEvent"))!=values:
            raise ValueError(f"Unexpected differences for {name}")
    case = ref["examples"]["restart"]
    if (case["prefix"],case["whole"]["used"],case["fresh"]["used"])!=([402,0,0],802,804):
        raise ValueError("Incorrect example consumption")
    common = [("zone_exit",1),("event_discovery",1)]
    for key,last in (("whole",[("ambush",102),("encounter_site",102)]),
                     ("fresh",[("zone_exit",101),("event_discovery",101)])):
        if [(e["type"],e["turnOccurred"]) for e in case[key]["events"]]!=common+last:
            raise ValueError("Incorrect example events")


def check_split_table(text, groups):
    labels = {"directed": "Directed cases", "absent": "No exit",
              "ordinary": "Exit rate 0.001", "high": "Exit rate 0.02"}
    keys = ("rows", "masks", "cursors", "duplicateExit", "duplicateEvent")
    rows = {label: [groups[name][key] for key in keys] for name, label in labels.items()}
    rows["Total"] = [sum(column) for column in zip(*rows.values())]
    lines = text.splitlines()
    for label, values in rows.items():
        row = f"| {label} | " + " | ".join(f"{value:,}" for value in values) + " |"
        if lines.count(row) != 1:
            raise ValueError(f"Expected one split row for {label}")


def compare_row(order,data):
    samples = data[order]["warm_ns"]
    def time(engine,rows):
        return median(s[engine] for s in rows)/1e6
    step,original,fast = (time(k,samples) for k in ("native","initial","rattle"))
    saving = 100*(1-fast/original)
    groups = [samples[i:i+16] for i in range(0,128,16)]
    ratios = [time("initial",g)/time("rattle",g) for g in groups]
    wins = sum(s["rattle"]<s["initial"] for s in samples)
    return (f"| {order.title()} | {step:.3f} | {original:.3f} | {fast:.3f} | {saving:.1f}% | "
            f"{min(ratios):.3f}–{max(ratios):.3f} | {wins}/128 |")


def audit(folder,verify):
    data,cost = (read(folder,key) for key in ("timing","cost"))
    check(data,tuple(LABELS),4096,1307279,GRIDS,SOURCES,verify_files=verify)
    check(cost,("rust","native","rattle","initial"),4096,1307279,GRIDS,SOURCES|EXTRA,verify_files=verify)
    if (any(data[k]!=cost[k] for k in ("cpu","node","rustc","rust_flags","compiler_sha256"))
            or any(cost["source_sha256"][k]!=v for k,v in data["source_sha256"].items())
            or any(cost["binary_sha256"][k]!=data["binary_sha256"][k] for k in ("rust","native","rattle"))):
        raise ValueError("Changed control programs")
    build = read(HERE,"build")
    if build["initial_source_sha256"]!=cost["staged_sha256"]:
        raise ValueError("Earlier recursion changed")
    reference = read(folder,"reference")
    check_trace(reference,read(folder,"model"))
    if folder.resolve()==HERE:
        previous = read(ROOT / "exploration/results","timing")
        if (build["kernel_sha256"]!=data["source_sha256"]["traversal/src/lib.rt"]
                or build["binary_sha256"]!=data["binary_sha256"]["rattle"]
                or build["initial_binary_sha256"]!=cost["binary_sha256"]["initial"]
                or previous["binary_sha256"]["rattle"]!=data["binary_sha256"]["native"]):
            raise ValueError("Unexpected recorded source or worker")
        text = (HERE/"REPORT.md").read_text(encoding="utf-8")
        verify_tables(data,LABELS,text)
        check_split_table(text,reference["groups"])
        for order in GRIDS:
            if text.splitlines().count(compare_row(order,cost))!=1:
                raise ValueError(f"Missing comparison row for {order}")
    return data,cost


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory",nargs="?",type=Path,default=HERE)
    parser.add_argument("--verify-sources",action="store_true")
    args = parser.parse_args()
    data,cost = audit(args.directory,args.verify_sources)
    report(data,tuple(LABELS))
    for order in GRIDS:
        print(compare_row(order,cost))
    print("PASS matched panels and traversal counts")
