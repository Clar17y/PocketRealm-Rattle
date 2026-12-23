"""Time pure conditional write projections on the recorded service tapes."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/bank"
sys.path.insert(0, str(ROOT / "measure"))
from compare import digest
from matched import run

HASHES = {
    "ordered": ("415c7280c0afbd3b282f25f174e9477962a56f7f78ff68393be72bcbd2ea71ed",
                "138e3a7e23b072502c7c7c704dbaa9eec0e3e1fa6a1bf48fc0e47d05bfd88b2d"),
    "shuffled": ("1fa6121a93dfcb06ea39665af1532d6ad43f82e8aa2b493581bb85c6dddde21d",
                 "5175d82f9d745d412bad49eeda3c8d97dad4610e106e48a358e07a664df9eef3"),
}


def main():
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        rust = Path(tmp) / "bank-rust"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *flags, "bank/bench.rs", "-o", rust], check=True)
        rust_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        binary = ROOT / "bazel-bin/bank/replay/replay"
        js = ROOT / "bank/bench.mjs"
        commands = {
            "game": ([node, js, "game"], "calls.node.tsv"),
            "numeric": ([node, js, "numeric"], "calls.node.tsv"),
            "rust": ([rust], "calls.rust.tsv"),
            "rattle": ([binary, "bench"], "calls.rattle.tsv"),
        }
        data = run(DATA, "calls", commands, 313584, 4409211101647, HASHES)
        source_files = [
            "bank/bench.mjs", "bank/bench.rs", "bank/game.mjs", "bank/benchmark.py",
            "bank/replay/BUILD.bazel", "bank/replay/proofs/Lib.antt", "bank/replay/src/main.rt",
            "measure/compare.py", "measure/matched.py", "inventory/pinned.mjs",
        ]
        for package in ("", "regen/", "bank/"):
            source_files.extend(package + p for p in ("src/lib.rt", "proofs/Lib.antt", "specs/Lib.antt", "BUILD.bazel"))
        data.update(node=subprocess.check_output([node, "--version"], text=True).strip(),
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    rust_flags=flags, rust_build_ns=rust_ns,
                    compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                    source_sha256={p: digest(ROOT / p) for p in source_files})
        (DATA / "timing.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
