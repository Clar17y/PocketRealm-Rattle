"""Run a four-way benchmark with the original Node module, numeric Node, Rust and Rattle."""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import time

from compare import digest
from matched import run

ROOT = Path(__file__).resolve().parents[1]


def benchmark(crate, grid, rows, checksum, hashes, inputs):
    data_dir = ROOT / "ordered" / crate
    binary = ROOT / "bazel-bin" / crate / "replay/replay"
    subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
    if binary.with_suffix(".verdict.axioms").exists():
        raise RuntimeError(f"Unexpected axioms for {crate}")
    with tempfile.TemporaryDirectory(dir=data_dir) as tmp:
        rust = Path(tmp) / "worker"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *flags, f"{crate}/bench.rs", "-o", rust], check=True)
        rust_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        worker = ROOT / crate / "bench.mjs"
        commands = {
            "game": ([node, worker, "game"], f"{grid}.node.tsv"),
            "numeric": ([node, worker, "numeric"], f"{grid}.node.tsv"),
            "rust": ([rust], f"{grid}.rust.tsv"),
            "rattle": ([binary, "bench"], f"{grid}.rattle.tsv"),
        }
        data = run(data_dir, grid, commands, rows, checksum, hashes)
        files = [f"{crate}/{path}" for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
                 "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt",
                 "replay/BUILD.bazel", "replay/src/main.rt", "replay/proofs/Lib.antt")]
        files.extend(("measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", *inputs))
        data.update(node=subprocess.check_output([node, "--version"], text=True).strip(),
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    rust_flags=flags, rust_build_ns=rust_ns,
                    compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                    source_sha256={p: digest(ROOT / p) for p in files})
        (data_dir / "timing.json").write_text(json.dumps(data, indent=2) + "\n")
