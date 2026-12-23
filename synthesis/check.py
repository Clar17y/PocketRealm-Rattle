"""Check every selected report offline and optionally match local historical sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from evidence.sources import unique_keys
from measure.check_series import validate
from synthesis.archive import audit_new, measurement_paths
from synthesis.summary import STEPS, render
from synthesis.chart import figure


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def run_reader(*args):
    result = subprocess.run([sys.executable, "-B", *args], cwd=ROOT, capture_output=True)
    if result.returncode:
        raise ValueError(f"Reader failed for {args[0]}\n{result.stderr.decode(errors='replace')}")


def require_panel(data, expected):
    if (data["blocks"], data["rounds"], data["warmups"], data["fresh_count"]) != (8, 16, 12, 12):
        raise ValueError("Different sampling plan")
    if data["node"] != "v24.24.0" or data["cpu"] != 15:
        raise ValueError("Different runtime or CPU")
    engines = set(data["binary_sha256"])
    if not expected.issubset(engines) or len(engines) != 4:
        raise ValueError(f"Missing or unexpected workers, expected {expected}")
    for order in ("ordered", "shuffled"):
        samples = data[order]["warm_ns"]
        if len(samples) != 128:
            raise ValueError("Incomplete warm run")
        for start in range(0, 128, 16):
            validate(samples[start:start+16], engines, 16)
        validate(data[order]["fresh"], engines, 12, fresh=True)


def check_selection(series):
    # Keep a study out only when its worker type or measurement boundary differs.
    special = {33: None, 37: "numeric", 38: "expanded", 42: "numeric", 46: "numeric", 47: "numeric"}
    studies = ("curves bridge craft traversal participants healing assignment roster "
               "windows bets rooms - spellbook rotation battle bossround raidround").split()
    planned = {area: number for number, area in enumerate(studies, 32) if area != "-"}
    if list(series) != list(planned):
        raise ValueError("Expected every later study exactly once in publication order")
    for area, entry in series.items():
        measurement_paths(area, entry)
        if entry["pr"] != planned[area] or entry["primary"] != special.get(entry["pr"], "timing"):
            raise ValueError(f"Wrong PR or primary comparison for {area}")


def collect(series):
    check_selection(series)
    # The per-study readers use independent working processes and perform no builds.
    paths = [f"{area}/results/check.py" for area in series]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for _ in pool.map(run_reader, paths):
            pass
    trials = {}
    for area, entry in series.items():
        files = measurement_paths(area, entry)
        if not re.fullmatch(r"[A-Za-z0-9 ,.-]+", entry["title"]):
            raise ValueError("Expected a plain study title")
        panels = {Path(f).stem: read(ROOT / f) for f in files}
        trials[area] = panels
        main = entry["primary"]
        if area == "bridge":
            if main is not None:
                raise ValueError("Do not mix transport and compute trials")
            continue
        if main is None:
            raise ValueError(f"No primary comparison for {area}")
        panels["build"] = read(ROOT / area / "results/build.json")
        data = panels[main]
        required = {"rust", "rattle", "native" if area == "traversal" else "numeric"}
        require_panel(data, required)
        if area in STEPS:
            step = panels[STEPS[area]]
            require_panel(step, {"rust","rattle","native"})
            # Assignment uses individual draws in the main comparison and
            # the original panel for the step and full workers.
            for order in ("ordered", "shuffled"):
                for column in ("input_sha256","expected_sha256"):
                    if data[order][column] != step[order][column]:
                        raise ValueError(f"Unmatched step comparison for {area}")
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-history", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    series = read(HERE / "series.json")
    trials = collect(series)
    if args.verify_history:
        run_reader("reports/index.py")
    run_reader("evidence/check.py", *(["--verify-history"] if args.verify_history else []))
    if args.verify_history:
        refs, drift, measurements, records = audit_new(ROOT, series)
        print(f"Verified {refs} later references in {measurements} measurements and {records} other records")
        print("Changed working sources", drift)
    print(f"Validated first comparison and {len(trials)} later readers")
    files = {"RESULTS.md": render(series, trials), "warm.svg": figure(series, trials)}
    for name, text in files.items():
        path = HERE / name
        if args.write:
            path.write_bytes(text.encode())
        elif path.read_bytes() != text.encode():
            raise ValueError(f"Stale {name}. Run python3 -B synthesis/check.py --write")
    print("PASS tables and figure match the recorded runs")


if __name__ == "__main__":
    main()
