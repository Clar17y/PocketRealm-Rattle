"""Compare numeric grants with the pinned calculator, then vary the search in both native languages."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import time

from alternate import ROOT, stage

sys.path.insert(0, str(ROOT / "measure"))
from compare import digest
from matched import run
from mutations import BAZEL

DATA = ROOT / "ordered/progression"
HASHES = {
    "ordered": ("21405422799d3013ff988d27a9106d9de48b35e845a0570b104a1e5bf6d12228",
                "a760aac28b527a1f926b090bac4737ef1b59a0359f036a5a3993cba38f188360"),
    "shuffled": ("9c1252fad227b57868c53c301d6c4fb9553853b5043c19aa3d3021c3bb755192",
                 "7bae5d24636217b4a08b7e402eb4e7534fbdec2bec6b692a1efb98613c2246d6"),
}
SOURCES = ["progression/" + file for file in (
    "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "proofs/Invariants.antt",
    "replay/BUILD.bazel", "replay/proofs/Lib.antt", "replay/src/main.rt", "binary/lookup.rt",
    "binary/Invariants.antt", "alternate.py", "bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
)] + ["inventory/pinned.mjs", "measure/compare.py", "measure/matched.py", "measure/mutations.py"]


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        alt = stage(Path(tmp))
        packages = [Path("progression"), alt]
        subprocess.run([*BAZEL, "build", *(f"//{p}/replay:replay" for p in packages)], check=True)
        linear, binary = [ROOT / "bazel-bin" / p / "replay/replay" for p in packages]
        for executable in (linear, binary):
            subprocess.run(["cmp", executable, executable.with_suffix(".verdict")], check=True)
            if executable.with_suffix(".verdict.axioms").exists():
                raise RuntimeError("Unexpected axioms")
        rust = Path(tmp) / "xp-rust"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *flags, "progression/bench.rs", "-o", rust], check=True)
        rust_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        js = ROOT / "progression/bench.mjs"
        common = dict(node=subprocess.check_output([node, "--version"], text=True).strip(),
                      rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                      rust_build_ns=rust_ns, rust_flags=flags,
                      compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                      alternate_sha256=digest(ROOT / alt / "src/lib.rt"),
                      source_sha256={p: digest(ROOT / p) for p in SOURCES})
        workers = {
            "game": ([node, js, "game"], "grant.node.tsv"),
            "numeric": ([node, js, "numeric"], "grant.node.tsv"),
            "rust": ([rust, "linear"], "grant.rust.tsv"),
            "rattle": ([linear, "bench"], "grant.rattle.tsv"),
            "rust_binary": ([rust, "binary"], "grant.rust.tsv"),
            "rattle_binary": ([binary, "bench"], "grant.rattle.tsv"),
        }
        panels = {"linear": ("game", "numeric", "rust", "rattle"),
                  "search": ("rust", "rust_binary", "rattle", "rattle_binary")}
        for panel, names in panels.items():
            commands = {name: workers[name] for name in names}
            result = run(DATA, "grant", commands, 200000, 366720378835872, HASHES)
            result.update(common, panel=panel)
            (DATA / f"{panel}.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
