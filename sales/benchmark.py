"""Time numeric sales on two balanced panels with matching control implementations."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import time

from variants import ROOT, stage

sys.path.insert(0, str(ROOT / "measure"))
from compare import digest
from matched import run

DATA = ROOT / "ordered/sales"
HASHES = {
    "ordered": ("8ae937a44b9600e45350cdf86874da2d6d5ce98f5273b335ce3f8f6eaa16690f",
                "15aa3cc47de2399e64ebdd8b821d21c09e655f4f35e843f7308270cc8221fb24"),
    "shuffled": ("06ecc2e5b00d397a3cb9ad8cdd6159ad666ec88ad046509953615ab9e1379a98",
                 "75f9bc134c5ead7d734716db6a5ac8b4fdd215ab24dc5a78e178d4bea321817a"),
}
SOURCES = [
    "sales/BUILD.bazel", "sales/src/lib.rt", "sales/specs/Lib.antt", "sales/proofs/Lib.antt",
    "sales/replay/BUILD.bazel", "sales/replay/proofs/Lib.antt", "sales/replay/src/main.rt",
    "sales/variants.py", "sales/bench.rs", "sales/bench.mjs", "sales/game.mjs", "sales/benchmark.py",
    "inventory/pinned.mjs", "measure/compare.py", "measure/matched.py",
]


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        alt = stage(Path(tmp), "equivalent")
        packages = [Path("sales"), alt]
        subprocess.run(["bazel", "--batch", "--ignore_all_rc_files", "build",
                        *(f"//{p}/replay:replay" for p in packages)], check=True)
        original, alternate = [ROOT / "bazel-bin" / p / "replay/replay" for p in packages]
        for binary in (original, alternate):
            subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
            if binary.with_suffix(".verdict.axioms").exists():
                raise RuntimeError("Unexpected axioms")
        rust = Path(tmp) / "sales-rust"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *flags, "sales/bench.rs", "-o", rust], check=True)
        rust_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        js = ROOT / "sales/bench.mjs"
        common = dict(node=subprocess.check_output([node, "--version"], text=True).strip(),
                      rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                      rust_build_ns=rust_ns, rust_flags=flags,
                      compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                      alternate_sha256=digest(ROOT / alt / "src/lib.rt"),
                      source_sha256={p: digest(ROOT / p) for p in SOURCES})
        # The first panel uses the pinned unit price inside a numeric transition.
        # The second puts both Rattle algorithms in the same rotation.
        for panel, extra in [("prices", ("game", [node, js, "game"], "sale.node.tsv")),
                             ("variants", ("alternate", [alternate, "bench"], "sale.rattle.tsv"))]:
            name, command, file = extra
            commands = {
                name: (command, file),
                "numeric": ([node, js, "numeric"], "sale.node.tsv"),
                "rust": ([rust], "sale.rust.tsv"),
                "rattle": ([original, "bench"], "sale.rattle.tsv"),
            }
            result = run(DATA, "sale", commands, 181926, 4522060926268905, HASHES)
            result.update(common, panel=panel)
            (DATA / f"{panel}.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
