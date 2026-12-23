"""Read the pinned research snapshot, run its readers and reproduce the comparison."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from chart import chart
from comparison import summarize
from sources import audit, unique_keys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEND = "9777870513793f63053a9421831aadf1f9aa82c9"
POWER = "4272963dce07560c49527af584dd228df83ff5a9"


def read(name):
    return json.loads((ROOT / name).read_bytes(),object_pairs_hook=unique_keys)


def reader(path,*args):
    proc = subprocess.run([sys.executable,"-B",path,*args],cwd=ROOT,capture_output=True)
    if proc.returncode:
        raise ValueError(f"{path} failed\n{proc.stderr.decode(errors='replace')}")


def collect(series):
    if len(series)!=28:
        raise ValueError("This snapshot covers 28 distinct numeric comparisons")
    trials,measurements = {},{}
    records = {"results/samples.json":SPEND}
    reader("results/check.py")
    # Reuses accuracy's original input pairs. Audit this comparison without
    # giving one workload a second vote in the across-study counts.
    reader("power/results/check.py")
    for name in ("timing","repeat"):
        measurements[f"power/results/{name}.json"] = POWER
    records["power/results/build.json"] = POWER
    for area,entry in series.items():
        if not re.fullmatch("[a-z]+",area):
            raise ValueError("Invalid study name")
        folder = f"{area}/results"
        panels = [entry["primary"],*entry["additional"]]
        if len(set(panels))!=len(panels) or not all(re.fullmatch("[a-z]+",x) for x in panels):
            raise ValueError(f"Bad measurement list for {area}")
        files = {}
        for key in panels:
            path = f"{folder}/{key}.json"
            files[key] = read(path)
            measurements[path] = entry["commit"]
        first = files[entry["primary"]]
        for key,other in files.items():
            if any(first[g][field]!=other[g][field] for g in ("ordered","shuffled")
                   for field in ("input_sha256","expected_sha256")):
                raise ValueError(f"Unmatched inputs or answers in {area}/{key}")
        reader(f"{folder}/check.py")
        if area=="regen":
            reader(f"{folder}/check.py",f"{folder}/replication.json")
        build = {}
        if area not in ("regen","raid","inventory"):
            path = f"{folder}/build.json"
            records[path] = entry["commit"]
            build = read(path)
        trials[area] = (entry["title"],files,build)
    return trials,measurements,records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="Regenerate the comparison from saved measurements")
    parser.add_argument("--verify-history",action="store_true",help="Require all pinned Git objects locally")
    args = parser.parse_args()
    series = read("evidence/series.json")
    trials,measurements,records = collect(series)
    print(f"Validated {len(trials)} study readers and the spending and power readers")
    if args.verify_history:
        count,drift = audit(ROOT,measurements,records=records)
        print(f"Verified {count} measured source references in {len(measurements)} files and {len(records)} other records")
        print("Working sources changed since at least one run",drift)
    for name,body in (("comparison.md",summarize(trials)),("native.svg",chart(trials))):
        target = HERE / name
        if args.write:
            target.write_bytes(body.encode())
        elif target.read_bytes()!=body.encode():
            raise ValueError(f"{name} is stale")
    print("Comparison matches the pinned series")


if __name__=="__main__":
    main()
