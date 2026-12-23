"""Measure a complete phase against the previous step-based worker on the same grid."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from compare import digest
from matched import run

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]


def verified(crate):
    path = ROOT / "bazel-bin" / crate / "replay/replay"
    subprocess.run(["cmp", path, path.with_suffix(".verdict")], check=True)
    if path.with_suffix(".verdict.axioms").exists():
        raise ValueError(f"Unexpected axioms for {crate}")
    return path


def sources(previous, current, extra):
    files = {"measure/phase_benchmark.py", "measure/compare.py", "measure/matched.py",
             "inventory/pinned.mjs", f"{current}/benchmark.py", *extra}
    files.update(f"{previous}/{f}" for f in ("bench.mjs", "bench.rs", "game.mjs"))
    for crate in (previous, current):
        files.update(f"{crate}/{f}" for f in ("BUILD.bazel", "src/lib.rt", "specs/Lib.antt",
                     "proofs/Lib.antt", "replay/BUILD.bazel", "replay/src/main.rt", "replay/proofs/Lib.antt"))
    return files


def benchmark(previous, current, grid, rows, checksum, hashes, extra):
    folder = ROOT / "ordered" / current
    node = Path(shutil.which("node")).resolve()
    files = sources(previous, current, extra)
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        rust = Path(scratch) / "worker"
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *FLAGS, f"{previous}/bench.rs", "-o", rust], cwd=ROOT, check=True)
        build_ns = time.perf_counter_ns() - start
        shared = {
            "rust": ([rust], f"{grid}.rust.tsv"),
            "native": ([verified(previous), "bench"], f"{grid}.rattle.tsv"),
            "rattle": ([verified(current), "bench"], f"{grid}.rattle.tsv"),
        }
        metadata = dict(node=subprocess.check_output([node, "--version"], text=True).strip(),
                        rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                        rust_flags=FLAGS, rust_build_ns=build_ns,
                        compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                        source_sha256={p: digest(ROOT / p) for p in sorted(files)})
        # Four workers per panel keep positions and immediate neighbors balanced.
        for mode, name in (("game", "timing"), ("numeric", "numeric")):
            worker = ([node, ROOT / previous / "bench.mjs", mode], f"{grid}.node.tsv")
            data = run(folder, grid, {mode: worker, **shared}, rows, checksum, hashes)
            data.update(metadata)
            (folder / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")
