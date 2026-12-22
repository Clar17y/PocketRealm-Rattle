"""Linux regeneration benchmark. Run with scripts/benchmark-regeneration.sh."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

from compare import ROOT, ROWS, SEED, Worker, digest, shuffled

sys.path.insert(0, str(ROOT))
from regen.controls import BAZEL, stage, replace

ENGINES = ("node", "numeric", "rust", "rattle", "alternative")
WARMUPS, ROUNDS, BLOCKS, FRESH = 20, 20, 10, 20
CHECKSUM = 23_820_629_378_646
RUST_FLAGS = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
GRIDS = {
    "ordered": ("a96fdf891b3c2bfc21e93cef87016928b610e6e1a4cebeeea95a20a941cd0f7e",
                "dd69749a585d516a21a5bfd1d4be1bc6b03c5e1bed20a01aa067193daffec3fd"),
    "shuffled": ("44f844b86aebb5e4e331826d0a2cce1dbf60991647ec26ec134537ab00d35301",
                 "4897ed840d0cede17649c05e0d7e89c1f961bef4c8774e897a0f69d22145bc00"),
}


def order(index):
    # Williams design for five engines. In ten sequences every engine takes
    # every position twice, with each ordered pair of neighbours equally often.
    seq = [ENGINES[(index + i) % 5] for i in (0, 1, 4, 2, 3)]
    return seq if index % 10 < 5 else seq[::-1]


def build(scratch):
    alt = stage(scratch, "alternative")
    shutil.copytree(ROOT / "regen/bench", alt / "bench")
    rule = alt / "bench/BUILD.bazel"
    rule.write_text(replace(rule.read_text(), "//regen:regen", f"//{alt}:regen"))
    commands, times = {}, {}
    for name, package in [("rattle", Path("regen")), ("alternative", alt)]:
        start = time.perf_counter_ns()
        subprocess.run([*BAZEL, "build", f"--profile=ordered/{name}.profile.gz",
                        f"//{package}/bench:bench"], check=True)
        times[name] = time.perf_counter_ns() - start
        binary = ROOT / "bazel-bin" / package / "bench/bench"
        subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
        commands[name] = [binary]

    rust = scratch / "regen-rust"
    start = time.perf_counter_ns()
    subprocess.run(["rustc", *RUST_FLAGS, "measure/regen-rust.rs", "-o", rust], check=True)
    times["rust"] = time.perf_counter_ns() - start
    commands["rust"] = [rust]
    commands["node"] = [Path(shutil.which("node")).resolve(), ROOT / "measure/regen-node.mjs", ROOT / "game"]
    commands["numeric"] = [*commands["node"], "--numeric"]
    return commands, times


def measure(commands, grid, scratch):
    hashes = digest(grid / "inputs.tsv"), digest(grid / "expected.tsv")
    if hashes != GRIDS[grid.name]:
        raise ValueError(f"Invalid reference data for {grid.name}")
    directories = {}
    for name in ENGINES:
        directory = scratch / f"{grid.name}-{name}"
        directory.mkdir()
        (directory / "inputs.tsv").symlink_to(grid / "inputs.tsv")
        directories[name] = directory

    def worker(name):
        engine = {"numeric": "node", "alternative": "rattle"}.get(name, name)
        output = f"regen.{engine}.tsv"
        # A failed or omitted dump cannot be masked by an earlier worker.
        (directories[name] / output).unlink(missing_ok=True)
        return Worker(name, commands[name], directories[name], output=output, checksum=CHECKSUM)

    batches, peaks, fresh = [], [], []
    for block in range(BLOCKS):
        with ExitStack() as stack:
            workers = {}
            for name in order(block):
                workers[name] = stack.enter_context(worker(name))
                workers[name].ready()
            for i in range(-WARMUPS, ROUNDS):
                times = {name: workers[name].run() for name in order(block+i)}
                if i >= 0:
                    batches.append(times)
            for proc in workers.values():
                proc.finish(hashes[1])
            peaks.append({name: proc.peak_kib for name, proc in workers.items()})
        print(grid.name, "warm block", block+1, "matched")

    # Each end-to-end measurement uses an independent launch on a warm filesystem.
    for index in range(-1, FRESH):
        launch = {}
        for name in order(index):
            with worker(name) as proc:
                proc.ready()
                first = proc.run()
                proc.finish(hashes[1])
                launch[name] = [proc.startup_ns, proc.parse_ns, first, proc.wall_ns, proc.peak_kib]
        if index >= 0:
            fresh.append(launch)
    print(grid.name, "fresh launches matched")
    for name in ENGINES:
        print(name, "warm median ms", statistics.median(x[name] for x in batches) / 1e6)
    return dict(input_sha256=hashes[0], expected_sha256=hashes[1], warm_ns=batches,
                warm_peak_kib=peaks, fresh=fresh)


def main():
    if platform.system() != "Linux" or Path.cwd() != ROOT:
        raise RuntimeError("Run scripts/benchmark-regeneration.sh on a Linux filesystem")
    original = ROOT / "ordered"
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        scratch = Path(tmp)
        commands, builds = build(scratch)
        other = scratch / "shuffled"
        shuffled(original, other, "inputs.tsv", "expected.tsv")
        cpu = max(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})
        if os.sched_getaffinity(0) != {cpu}:
            raise RuntimeError("Failed to pin benchmark")
        report = dict(
            cpu=cpu, rows=ROWS, seed=SEED, checksum=CHECKSUM, blocks=BLOCKS,
            warmups=WARMUPS, rounds=ROUNDS, fresh_count=FRESH,
            fresh_columns=["startup_ns", "parse_ns", "first_ns", "wall_ns", "peak_kib"],
            memory="Worker VmHWM after DUMPED, before QUIT",
            node=subprocess.check_output(["node", "--version"], text=True).strip(),
            rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
            rust_flags=RUST_FLAGS, build_wall_ns=builds,
            compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
            binary_sha256={name: digest(cmd[0]) for name, cmd in commands.items()},
            source_sha256={path: digest(ROOT / path) for path in [
                "measure/regen-node.mjs", "measure/regen-rust.rs", "measure/regeneration.py",
                "measure/compare.py", "regen/bench/src/main.rt", "regen/bench/BUILD.bazel",
                "regen/alternative.rt", "regen/src/lib.rt", "regen/specs/Lib.antt", "src/lib.rt"]},
        )
        for grid in (original, other):
            report[grid.name] = measure(commands, grid, scratch)
            (original / "regeneration.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS - all checksums and full-file digests matched both grid orders.")


if __name__ == "__main__":
    main()
