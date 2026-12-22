"""Measure one fixed sample with balanced execution order and checked outputs."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from compare import Worker, digest

DATA = ROOT / "ordered/raid"
ENGINES = ("game", "numeric", "rust", "rattle")
ROWS, SEED, SUM = 100_000, 20261222, 48_942_277_825
BLOCKS, WARM, ROUNDS, FRESH = 8, 8, 16, 12
GRIDS = {
    "ordered": ("5a49679d1ffeceab255d2efe93c2cf7991d7ea9b752aca516b61f5dc11a5b7c1",
                "81575c92cd2bd88c49fa83931836ceef1e3108d9b19f31167d1950c92c9e6c14"),
    "shuffled": ("687be84e01cde2681d8edc7f1fee00066b6603e57aec6dd959ed045c2e9b3cde",
                 "629ab98b9715195c74e2d71a430225684427d0e9ec891e46534d92eb85d6f79a"),
}
SOURCES = ("raid/bench.mjs", "raid/bench.rs", "raid/measure.py", "raid/game.mjs", "raid/bundle.mjs",
           "raid/src/lib.rt", "raid/specs/Lib.antt", "raid/replay/src/main.rt", "raid/replay/BUILD.bazel")


def prepare(scratch):
    selected = set(random.Random(SEED).sample(range(1_000_000), ROWS))
    with (DATA / "round.in").open("rb") as a, (DATA / "round.expected").open("rb") as b:
        pairs = [(x.split(b"\t", 1)[1], y.split(b"\t", 1)[1])
                 for i, (x, y) in enumerate(zip(a, b, strict=True)) if i in selected]
    if len(pairs) != ROWS or sum(sum(map(int, y.split())) for _, y in pairs) != SUM:
        raise ValueError("Unexpected sample size or sum")
    for name, expected in GRIDS.items():
        if name == "shuffled":
            random.Random(SEED).shuffle(pairs)
        folder = scratch / name
        folder.mkdir()
        source, answers = folder / "round.in", folder / "round.expected"
        with source.open("wb") as a, answers.open("wb") as b:
            for i, (x, y) in enumerate(pairs, 1):
                prefix = str(i).encode() + b"\t"
                a.write(prefix + x)
                b.write(prefix + y)
        if (digest(source), digest(answers)) != expected:
            raise ValueError(f"Wrong {name} input or answers")


def order(index):
    # Four-sequence Williams design balances positions and immediate neighbours.
    return [ENGINES[(i + index) % 4] for i in (0, 1, 3, 2)]


class RaidWorker(Worker):
    def __init__(self, name, command, folder):
        super().__init__(name, command, folder)
        suffix = "node" if name in ("game", "numeric") else name
        self.output = folder / f"round.{suffix}.tsv"
        self.output.unlink(missing_ok=True)

    def run(self):
        self.p.stdin.write(b"RUN\n")
        ns, check = self.receive("RESULT", 2)
        if ns <= 0 or check != SUM:
            raise ValueError(f"{self.engine}: invalid elapsed time or sum {ns} {check}")
        return ns


def measure(commands, grid):
    source_hash, expected = GRIDS[grid.name]
    warm, peaks, fresh = [], [], []
    for name in ENGINES:
        (grid / name).mkdir()
        (grid / name / "round.in").symlink_to(grid / "round.in")

    for block in range(BLOCKS):
        with ExitStack() as stack:
            workers = {}
            for name in order(block):
                workers[name] = stack.enter_context(RaidWorker(name, commands[name], grid / name))
                workers[name].ready()
            for i in range(-WARM, ROUNDS):
                group = {name: workers[name].run() for name in order(block + i)}
                if i >= 0:
                    warm.append(group)
            for worker in workers.values():
                worker.finish(expected)
            peaks.append({name: worker.peak_kib for name, worker in workers.items()})
        print(f"{grid.name} warm group {block+1}: matched")

    for index in range(-1, FRESH):
        launch = {}
        for name in order(index):
            with RaidWorker(name, commands[name], grid / name) as worker:
                worker.ready()
                first = worker.run()
                worker.finish(expected)
                launch[name] = [worker.startup_ns, worker.parse_ns, first, worker.wall_ns, worker.peak_kib]
        if index >= 0:
            fresh.append(launch)
    for name in ENGINES:
        print(grid.name, name, "warm median ms", statistics.median(r[name] for r in warm) / 1e6)
    return dict(input_sha256=source_hash, expected_sha256=expected, warm_ns=warm, peak_kib=peaks, fresh=fresh)


def main():
    if sys.platform != "linux" or Path.cwd() != ROOT:
        raise RuntimeError("Run scripts/benchmark-raid.sh on Linux")
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        scratch = Path(tmp)
        rust = scratch / "raid-rust"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *flags, "raid/bench.rs", "-o", rust], check=True)
        rust_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        rattle = ROOT / "bazel-bin/raid/replay/replay"
        commands = {"game": [node, ROOT / "raid/bench.mjs", "game"],
                    "numeric": [node, ROOT / "raid/bench.mjs", "numeric"],
                    "rust": [rust], "rattle": [rattle, "bench"]}
        prepare(scratch)
        cpu = max(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})
        if os.sched_getaffinity(0) != {cpu}:
            raise RuntimeError("Single-CPU affinity failed")
        data = dict(cpu=cpu, rows=ROWS, seed=SEED, checksum=SUM, blocks=BLOCKS, warmups=WARM,
                    rounds=ROUNDS, fresh_count=FRESH, rust_build_ns=rust_ns, rust_flags=flags,
                    node=subprocess.check_output([node, "--version"], text=True).strip(),
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    fresh_columns=["startup_ns", "parse_ns", "first_ns", "wall_ns", "peak_kib"],
                    memory="Worker VmHWM after DUMPED, before QUIT",
                    compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                    game_sha256=digest(DATA / "game.mjs"),
                    binary_sha256={e: digest(cmd[0]) for e, cmd in commands.items()},
                    source_sha256={name: digest(ROOT / name) for name in SOURCES})
        for name in GRIDS:
            data[name] = measure(commands, scratch / name)
            (DATA / "timing.json").write_text(json.dumps(data, indent=2) + "\n")
        print("PASS all checksums and files")


if __name__ == "__main__":
    main()
