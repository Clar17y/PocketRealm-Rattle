"""Compare the checked step and full traversal across the original four-way benchmark."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from compare import digest
from matched import run

GRIDS = {
    "ordered": ("cc9cd12a160ac7f6ab89f51d0dc2ffe712c0826926b2c59a81d13121a1989ece",
                "5e6f76581a5d68b7467847bf7525ff5b32337e57f67a4e72eec7a047ea8da1b3"),
    "shuffled": ("462fe315c6269c68c62dc1f811fe8f3616a75866284e3c05b5d050c297b6f568",
                 "c308e6a56f23150a3411e4806ae4d4e71683014b5269e6b31624282a5fd0ace7"),
}
SOURCES = {"measure/compare.py","measure/matched.py","inventory/pinned.mjs","exploration/bench.mjs",
           "exploration/bench.rs","exploration/game.mjs","traversal/benchmark.py","traversal/proofs/Invariants.antt"}
for crate in ("exploration","traversal"):
    SOURCES.update(crate+"/"+p for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt",
                                       "replay/BUILD.bazel","replay/src/main.rt","replay/proofs/Lib.antt"))


def verified(crate):
    binary = ROOT / "bazel-bin" / crate / "replay/replay"
    subprocess.run(["cmp",binary,binary.with_suffix(".verdict")],check=True)
    if binary.with_suffix(".verdict.axioms").exists():
        raise RuntimeError(f"Unexpected axioms for {crate}")
    return binary


def benchmark():
    directory = ROOT / "ordered/traversal"
    with tempfile.TemporaryDirectory(dir=directory) as folder:
        rust = Path(folder) / "worker"
        flags = ["--edition=2021","-C","opt-level=3","-C","target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc",*flags,"exploration/bench.rs","-o",rust],cwd=ROOT,check=True)
        rust_ns = time.perf_counter_ns()-start
        node = Path(shutil.which("node")).resolve()
        commands = {
            "game": ([node,ROOT / "exploration/bench.mjs","game"],"tours.node.tsv"),
            "rust": ([rust],"tours.rust.tsv"),
            "native": ([verified("exploration"),"bench"],"tours.rattle.tsv"),
            "rattle": ([verified("traversal"),"bench"],"tours.rattle.tsv"),
        }
        data = run(directory,"tours",commands,4096,1307279,GRIDS)
        data.update(node=subprocess.check_output([node,"--version"],text=True).strip(),
                    rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                    rust_flags=flags,rust_build_ns=rust_ns,
                    compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                    source_sha256={p:digest(ROOT/p) for p in sorted(SOURCES)})
        (directory / "timing.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":
    benchmark()
