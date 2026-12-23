"""Recompute the end-to-end transport comparison from recorded, balanced observations."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAMES = ("rattle","rust")
ORDERS = ("ordered","shuffled")
CONFIGS = [("game","Game on Node","Trace","local"),("numeric","Numeric Node","Trace","local")]
for batch in (1,8,64):
    for mode in ("summary","trace"):
        for worker in NAMES:
            CONFIGS.append((f"{worker}-{mode}-{batch}",worker.title(),mode.title(),batch))
KEYS = {row[0] for row in CONFIGS}

BUILD = {"bridge/stage.py","bridge/worker.rt","bridge/worker.rs","duel/bench.rs","duel/bench.mjs",
         "duel/replay/src/main.rt","duel/replay/BUILD.bazel","duel/replay/proofs/Lib.antt",
         "duel/grids.sha256","actions/proofs/Invariants.antt"}
for crate in ("bridge","duel","actions","damage"):
    BUILD.update(f"{crate}/{p}" for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
CALLER = {"bridge/benchmark.mjs","bridge/corpus.mjs","bridge/client.mjs","duel/game.mjs",
          "measure/combat.mjs","inventory/pinned.mjs","threat/game.mjs","measure/grid.mjs"}


def read(directory,name):
    return json.loads((directory/(name+".json")).read_bytes())


def hashes(mapping,paths,verify):
    if set(mapping)!=paths:
        raise ValueError("Unexpected file set")
    for path,digest in mapping.items():
        if not re.fullmatch("[0-9a-f]{64}",digest):
            raise ValueError(f"Malformed digest for {path}")
        if verify and sha256((ROOT/path).read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Measured source differs for {path}")


def positive(sample,keys):
    if set(sample)!=set(keys) or any(type(n) is not int or n<=0 for n in sample.values()):
        raise ValueError("Missing or invalid measurement")


def check_block(block):
    rows = block["timings"]
    if len(rows)!=len(KEYS):
        raise ValueError("Wrong block length")
    for row in rows:
        positive(row,KEYS)
    positive(block["peaks"],NAMES)
    for column in zip(*rows,strict=True):
        if set(column)!=KEYS:
            raise ValueError("Unbalanced positions")
    pairs = Counter((a,b) for row in rows for a,b in zip(row,list(row)[1:]))
    if len(pairs)!=len(KEYS)*(len(KEYS)-1) or set(pairs.values())!={1}:
        raise ValueError("Unbalanced neighbors")


def validate(directory,verify=False):
    build = read(directory,"build")
    hashes(build["sources"],BUILD,verify)
    hashes(build["outputs"],{"numeric.mjs","rust","rattle","rattle.verdict"},False)
    if build["outputs"]["rattle"]!=build["outputs"]["rattle.verdict"]:
        raise ValueError("Worker and verdict differ")
    if build["compiler"]!="f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0":
        raise ValueError("Unexpected compiler")
    protocol = read(directory,"protocol")
    if protocol!=dict(battles=3968,frames=180,failed_frames=23,max_reply_bytes=719380,
                      request_sha256="fcf0c607f055e85badfc934683badc4f9bfac3db49703008fb41a35cdd41be38",
                      response_sha256="e6cb53fe032540893137ced4afe6de13b9d4be8f63b7346a8232e7e22068fb38"):
        raise ValueError("Malformed protocol evidence")
    expected = dict(checked=31744,counts=[1,8,64,128],maxTrace=True,busy=True,cancelled=True,recovered=True)
    if read(directory,"integration")!=[expected,expected]:
        raise ValueError("Client integration counts")
    data = read(directory,"timing")
    runs = [data]
    if directory.resolve()==HERE:
        runs.append(read(directory,"repeat"))
    for run in runs:
        hashes(run["sources"],CALLER,verify)
        if (run["node"],run["seed"],run["discarded"],run["rows"],run["rounds"],run["traceWords"])!=(
                "v24.24.0",20261231,4,2048,79895,1126722):
            raise ValueError("Unexpected caller or corpus")
        if run["outputs"]!=build["outputs"] or run["inputs"]!=[
                "c6f1c1102c583997a70aae39909e5f0175fdf2cec326aca5ebd47b2041b937fc",
                "cdeaaf570ba4a3fc040e844659b34753a2dfa634d277e6c67e57ac5bdaf6de45"]:
            raise ValueError("Timed inputs or outputs changed")
        if any(run[k]!=data[k] for k in ("cpu","node_sha256","sources")):
            raise ValueError("Different caller or CPU")
        for name in ORDERS:
            if len(run[name])!=2:
                raise ValueError("Expected two blocks")
            for block in run[name]:
                check_block(block)
        fresh = run["fresh"]
        if (fresh["id"],fresh["rounds"],len(fresh["first_ns"]))!=(74,10,12):
            raise ValueError("Incorrect startup probe")
        if Counter(next(iter(row)) for row in fresh["first_ns"])!=Counter(rattle=6,rust=6):
            raise ValueError("Unbalanced fresh orders")
        for sample in fresh["first_ns"]:
            positive(sample,NAMES)
    return runs


def table(runs):
    lines = []
    for key,worker,mode,batch in CONFIGS:
        times = [median(row[key] for block in series[name] for row in block["timings"])/series["rows"]/1000
                 for series in runs for name in ORDERS]
        line = [worker,mode,str(batch),*(f"{x:.3f}" for x in times)]
        lines.append("| "+" | ".join(line)+" |")
    for worker in NAMES:
        fresh = [median(p[worker] for p in series["fresh"]["first_ns"])/1e6 for series in runs]
        peak = [b["peaks"][worker] for series in runs for name in ORDERS for b in series[name]]
        lines.append(f"| {worker.title()} | "+" | ".join(f"{v:.3f}" for v in fresh)
                     + f" | {min(peak)}–{max(peak)} |")
    return lines


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory",nargs="?",type=Path,default=HERE)
    parser.add_argument("--verify-sources",action="store_true")
    args = parser.parse_args()
    rows = table(validate(args.directory,args.verify_sources))
    print("\n".join(rows))
    if args.directory.resolve()==HERE:
        lines = (HERE/"REPORT.md").read_text(encoding="utf-8").splitlines()
        if any(lines.count(row)!=1 for row in rows):
            raise ValueError("A table entry differs from the samples")
        print("PASS both transport series and report tables")
