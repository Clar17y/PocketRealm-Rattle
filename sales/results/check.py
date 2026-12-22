"""Validate the saved sale measurements and recalculate the published cells."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from statistics import median, quantiles
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report

SOURCES = {
    "sales/BUILD.bazel", "sales/src/lib.rt", "sales/specs/Lib.antt", "sales/proofs/Lib.antt",
    "sales/replay/BUILD.bazel", "sales/replay/proofs/Lib.antt", "sales/replay/src/main.rt",
    "sales/variants.py", "sales/bench.rs", "sales/bench.mjs", "sales/game.mjs", "sales/benchmark.py",
    "inventory/pinned.mjs", "measure/compare.py", "measure/matched.py",
}
GRIDS = {
    "ordered": ("8ae937a44b9600e45350cdf86874da2d6d5ce98f5273b335ce3f8f6eaa16690f",
                "15aa3cc47de2399e64ebdd8b821d21c09e655f4f35e843f7308270cc8221fb24"),
    "shuffled": ("06ecc2e5b00d397a3cb9ad8cdd6159ad666ec88ad046509953615ab9e1379a98",
                 "75f9bc134c5ead7d734716db6a5ac8b4fdd215ab24dc5a78e178d4bea321817a"),
}
PANELS = {"prices": ("game", "numeric", "rust", "rattle"),
          "variants": ("alternate", "numeric", "rust", "rattle")}
LABELS = {"game": "Pinned quote on Node", "numeric": "Numeric Node", "rust": "Rust",
          "rattle": "Rattle", "alternate": "Rattle alternative"}


def validate(data, verify_files):
    for name, engines in PANELS.items():
        trial = data[name]
        if trial["panel"] != name:
            raise ValueError("Unexpected panel")
        check(trial, engines, 181926, 4522060926268905, GRIDS, SOURCES, verify_files=verify_files)
    first, second = data["prices"], data["variants"]
    for key in ("source_sha256", "compiler_sha256", "cpu", "node", "rustc", "rust_flags", "alternate_sha256"):
        if first[key] != second[key]:
            raise ValueError(f"Unmatched {key}")
    for key in ("numeric", "rust", "rattle"):
        if first["binary_sha256"][key] != second["binary_sha256"][key]:
            raise ValueError(f"Unmatched binary for {key}")
    if first["binary_sha256"]["game"] != first["binary_sha256"]["numeric"]:
        raise ValueError("Node versions differ between controls")
    if not re.fullmatch("[0-9a-f]{64}", second["alternate_sha256"]):
        raise ValueError("Invalid alternative digest")
    if verify_files:
        sys.path.insert(0, str(HERE.parent))
        from variants import stage
        with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=HERE.parents[1]) as tmp:
            package = stage(Path(tmp), "equivalent")
            source = (HERE.parents[1] / package / "src/lib.rt").read_text(encoding="utf-8")
        if hashlib.sha256(source.encode()).hexdigest() != second["alternate_sha256"]:
            raise ValueError("Generated alternative changed")


def cells(data):
    for label, engines in PANELS.items():
        for e in engines:
            values = [label, LABELS[e]]
            for g in GRIDS:
                lo, middle, hi = quantiles([row[e]/1e6 for row in data[label][g]["warm_ns"]], method="inclusive")
                values.append(f"{middle:.3f} ({lo:.3f}–{hi:.3f})")
            yield "| " + " | ".join(values) + " |"
    for g in GRIDS:
        for e in PANELS["prices"]:
            cols = zip(*(row[e] for row in data["prices"][g]["fresh"]), strict=True)
            startup, parse, first, total, peak = map(median, cols)
            values = [g, LABELS[e], *(f"{v/1e6:.3f}" for v in (startup, parse, first, total)), f"{peak/1024:.2f}"]
            yield "| " + " | ".join(values) + " |"


def check_claims(data, text):
    grid = data["variants"]
    for name, stated_wins, stated_percent in [("ordered", 100, 6), ("shuffled", 127, 24)]:
        rows = grid[name]["warm_ns"]
        wins = sum(r["alternate"] < r["rattle"] for r in rows)
        saved = 1 - median(r["alternate"] for r in rows) / median(r["rattle"] for r in rows)
        if (wins, round(100 * saved)) != (stated_wins, stated_percent):
            raise ValueError(f"Variant comparison differs for {name}")
        if f"{wins} of 128 {name}" not in text or f"{stated_percent}% {name}" not in text:
            raise ValueError(f"Variant figures missing from report for {name}")

    build = json.loads((HERE / "build.json").read_text())
    if (build["compiler_sha256"] != grid["compiler_sha256"]
            or build["candidate_sha256"] != grid["source_sha256"]["sales/src/lib.rt"]):
        raise ValueError("Build record does not match the measured kernel")
    expected = [f"{build[phase]['wall_s']:.2f} s" for phase in ("source_check", "tests", "o3_link")]
    expected.extend([f"{build['source_check']['process_peak_kib']:,} KiB", f"{grid['rust_build_ns']/1e9:.3f} s",
                     f"{round(build['worker_wall_s']/60)} min"])
    actions = build["bazel_action_us"]
    for key in ("contracts of //sales:sales", "theorem of //sales:sales",
                "theorem of //sales/replay:replay", "verdict of //sales/replay:replay"):
        expected.append(f"{actions['Checking the ' + key]/1e6:.3f} s")
    for figure in expected:
        if figure not in text:
            raise ValueError(f"Missing build figure: {figure}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data = {n: json.loads((args.directory / f"{n}.json").read_text()) for n in PANELS}
    validate(data, args.verify_sources)
    for name, engines in PANELS.items():
        print(name)
        report(data[name], engines)
    if args.directory == HERE:
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        check_claims(data, text)
        table = text.splitlines()
        for row in cells(data):
            if table.count(row) != 1:
                raise ValueError(f"Missing or incorrect result row: {row}")
        print("PASS published timing rows, variant comparisons and build figures")
