"""Vary only the 128 colliding spell names on one row. Match whole-batch outputs."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "ordered/rotation"
sys.path.insert(0, str(ROOT / "measure"))
from benchmark import GRIDS
from compare import Worker, digest
from matched import BLOCKS, WARMUPS, ROUNDS, order

LENGTHS = ("1", "16", "64", "256")
CHECKSUM = 94585577480179


def shorten(row, length):
    fields = list(map(int, row.split()))
    if fields[0] != 7 or fields[15:18] != [64, 64, 256]:
        raise ValueError("Expected the boundary case at row seven")
    result = fields[:18]
    cursor = 18
    for i in range(128):
        r, n = fields[cursor:cursor + 2]
        name = fields[cursor + 2:cursor + 2 + n]
        if n != 256 or name != [88] * 255 + [33 if i % 2 else 45]:
            raise ValueError("Unexpected collision pattern")
        result.extend([r, length, *name[-length:], *fields[cursor + 2 + n:cursor + 9 + n]])
        cursor += 9 + n
    if cursor != len(fields):
        raise ValueError("Unexpected fields after the boundary case")
    return ("\t".join(map(str, result)) + "\n").encode("ascii")


def inputs(folder):
    source = DATA / "build.in"
    if (digest(source), digest(DATA / "build.expected")) != GRIDS["ordered"]:
        raise ValueError("Expected the original ordered grid")
    rows = source.read_bytes().splitlines(keepends=True)
    original = rows[6]
    hashes = {}
    for size in LENGTHS:
        path = folder / size / "build.in"
        path.parent.mkdir()
        rows[6] = shorten(original, int(size))
        path.write_bytes(b"".join(rows))
        hashes[size] = digest(path)
    if hashes["256"] != GRIDS["ordered"][0]:
        raise ValueError("Full-size reconstruction changed the grid")
    return hashes


def measure(folder, command, filename):
    samples = []
    for block in range(BLOCKS):
        with ExitStack() as stack:
            workers = {}
            for size in order(LENGTHS, block):
                directory = folder / size
                (directory / filename).unlink(missing_ok=True)
                worker = Worker(size, command, directory, output=filename, checksum=CHECKSUM)
                workers[size] = stack.enter_context(worker)
                worker.ready()
            for i in range(-WARMUPS, ROUNDS):
                row = {size: workers[size].run() for size in order(LENGTHS, i + block)}
                if i >= 0:
                    samples.append(row)
            for worker in workers.values():
                worker.finish(GRIDS["ordered"][1])
    return samples


def main():
    primary = json.loads((DATA / "timing.json").read_bytes())
    cpu = primary["cpu"]
    os.sched_setaffinity(0, {cpu})
    if os.sched_getaffinity(0) != {cpu}:
        raise RuntimeError("CPU affinity failed")
    binary = ROOT / "bazel-bin/rotation/replay/replay"
    with TemporaryDirectory(dir=DATA) as tmp:
        folder = Path(tmp)
        rust = folder / "worker"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        if primary["rust_flags"] != flags:
            raise ValueError("Unexpected Rust build configuration")
        subprocess.run(["rustc", *flags, "rotation/bench.rs", "-o", rust], check=True)
        node = Path(shutil.which("node")).resolve()
        commands = {
            "rattle": ([binary, "bench"], "build.rattle.tsv"),
            "numeric": ([node, HERE / "bench.mjs", "numeric"], "build.node.tsv"),
            "rust": ([rust], "build.rust.tsv"),
        }
        samples = {}
        data = dict(cpu=cpu, checksum=CHECKSUM, blocks=BLOCKS, warmups=WARMUPS, rounds=ROUNDS,
                    input_sha256=inputs(folder), expected_sha256=GRIDS["ordered"][1],
                    driver_sha256=digest(Path(__file__)), binary_sha256={}, warm_ns=samples)
        for name, (command, output) in commands.items():
            sha = digest(command[0])
            if sha != primary["binary_sha256"][name]:
                raise ValueError(f"Different {name} executable")
            data["binary_sha256"][name] = sha
            samples[name] = measure(folder, command, output)
            print(f"PASS {name} at all four lengths", flush=True)
        (DATA / "lengths.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
