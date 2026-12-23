"""Check four-worker measurements, the linked build and all displayed timing rows."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game projection", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}


def comparison_rows(data):
    for order in ("ordered", "shuffled"):
        rows = data[order]["warm_ns"]
        times = {k: median(r[k] for r in rows) for k in LABELS}
        ratios = " | ".join(f"{times[k] / times['rattle']:.2f}×" for k in ("game", "numeric", "rust"))
        wins = sum(r["rattle"] < r["numeric"] for r in rows)
        yield f"| {order} | {ratios} | {wins}/{len(rows)} |"


def audit(here, folder, grids, dependencies, count, checksum, coverage, verify):
    def read(name):
        return json.loads((folder / f"{name}.json").read_bytes())

    crate = here.parent.name
    sources = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py",
               "inventory/pinned.mjs", *dependencies}
    sources.update(f"{crate}/{path}" for path in (
        "bench.rs", "bench.mjs", "game.mjs", "benchmark.py", "BUILD.bazel",
        "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
        "replay/src/main.rt", "replay/proofs/Lib.antt"))
    data, ref, model = read("timing"), read("reference"), read("model")
    check(data, tuple(LABELS), count, checksum, grids, sources, verify_files=verify)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Different Node executables")
    if (ref["rows"], ref["checksum"], model["mismatches"]) != (count, checksum, 0):
        raise ValueError("Unexpected case count, sum or mismatch")
    findings = coverage(ref, model)
    if folder.resolve() == here:
        build = read("build")
        if (build["kernel_sha256"] != data["source_sha256"][f"{crate}/src/lib.rt"]
                or build["replay_sha256"] != data["source_sha256"][f"{crate}/replay/src/main.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed program")
        text = (here / "REPORT.md").read_text(encoding="utf-8")
        verify_tables(data, LABELS, text)
        lines = text.splitlines()
        for row in [*comparison_rows(data), *findings]:
            if lines.count(row) != 1:
                raise ValueError(f"Missing or duplicated result {row}")
    return data


def run(here, grids, dependencies, count, checksum, coverage):
    parser = ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=here)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data = audit(here, args.directory, grids, dependencies, count, checksum, coverage, args.verify_sources)
    report(data, tuple(LABELS))
    print(f"PASS {here.parent.name} measurements and coverage")
