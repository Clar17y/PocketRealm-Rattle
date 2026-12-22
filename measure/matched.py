"""Balanced warm and fresh trials for numeric batch workers on Linux."""
from contextlib import ExitStack
import os
from pathlib import Path
import random
from statistics import median
import tempfile

from compare import Worker, digest

SEED = 20261222
BLOCKS, WARMUPS, ROUNDS, FRESH = 8, 12, 16, 12
FIELDS = ["startup_ns", "parse_ns", "first_ns", "wall_ns", "peak_kib"]


def order(engines, i):
    # A balanced Latin square. Four rotations balance position and adjacency.
    if len(engines) != 4:
        raise ValueError("Expected four engines")
    return [engines[(i + slot) % 4] for slot in (0, 1, 3, 2)]


def grids(folder, base, target, rows):
    """Renumber intact input/answer pairs and retain one trailing linefeed."""
    with (folder / f"{base}.in").open("rb") as a, (folder / f"{base}.expected").open("rb") as b:
        pairs = [(x.split(b"\t", 1)[1], y.split(b"\t", 1)[1]) for x, y in zip(a, b, strict=True)]
    if len(pairs) != rows:
        raise ValueError("Unexpected grid length")
    for name in ("ordered", "shuffled"):
        if name == "shuffled":
            random.Random(SEED).shuffle(pairs)
        directory = target / name
        directory.mkdir()
        with (directory / f"{base}.in").open("wb") as a, (directory / f"{base}.expected").open("wb") as b:
            for i, (x, y) in enumerate(pairs, 1):
                prefix = str(i).encode() + b"\t"
                a.write(prefix + x)
                b.write(prefix + y)


def measure(grid, base, commands, checksum, hashes):
    source = grid / f"{base}.in"
    if (digest(source), digest(grid / f"{base}.expected")) != hashes:
        raise ValueError(f"Unexpected input or expected file for {grid.name}")
    engines = list(commands)
    for name in engines:
        (grid / name).mkdir()
        (grid / name / source.name).symlink_to(source)

    def worker(name):
        cmd, output = commands[name]
        folder = grid / name
        (folder / output).unlink(missing_ok=True)
        return Worker(name, cmd, folder, checksum=checksum, output=output)

    warm, peaks, fresh = [], [], []
    for block in range(BLOCKS):
        with ExitStack() as stack:
            group = {}
            for name in order(engines, block):
                group[name] = stack.enter_context(worker(name))
                group[name].ready()
            for i in range(-WARMUPS, ROUNDS):
                sample = {e: group[e].run() for e in order(engines, i + block)}
                if i >= 0:
                    warm.append(sample)
            for process in group.values():
                process.finish(hashes[1])
            peaks.append({e: p.peak_kib for e, p in group.items()})
        print(grid.name, "matched warm group", block+1)

    for i in range(-1, FRESH):
        sample = {}
        for name in order(engines, i):
            with worker(name) as process:
                process.ready()
                first = process.run()
                process.finish(hashes[1])
                sample[name] = [process.startup_ns, process.parse_ns, first, process.wall_ns, process.peak_kib]
        if i >= 0:
            fresh.append(sample)
    for e in engines:
        print(grid.name, e, "median ms", median(batch[e] for batch in warm) / 1e6)
    return dict(input_sha256=hashes[0], expected_sha256=hashes[1], warm_ns=warm,
                warm_peak_kib=peaks, fresh=fresh)


def run(folder, base, commands, rows, checksum, hashes):
    cpu = max(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    if os.sched_getaffinity(0) != {cpu}:
        raise RuntimeError("Could not pin all workers to one CPU")
    data = dict(cpu=cpu, rows=rows, checksum=checksum, seed=SEED, blocks=BLOCKS, warmups=WARMUPS,
                rounds=ROUNDS, fresh_count=FRESH, fresh_columns=FIELDS,
                memory="VmHWM after DUMPED, before QUIT",
                binary_sha256={name: digest(cmd[0]) for name, (cmd, _) in commands.items()})
    with tempfile.TemporaryDirectory(dir=folder) as directory:
        target = Path(directory)
        grids(folder, base, target, rows)
        for name in ("ordered", "shuffled"):
            data[name] = measure(target / name, base, commands, checksum, hashes[name])
    return data
