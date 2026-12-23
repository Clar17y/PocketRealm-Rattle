"""Validate the recorded schedule or recompute it from six individual trials."""
import argparse
import json
from pathlib import Path
from statistics import median

from trial import FAULTS, MODES, ROOT, inputs
from evidence.sources import unique_keys

PLAN = ["serial", "one", "three", "three", "one", "serial"]


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def combine(paths):
    records = [read(path) for path in paths]
    result = {"runs": []}
    for row in records:
        for key in ("source_sha256", "faults"):
            if row[key] != result.setdefault(key, row[key]):
                raise ValueError(f"Inconsistent {key}")
        result["runs"].append({key: row[key] for key in ("mode", "wall_ns")})
    return result


def check(records, verify_sources):
    if records["faults"] != list(FAULTS) or len(FAULTS) != 21:
        raise ValueError("Expected all 21 world boss changes")
    if verify_sources and records["source_sha256"] != inputs():
        raise ValueError("Measured inputs differ from this checkout")
    rows = records["runs"]
    if [row["mode"] for row in rows] != PLAN:
        raise ValueError("Unexpected trial order")
    if any(type(row["wall_ns"]) is not int or row["wall_ns"] <= 0 for row in rows):
        raise ValueError("Expected positive integer times")
    samples = {mode: [row["wall_ns"] / 1e9 for row in rows if row["mode"] == mode]
               for mode in MODES}
    return [f"| {mode} | {a:.3f} | {b:.3f} | {median([a,b]):.3f} | "
            f"{median(samples['serial'])/median([a,b]):.2f}× |"
            for mode, (a,b) in samples.items()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-sources", action="store_true")
    parser.add_argument("trials", nargs="*", type=Path)
    args = parser.parse_args()
    folder = ROOT / "proofbatch"
    data = combine(args.trials) if args.trials else read(folder / "timings.json")
    table = check(data, args.verify_sources)
    if not args.trials:
        report = (folder / "README.md").read_text(encoding="utf-8")
        if "\n".join(table) not in report:
            raise ValueError("Stale results table")
    print("\n".join(table))


if __name__ == "__main__":
    main()
