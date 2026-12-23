"""Reuse the exact duel calculation and replace only its text input and output."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from mutations import BAZEL

DATA = ROOT / "ordered/bridge"
HASHES = {
    "duel/replay/src/main.rt":"6cbdca532df1e92eae4edd6862ac032a72306ab42d5a4d917dd3810abcf20dbd",
    "duel/bench.mjs":"a976be3834b1d06235b0ef428a1ef828436290c96cd6cef4baeffcfa7bfe808b",
    "duel/bench.rs":"6332c874c657a41eefb8c1cb0139f5d03a1c12b66c3f6aa523da0b2630870f5e",
}


def original(name):
    raw = (ROOT/name).read_bytes()
    if sha256(raw).hexdigest()!=HASHES[name]:
        raise ValueError(f"Recheck the source layout before using {name}")
    return raw.decode()


def section(text,start,stop):
    if text.count(start)!=1 or text.count(stop)!=1:
        raise ValueError(f"Missing or ambiguous section {start!r} to {stop!r}")
    return text[text.index(start):text.index(stop)]


def numeric():
    # The original script starts its command loop on import. Keep only the
    # dimensions and computation; the caller provides decoded typed inputs.
    text = original("duel/bench.mjs")
    code = section(text,"const ROWS = ","const limits = ")+section(text,"const staminaCost = ","function checksum(")
    return code+"\nexport { runNumeric, ROWS, INPUT, STRIDE };\n"


def assemble(folder,library):
    # The battle loop lives in a binary crate. Make a temporary binary that
    # compiles the same structs, combat functions and buffers with the new IO.
    text = original("duel/replay/src/main.rt")
    kernel = (section(text,"use core::num::casts::FloatCast;","use std::fs::File;")
              + section(text,"const DRAWS:","fn digits(")
              + section(text,"fn fighter(","fn parse(")
              + section(text,"#[derive(Drop)]\nstruct State {","fn length("))
    directory = folder / "service"
    (directory/"src").mkdir(parents=True)
    (directory/"proofs").mkdir()
    source = kernel+(ROOT/"bridge/worker.rt").read_text(encoding="utf-8")
    (directory/"src/main.rt").write_text(source,encoding="utf-8")
    shutil.copyfile(ROOT/"duel/replay/proofs/Lib.antt",directory/"proofs/Lib.antt")
    build = (ROOT/"duel/replay/BUILD.bazel").read_text()
    if build.count('"//duel:duel"')!=1:
        raise ValueError("Unexpected duel target")
    build = build.replace('"//duel:duel"',f'"//{library}:bridge",\n        "//duel:duel"')
    (directory/"BUILD.bazel").write_text(build)
    return directory.relative_to(ROOT)


def build(folder,library):
    target = assemble(folder,library)
    subprocess.run([*BAZEL,"build","--remote_download_regex=.*[.]verdict([.]axioms)?$",
                    f"//{target}:replay"],cwd=ROOT,check=True)
    worker = ROOT/"bazel-bin"/target/"replay"
    subprocess.run(["cmp",worker,worker.with_suffix(".verdict")],check=True)
    if worker.with_suffix(".verdict.axioms").exists():
        raise ValueError("Unexpected verdict assumptions")
    return worker


def sources():
    paths = [*HASHES,"bridge/stage.py","bridge/worker.rs","bridge/worker.rt",
             "duel/replay/BUILD.bazel","duel/replay/proofs/Lib.antt","duel/grids.sha256"]
    for crate in ("bridge","duel","damage","actions"):
        paths.extend(crate+"/"+p for p in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
    paths.append("actions/proofs/Invariants.antt")
    return {p:sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}


def stage():
    DATA.mkdir(exist_ok=True,parents=True)
    original("duel/bench.rs")
    manifest = {"sources":sources()}
    # Install verified outputs by rename so a repeat can replace read-only
    # Bazel artifacts without ever truncating a running executable.
    with TemporaryDirectory(dir=DATA) as scratch:
        out = Path(scratch)
        (out/"numeric.mjs").write_text(numeric())
        start = time.perf_counter_ns()
        with TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as folder:
            worker = build(Path(folder),"bridge")
            shutil.copy2(worker,out/"rattle")
            shutil.copy2(worker.with_suffix(".verdict"),out/"rattle.verdict")
        manifest["rattle_build_ns"] = time.perf_counter_ns()-start
        start = time.perf_counter_ns()
        flags = ["--edition=2021","-C","opt-level=3","-C","target-cpu=x86-64-v3"]
        subprocess.run(["rustc",*flags,"bridge/worker.rs","-o",out/"rust"],cwd=ROOT,check=True)
        manifest["rust_build_ns"] = time.perf_counter_ns()-start
        manifest["rust_flags"] = flags
        manifest["rustc"] = subprocess.check_output(["rustc","--version"],text=True).strip()
        manifest["compiler"] = sha256((ROOT/"deps/rattle/rattle/build/rattle").read_bytes()).hexdigest()
        manifest["outputs"] = {p:sha256((out/p).read_bytes()).hexdigest()
                               for p in ("rattle","rattle.verdict","rust","numeric.mjs")}
        if sources()!=manifest["sources"]:
            raise ValueError("Source changed during staging")
        (out/"build.json").write_text(json.dumps(manifest,indent=2)+"\n")
        for name in [*manifest["outputs"],"build.json"]:
            (out/name).replace(DATA/name)


if __name__=="__main__":
    stage()
