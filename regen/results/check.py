"""Audit complete, balanced samples and reproduce the regeneration tables."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median, quantiles

ENGINES = ("node", "numeric", "rust", "rattle", "alternative")
FIELDS = ["startup_ns", "parse_ns", "first_ns", "wall_ns", "peak_kib"]
SOURCES = {
    "measure/regen-node.mjs", "measure/regen-rust.rs", "measure/regeneration.py",
    "measure/compare.py", "regen/bench/src/main.rt", "regen/bench/BUILD.bazel",
    "regen/alternative.rt", "regen/src/lib.rt", "regen/specs/Lib.antt", "src/lib.rt",
}
GRIDS = {
    "ordered": ("a96fdf891b3c2bfc21e93cef87016928b610e6e1a4cebeeea95a20a941cd0f7e",
                "dd69749a585d516a21a5bfd1d4be1bc6b03c5e1bed20a01aa067193daffec3fd"),
    "shuffled": ("44f844b86aebb5e4e331826d0a2cce1dbf60991647ec26ec134537ab00d35301",
                 "4897ed840d0cede17649c05e0d7e89c1f961bef4c8774e897a0f69d22145bc00"),
}


def validate(rows, n, *, fresh=False):
    if len(rows) != n:
        raise ValueError(f"Expected {n} samples, got {len(rows)}")
    for row in rows:
        if set(row) != set(ENGINES):
            raise ValueError("Incomplete engine group")
        for value in row.values():
            fields = value if fresh else [value]
            size = len(FIELDS) if fresh else 1
            if len(fields) != size or any(type(x) is not int or x <= 0 for x in fields):
                raise ValueError(f"Invalid sample {fields}")
            if fresh and sum(fields[:3]) > fields[3]:
                raise ValueError("Fresh worker phases exceed wall time")
    # Dictionaries in the raw file preserve the actual run order.
    adjacent = Counter((a, b) for row in rows for a, b in zip(row, list(row)[1:]))
    if len(adjacent) != 20 or set(adjacent.values()) != {n // 5}:
        raise ValueError("Unbalanced adjacent engine pairs")
    for column in zip(*rows, strict=True):
        if set(Counter(column).values()) != {n // 5}:
            raise ValueError("Unbalanced engine positions")


def check(data, *, verify_files=False):
    for key, wanted in dict(rows=1_000_000, seed=20261222, checksum=23_820_629_378_646,
                            blocks=10, warmups=20, rounds=20, fresh_count=20, fresh_columns=FIELDS).items():
        if data[key] != wanted:
            raise ValueError(f"Unexpected {key}")
    sources = data["source_sha256"]
    if not isinstance(sources, dict) or set(sources) != SOURCES:
        raise ValueError("Incomplete or unexpected source set")
    binaries = data["binary_sha256"]
    if set(binaries) != set(ENGINES) or binaries["node"] != binaries["numeric"]:
        raise ValueError("Missing or inconsistent executable checksum")
    for digest in [data["compiler_sha256"], *binaries.values(), *sources.values()]:
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Malformed checksum")
    if verify_files:
        root = Path(__file__).resolve().parents[2]
        for filename, expected in sources.items():
            path = (root / filename).resolve()
            if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Measurement source differs from recorded run for {filename}")
    for name, hashes in GRIDS.items():
        grid = data[name]
        if (grid["input_sha256"], grid["expected_sha256"]) != hashes:
            raise ValueError(f"Incorrect {name} grid")
        if len(grid["warm_ns"]) != data["blocks"] * data["rounds"]:
            raise ValueError("Wrong number of warm runs")
        for block in range(data["blocks"]):
            start = block * data["rounds"]
            validate(grid["warm_ns"][start:start+data["rounds"]], data["rounds"])
        validate(grid["warm_peak_kib"], data["blocks"])
        validate(grid["fresh"], data["fresh_count"], fresh=True)


def describe(label, rows, divisor=1e6):
    medians = {}
    for engine in ENGINES:
        values = [row[engine] / divisor for row in rows]
        mid = medians[engine] = median(values)
        lo, _, hi = quantiles(values, n=4, method="inclusive")
        print(f"{label:12s} {engine:12s} {mid:9.3f} ({lo:.3f} to {hi:.3f})")
    print(f"  Node / Rattle {medians['node']/medians['rattle']:.3f}x, "
          f"Rattle / Rust {medians['rattle']/medians['rust']:.3f}x, "
          f"Node to Rattle reduction {1-medians['rattle']/medians['node']:.2%}")
    return medians


def report(data):
    print("Median (inclusive quartiles), ms per million rows or MiB")
    for name in GRIDS:
        print(f"\n{name}")
        grid = data[name]
        rows = grid["warm_ns"]
        medians = describe("warm", rows)
        print("  Million rows/s:", ", ".join(f"{e} {1000/m:.2f}" for e, m in medians.items()))
        for other in ("node", "numeric", "rust", "alternative"):
            ratios = []
            for i in range(0, len(rows), data["rounds"]):
                block = rows[i:i+data["rounds"]]
                ratios.append(median(x[other] for x in block) / median(x["rattle"] for x in block))
            faster = sum(x["rattle"] < x[other] for x in rows)
            print(f"  {other}/rattle median ratios across blocks {min(ratios):.3f} to {max(ratios):.3f}, "
                  f"Rattle faster in {faster}/{len(rows)}")
        describe("warm peak", grid["warm_peak_kib"], 1024)
        for i, field in enumerate(FIELDS):
            values = [{e: row[e][i] for e in ENGINES} for row in grid["fresh"]]
            describe(field, values, 1024 if field == "peak_kib" else 1e6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=Path(__file__).with_name("samples.json"))
    parser.add_argument("--verify-sources", action="store_true", help="Compare local sources with recorded hashes")
    args = parser.parse_args()
    data = json.loads(args.source.read_text(encoding="utf-8"))
    check(data, verify_files=args.verify_sources)
    report(data)
