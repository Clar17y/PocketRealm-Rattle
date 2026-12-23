"""Recompute the raid comparison and reject damaged or unbalanced samples."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median, quantiles

ENGINES = ("game", "numeric", "rust", "rattle")
SOURCES = {"raid/bench.mjs", "raid/bench.rs", "raid/measure.py", "raid/game.mjs", "raid/bundle.mjs",
           "raid/src/lib.rt", "raid/specs/Lib.antt", "raid/replay/src/main.rt", "raid/replay/BUILD.bazel"}
GRIDS = {
    "ordered": ("5a49679d1ffeceab255d2efe93c2cf7991d7ea9b752aca516b61f5dc11a5b7c1",
                "81575c92cd2bd88c49fa83931836ceef1e3108d9b19f31167d1950c92c9e6c14"),
    "shuffled": ("687be84e01cde2681d8edc7f1fee00066b6603e57aec6dd959ed045c2e9b3cde",
                 "629ab98b9715195c74e2d71a430225684427d0e9ec891e46534d92eb85d6f79a"),
}
FIELDS = ["startup_ns", "parse_ns", "first_ns", "wall_ns", "peak_kib"]


def validate(rows, count, fresh=False):
    if len(rows) != count:
        raise ValueError("Wrong observation count")
    for group in rows:
        if set(group) != set(ENGINES):
            raise ValueError("Invalid engine group")
        for datum in group.values():
            values = datum if fresh else [datum]
            if len(values) != (5 if fresh else 1) or any(type(x) is not int or x <= 0 for x in values):
                raise ValueError("Invalid observation")
            if fresh and sum(values[:3]) > values[3]:
                raise ValueError("Inconsistent phase times")
    for position in zip(*rows, strict=True):
        if set(Counter(position).values()) != {count // 4}:
            raise ValueError("Unbalanced order")
    adjacent = Counter((a, b) for row in rows for a, b in zip(row, list(row)[1:]))
    if len(adjacent) != 12 or set(adjacent.values()) != {count // 4}:
        raise ValueError("Unbalanced neighbours")


def check(data, *, verify_files=False):
    for key, expected in dict(rows=100000, checksum=48_942_277_825, seed=20261222, blocks=8, warmups=8,
                              rounds=16, fresh_count=12, fresh_columns=FIELDS, node="v24.24.0").items():
        if data[key] != expected:
            raise ValueError(f"Unexpected {key}")
    sources = data["source_sha256"]
    if not isinstance(sources, dict) or set(sources) != SOURCES:
        raise ValueError("Incomplete or unexpected source set")
    binaries = data["binary_sha256"]
    if set(binaries) != set(ENGINES) or binaries["game"] != binaries["numeric"]:
        raise ValueError("Missing executable or unmatched Node runtimes")
    for digest in [data["compiler_sha256"], *binaries.values(), *sources.values()]:
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Malformed checksum")
    if verify_files:
        root = Path(__file__).resolve().parents[2]
        for filename, expected in sources.items():
            path = (root / filename).resolve()
            if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Measurement source differs from recorded run for {filename}")
    if data["game_sha256"] != "083c87ed54f5c608d15359d9c3ec8a0e1e8f7681875c80e5817a3d024b5e2cba":
        raise ValueError("Unexpected reference bundle")
    for name, hashes in GRIDS.items():
        grid = data[name]
        if (grid["input_sha256"], grid["expected_sha256"]) != hashes:
            raise ValueError("Wrong input or expected answers")
        if len(grid["warm_ns"]) != 128:
            raise ValueError("Incorrect warm series")
        for i in range(0, 128, 16):
            validate(grid["warm_ns"][i:i+16], 16)
        validate(grid["peak_kib"], 8)
        validate(grid["fresh"], 12, fresh=True)


def show(field, groups, memory=False):
    divisor = 1024 if memory else 1e6
    times = {}
    for e in ENGINES:
        values = [g[e] / divisor for g in groups]
        q1, _, q3 = quantiles(values, n=4, method="inclusive")
        times[e] = median(values)
        print(f"{field:12s} {e:9s} {times[e]:8.3f} ({q1:.3f} to {q3:.3f})")
    return times


def report(data):
    print("100,000 rounds. Median (middle 50%) in ms or MiB.")
    for name in GRIDS:
        print("\n" + name)
        grid = data[name]
        rows = grid["warm_ns"]
        warm = show("warm", rows)
        print("Million rounds/s:", {e: round(100/m, 2) for e, m in warm.items()})
        for other in ("numeric", "rust"):
            ratios = []
            for i in range(0, 128, 16):
                block = rows[i:i+16]
                ratios.append(median(x[other] for x in block) / median(x["rattle"] for x in block))
            wins = sum(x["rattle"] < x[other] for x in rows)
            print(f"{other}/Rattle {warm[other]/warm['rattle']:.3f}x "
                  f"(group range {min(ratios):.3f} to {max(ratios):.3f}), Rattle faster {wins}/128")
        show("warm peak", grid["peak_kib"], True)
        for i, field in enumerate(FIELDS):
            show(field, [{e: row[e][i] for e in ENGINES} for row in grid["fresh"]], i == 4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=Path(__file__).with_name("samples.json"))
    parser.add_argument("--verify-sources", action="store_true", help="Compare local sources with recorded hashes")
    args = parser.parse_args()
    data = json.loads(args.source.read_text(encoding="utf-8"))
    check(data, verify_files=args.verify_sources)
    report(data)
