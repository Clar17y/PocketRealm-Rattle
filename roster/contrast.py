"""Measure the ordinary and zero-tier shortcut versions on the same rotation."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from benchmark import GRIDS
from shortcut import ROOT, stage
from compare import digest
from matched import run
from mutations import BUILD_WITH_VERDICT
from phase_benchmark import FLAGS, verified

DATA = ROOT / "ordered/roster"


def measure():
    first = json.loads((DATA/"timing.json").read_bytes())
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as scratch:
        folder = Path(scratch)
        fast = stage(folder)
        subprocess.run([*BUILD_WITH_VERDICT,f"//{fast}/replay:replay","//roster/replay:replay"],cwd=ROOT,check=True)
        rust = folder/"worker"
        start = time.perf_counter_ns()
        subprocess.run(["rustc",*FLAGS,"roster/bench.rs","-o",rust],cwd=ROOT,check=True)
        rust_ns = time.perf_counter_ns()-start
        node = Path(shutil.which("node")).resolve()
        commands = {"numeric":([node,ROOT/"roster/bench.mjs","numeric"],"trip.node.tsv"),
                    "rust":([rust],"trip.rust.tsv")}
        commands["shortcut"] = ([verified(fast),"bench"],"trip.rattle.tsv")
        commands["rattle"] = ([verified("roster"),"bench"],"trip.rattle.tsv")
        data = run(DATA,"trip",commands,50000,178056738767569,GRIDS)
        if not all((ROOT/f).resolve().is_relative_to(ROOT) for f in first["source_sha256"]):
            raise ValueError("Unexpected path in primary run")
        builders = ("roster/contrast.py","roster/shortcut.py","roster/Shortcut.antt",
                    "measure/mutations.py","measure/phase_benchmark.py")
        data.update(builder_sha256={f:digest(ROOT/f) for f in builders},
                    node=subprocess.check_output([node,"--version"],text=True).strip(),
                    rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                    rust_flags=FLAGS,rust_build_ns=rust_ns,shortcut_sha256=digest(ROOT/fast/'src/lib.rt'),
                    proof_sha256=digest(ROOT/fast/'proofs/Lib.antt'),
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
