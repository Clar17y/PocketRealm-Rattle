"""Audit saved measurements independently of benchmark execution."""
from collections import Counter
import hashlib
from pathlib import Path
import re
from statistics import median, quantiles

FIELDS = ["startup_ns", "parse_ns", "first_ns", "wall_ns", "peak_kib"]


def validate(rows, engines, count, *, fresh=False):
    if len(rows) != count:
        raise ValueError("Incorrect number of samples")
    for group in rows:
        if set(group) != set(engines):
            raise ValueError("Missing or unexpected engine")
        for item in group.values():
            values = item if fresh else [item]
            if len(values) != (5 if fresh else 1) or any(type(x) is not int or x <= 0 for x in values):
                raise ValueError("Invalid sample")
            if fresh and sum(values[:3]) > values[3]:
                raise ValueError("Worker phases exceed end-to-end time")
    for position in zip(*rows, strict=True):
        if set(Counter(position).values()) != {count // len(engines)}:
            raise ValueError("Unbalanced positions")
    pairs = Counter((a, b) for group in rows for a, b in zip(group, list(group)[1:]))
    if len(pairs) != 12 or set(pairs.values()) != {count // 4}:
        raise ValueError("Unbalanced immediate neighbours")


def check(data, engines, rows, checksum, grids, sources, *, verify_files=False):
    for key, wanted in dict(seed=20261222, rows=rows, checksum=checksum, fresh_columns=FIELDS,
                            blocks=8, warmups=12, rounds=16, fresh_count=12, node="v24.24.0").items():
        if data[key] != wanted:
            raise ValueError(f"Unexpected {key}")
    binaries = data["binary_sha256"]
    files = data["source_sha256"]
    if set(binaries) != set(engines) or set(files) != sources:
        raise ValueError("Incomplete source or executable manifest")
    for digest in [*binaries.values(), *files.values(), data["compiler_sha256"]]:
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Malformed hash")
    if verify_files:
        root = Path(__file__).resolve().parents[1]
        for filename, expected in files.items():
            if hashlib.sha256((root / filename).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Source differs from recorded run: {filename}")
    for name, hashes in grids.items():
        grid = data[name]
        if (grid["input_sha256"], grid["expected_sha256"]) != hashes:
            raise ValueError(f"Unexpected {name} data")
        if len(grid["warm_ns"]) != 128:
            raise ValueError(f"Wrong number of warm samples for {name}")
        for i in range(0, 128, 16):
            validate(grid["warm_ns"][i:i+16], engines, 16)
        validate(grid["warm_peak_kib"], engines, 8)
        validate(grid["fresh"], engines, 12, fresh=True)


def describe(values):
    q1, mid, q3 = quantiles(values, n=4, method="inclusive")
    return f"{mid:.3f} ({q1:.3f} to {q3:.3f})"


def report(data, engines):
    for name in ("ordered", "shuffled"):
        grid = data[name]
        print(name, "median (middle 50%) per batch in ms or MiB")
        for engine in engines:
            print(engine, "warm", describe([r[engine] / 1e6 for r in grid["warm_ns"]]))
            print(engine, "warm peak", describe([r[engine] / 1024 for r in grid["warm_peak_kib"]]))
            for i, field in enumerate(FIELDS):
                print(engine, field, describe([r[engine][i] / (1024 if i == 4 else 1e6) for r in grid["fresh"]]))
        base = [r[engines[-1]] for r in grid["warm_ns"]]
        for engine in engines[:-1]:
            other = [r[engine] for r in grid["warm_ns"]]
            ratios = [median(other[i:i+16]) / median(base[i:i+16]) for i in range(0, 128, 16)]
            print(f"{engine}/{engines[-1]} {median(other)/median(base):.3f}x, "
                  f"group range {min(ratios):.3f} to {max(ratios):.3f}, "
                  f"{engines[-1]} faster {sum(a < b for a, b in zip(base, other, strict=True))}/128")
