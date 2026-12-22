"""Recalculate numeric and transport results. Source matching is an explicit option."""
from argparse import ArgumentParser
from collections import Counter
import json
import hashlib
import re
from pathlib import Path
from statistics import median, quantiles
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, describe, report

ENGINES = ("node", "rust", "full", "early")
SOURCES = {"inventory/src/lib.rt", "inventory/proofs/Invariants.antt", "inventory/specs/Lib.antt",
           "inventory/BUILD.bazel", "inventory/proofs/Lib.antt", "inventory/replay/proofs/Lib.antt",
           "inventory/replay/src/main.rt", "inventory/replay/BUILD.bazel", "inventory/variants.py",
           "inventory/benchmark.py", "inventory/bench.mjs", "inventory/bench.rs",
           "inventory/transport.mjs", "measure/matched.py", "measure/compare.py"}
GRIDS = {
    "ordered": ("fecd0ddefc67f3cf409f18b6dc380d430c7d130f5b48a071296afc49b9c197e5",
                "e7d98aabad583143f48180c640f62e38329ea7099ac41cd0b3cad235c962a4b2"),
    "shuffled": ("3814017d214ea212e95dea062cd16646ec63295c470597e84522f9321cdb6889",
                 "23d5f3311ac4569d5117d6a012bb4ea6b94bb46bedef28883185a9ca82042a3a"),
}


def transport(data, timing):
    sizes = [0, 1, 8, 64, 512, 4096]
    if data["metadata"] != {
        "cpu": timing["cpu"], "node": timing["node"], "node_sha256": timing["binary_sha256"]["node"],
        "worker_sha256": timing["binary_sha256"]["early"],
        "transport_sha256": timing["source_sha256"]["inventory/transport.mjs"],
        "plan_sha256": timing["source_sha256"]["inventory/bench.mjs"],
        "input_sha256": GRIDS["ordered"][0], "expected_sha256": GRIDS["ordered"][1],
    }:
        raise ValueError("Transport trial does not match the measured worker, sources, data or environment")
    passes = data["passes"]
    if (data["count"], data["groups"], data["warmups"], data["repeats"], len(passes)) != (8192, sizes, 6, 18, 18):
        raise ValueError("Unexpected pipe measurement setup")
    for row in passes:
        if sorted(k for k, _ in row) != sizes or any(type(v) is not int or v <= 0 for _, v in row):
            raise ValueError("Incomplete pipe pass")
    for column in zip(*passes, strict=True):
        if Counter(tag for tag, _ in column) != Counter({k: 3 for k in sizes}):
            raise ValueError("Unbalanced transport sample")
    pairs = Counter((a[0], b[0]) for row in passes for a, b in zip(row, row[1:]))
    if len(pairs) != 30 or set(pairs.values()) != {3}:
        raise ValueError("Unbalanced preceding transport modes")
    for size in sizes:
        print("local" if not size else size, describe([dict(row)[size] / data["count"] for row in passes]), "ns/plan")


def check_report(timing, trials):
    """Match published cells to raw observations, avoiding double rounding."""
    report_rows = [[x.strip() for x in line.strip("|").split("|")]
                   for line in (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
                   if line.startswith("|")]
    expected = []
    labels = ["Numeric Node", "Rust", "Rattle full scan", "Rattle early exit"]
    for engine, label in zip(ENGINES, labels, strict=True):
        row = [label]
        for grid in GRIDS:
            lo, mid, hi = quantiles([sample[engine] / 1e6 for sample in timing[grid]["warm_ns"]],
                                    method="inclusive")
            row.append(f"{mid:.3f} ({lo:.3f}–{hi:.3f})")
        expected.append(row)
    for grid, title in zip(GRIDS, ("Original", "Shuffled"), strict=True):
        for engine, label in zip(ENGINES, ("Node", "Rust", "Full scan", "Early exit"), strict=True):
            cols = zip(*(row[engine] for row in timing[grid]["fresh"]), strict=True)
            startup, parse, first, wall, peak = map(median, cols)
            expected.append([title, label, *(f"{v/1e6:.3f}" for v in (startup, parse, first, wall)),
                             f"{peak/1024:.2f}"])
    for size in trials[0]["groups"]:
        expected.append([f"{size:,}" if size else "Local JavaScript, no pipe",
                         *(f"{median(dict(p)[size] for p in trial['passes']) / trial['count']:,.2f}"
                           for trial in trials)])
    for row in expected:
        if report_rows.count(row) != 1:
            raise ValueError(f"Report and saved measurements differ. Expected {row}")


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    timing = json.loads((args.directory / "timing.json").read_text())
    check(timing, ENGINES, 356294, 372491661483068, GRIDS, SOURCES, verify_files=args.verify_sources)
    if not re.fullmatch("[0-9a-f]{64}", timing["early_sha256"]):
        raise ValueError("Malformed early-exit source hash")
    if args.verify_sources:
        sys.path.insert(0, str(HERE.parent))
        from variants import early_exit
        early = early_exit((HERE.parent / "src/lib.rt").read_text(encoding="utf-8"))
        if hashlib.sha256(early.encode()).hexdigest() != timing["early_sha256"]:
            raise ValueError("Generated early-exit source differs")
    report(timing, ENGINES)
    trials = []
    for filename in ("transport-first.json", "transport.json"):
        path = args.directory / filename
        print(filename)
        trials.append(json.loads(path.read_text()))
        transport(trials[-1], timing)
    if args.directory == HERE:
        check_report(timing, trials)
        print("PASS saved timing and transport tables")
