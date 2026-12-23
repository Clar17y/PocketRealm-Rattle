"""Compare both checked native paths in the same four-way decision benchmark."""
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
    "ordered": ("34757506362bc781a7f9a4615a7d390128dd3542328e559a2198807fe268a1b9",
                "50313d3bbcd6782d942c8ccae5b47f92c75840d7350c70a3e477ff42df48246b"),
    "shuffled": ("af7d8469cb209b83f2bfd7f2b2d9d7121e5ce61d29805167e349594d93f29640",
                 "bd46523062fa1d265ef6b3faf7f4786be1f21d45157256db56cdfe21051ad343"),
}
SOURCES = {"measure/compare.py","measure/matched.py","inventory/pinned.mjs","threat/game.mjs",
           "measure/combat.mjs","accuracy/bench.mjs","accuracy/bench.rs","accuracy/game.mjs",
           "power/benchmark.py"}
for crate in ("power","accuracy","exploration"):
    SOURCES.update(crate+"/"+p for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
for crate in ("power","accuracy"):
    SOURCES.update(crate+"/replay/"+p for p in ("BUILD.bazel","src/main.rt","proofs/Lib.antt"))


def verified(crate):
    binary = ROOT / "bazel-bin" / crate / "replay/replay"
    subprocess.run(["cmp",binary,binary.with_suffix(".verdict")],check=True)
    if binary.with_suffix(".verdict.axioms").exists():
        raise RuntimeError(f"Unexpected axioms for {crate}")
    return binary


def benchmark():
    directory = ROOT / "ordered/power"
    with tempfile.TemporaryDirectory(dir=directory) as folder:
        rust = Path(folder) / "worker"
        flags = ["--edition=2021","-C","opt-level=3","-C","target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc",*flags,"accuracy/bench.rs","-o",rust],cwd=ROOT,check=True)
        rust_ns = time.perf_counter_ns()-start
        node = Path(shutil.which("node")).resolve()
        commands = {
            "game": ([node,ROOT / "accuracy/bench.mjs","game"],"hit.node.tsv"),
            "rust": ([rust],"hit.rust.tsv"),
            "native": ([verified("accuracy"),"bench"],"hit.rattle.tsv"),
            "rattle": ([verified("power"),"bench"],"hit.rattle.tsv"),
        }
        data = run(directory,"hit",commands,200000,932308358592981,GRIDS)
        data.update(node=subprocess.check_output([node,"--version"],text=True).strip(),
                    rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                    rust_flags=flags,rust_build_ns=rust_ns,
                    compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                    source_sha256={p:digest(ROOT/p) for p in sorted(SOURCES)})
        (directory / "timing.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":
    benchmark()
