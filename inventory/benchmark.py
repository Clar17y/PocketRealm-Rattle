"""Measure matched in-process loops and the separate Node-to-Rattle boundary."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from variants import ROOT, early_exit, stage

sys.path.insert(0, str(ROOT / "measure"))
from compare import digest
from matched import run

DATA = ROOT / "ordered/inventory"
HASHES = {
    "ordered": ("fecd0ddefc67f3cf409f18b6dc380d430c7d130f5b48a071296afc49b9c197e5",
                "e7d98aabad583143f48180c640f62e38329ea7099ac41cd0b3cad235c962a4b2"),
    "shuffled": ("3814017d214ea212e95dea062cd16646ec63295c470597e84522f9321cdb6889",
                 "23d5f3311ac4569d5117d6a012bb4ea6b94bb46bedef28883185a9ca82042a3a"),
}


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        early = stage(Path(tmp), "early", early_exit, replay=True)
        targets = ["inventory", str(early)]
        subprocess.run(["bazel", "--batch", "--ignore_all_rc_files", "build",
                        *(f"//{p}/replay:replay" for p in targets)], check=True)
        regular, fast = [ROOT / "bazel-bin" / p / "replay/replay" for p in targets]
        for binary in (regular, fast):
            subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)

        rust = Path(tmp) / "stock"
        flags = ["--edition=2021", "-C", "opt-level=3", "-C", "target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *flags, "inventory/bench.rs", "-o", rust], check=True)
        rust_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        commands = {
            "node": ([node, ROOT / "inventory/bench.mjs"], "fifo.node.tsv"),
            "rust": ([rust], "fifo.rust.tsv"),
            "full": ([regular, "bench"], "fifo.rattle.tsv"),
            "early": ([fast, "bench"], "fifo.rattle.tsv"),
        }
        result = run(DATA, "fifo", commands, 356294, 372491661483068, HASHES)
        result.update(
            rust_build_ns=rust_ns, rust_flags=flags,
            rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
            node=subprocess.check_output([node, "--version"], text=True).strip(),
            compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
            early_sha256=digest(ROOT / early / "src/lib.rt"),
            source_sha256={p: digest(ROOT / p) for p in [
                "inventory/BUILD.bazel", "inventory/proofs/Lib.antt", "inventory/replay/proofs/Lib.antt",
                "inventory/src/lib.rt", "inventory/proofs/Invariants.antt", "inventory/specs/Lib.antt",
                "inventory/replay/src/main.rt", "inventory/replay/BUILD.bazel", "inventory/variants.py",
                "inventory/benchmark.py", "inventory/bench.mjs", "inventory/bench.rs",
                "inventory/transport.mjs", "measure/matched.py", "measure/compare.py"]},
        )
        (DATA / "timing.json").write_text(json.dumps(result, indent=2) + "\n")
        # Inherit the same affinity, including in the persistent Rattle subprocess.
        for name in ("transport-first.json", "transport.json"):
            with (DATA / name).open("wb") as output:
                subprocess.run([node, "inventory/transport.mjs", fast], stdout=output, check=True, timeout=180)


if __name__ == "__main__":
    main()
