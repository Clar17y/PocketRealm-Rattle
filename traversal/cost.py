"""Put both checked traversals and the earlier single-step driver into one rotation."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from benchmark import GRIDS,ROOT,SOURCES,verified
from variant import stage
from matched import run
from compare import digest
from mutations import BUILD_WITH_VERDICT

DATA = ROOT/"ordered/traversal"
BUILDERS = {"traversal/variant.py","traversal/initial.rt","traversal/cost.py","measure/mutations.py"}


def comparison():
    primary = json.loads((DATA/"timing.json").read_bytes())
    with TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as scratch:
        variant = stage(Path(scratch))
        subprocess.run([*BUILD_WITH_VERDICT,f"//{variant}/replay:replay","//exploration/replay:replay",
                        "//traversal/replay:replay"],cwd=ROOT,check=True)
        rust = Path(scratch)/"worker"
        flags = ["--edition=2021","-C","opt-level=3","-C","target-cpu=x86-64-v3"]
        start = time.perf_counter_ns()
        subprocess.run(["rustc",*flags,"exploration/bench.rs","-o",rust],cwd=ROOT,check=True)
        rust_ns = time.perf_counter_ns()-start
        commands = {"rust":([rust],"tours.rust.tsv")}
        for name,crate in (("native","exploration"),("rattle","traversal"),("initial",variant)):
            commands[name] = ([verified(crate),"bench"],"tours.rattle.tsv")
        data = run(DATA,"tours",commands,4096,1307279,GRIDS)
        # Node supplied the original fixture. No Node worker runs in this panel.
        data.update(node=subprocess.check_output(["node","--version"],text=True).strip(),
                    rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                    rust_build_ns=rust_ns,rust_flags=flags,compiler_sha256=digest(ROOT/"deps/rattle/rattle/build/rattle"),
                    source_sha256={f:digest(ROOT/f) for f in sorted(SOURCES|BUILDERS)},
                    staged_sha256={f:digest(ROOT/variant/f) for f in ("src/lib.rt","proofs/Invariants.antt")})
        for key in ("cpu","node","rustc","rust_flags","compiler_sha256"):
            if data[key]!=primary[key]:
                raise ValueError(f"Changed {key}")
        for key in ("rust","native","rattle"):
            if data["binary_sha256"][key]!=primary["binary_sha256"][key]:
                raise ValueError(f"Changed {key} binary")
        (DATA/"cost.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":
    comparison()
