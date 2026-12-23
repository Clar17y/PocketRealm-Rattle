"""Measure the initial and condition-specific effect scans on the same rotation."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from benchmark import GRIDS
from controls import FIRST_SHA256, ROOT, original
from compare import digest
from matched import run
from mutations import BUILD_WITH_VERDICT

DATA = ROOT / "ordered/participants"


def measure():
    first = json.loads((DATA/"timing.json").read_bytes())
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as scratch:
        folder = Path(scratch)
        old = original(folder)
        subprocess.run([*BUILD_WITH_VERDICT,f"//{old}/replay:replay","//participants/replay:replay"],cwd=ROOT,check=True)
        rust = folder/"worker"
        flags = ["--edition=2021","-C","opt-level=3","-C","target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc",*flags,"participants/bench.rs","-o",rust],cwd=ROOT,check=True)
        rust_ns = time.perf_counter_ns()-start
        node = Path(shutil.which("node")).resolve()
        commands = {"numeric":([node,ROOT/"participants/bench.mjs","numeric"],"party.node.tsv"),
                    "rust":([rust],"party.rust.tsv")}
        for label,crate in (("initial",old),("rattle",Path("participants"))):
            worker = ROOT/"bazel-bin"/crate/"replay/replay"
            subprocess.run(["cmp",worker,worker.with_suffix(".verdict")],check=True)
            if worker.with_suffix(".verdict.axioms").exists():
                raise ValueError("Unexpected axioms")
            commands[label] = ([worker,"bench"],"party.rattle.tsv")
        data = run(DATA,"party",commands,20000,30074570903,GRIDS)
        if not all((ROOT/f).resolve().is_relative_to(ROOT) for f in first["source_sha256"]):
            raise ValueError("Unexpected path in primary run")
        builders = ("participants/contrast.py","participants/controls.py","measure/mutations.py")
        data.update(builder_sha256={f:digest(ROOT/f) for f in builders},
                    node=subprocess.check_output([node,"--version"],text=True).strip(),
                    rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                    rust_flags=flags,rust_build_ns=rust_ns,initial_sha256=FIRST_SHA256,
                    compiler_sha256=digest(ROOT/"deps/rattle/rattle/build/rattle"),
                    source_sha256={f:digest(ROOT/f) for f in first["source_sha256"]})
        for field in ("cpu","node","rustc","rust_flags","compiler_sha256","source_sha256"):
            if data[field]!=first[field]:
                raise ValueError(f"Unmatched setting {field}")
        if any(data["binary_sha256"][k]!=first["binary_sha256"][k] for k in ("rattle","rust","numeric")):
            raise ValueError("Different shared workers")
        (DATA/"contrast.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":
    measure()
