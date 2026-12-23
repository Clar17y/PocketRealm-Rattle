"""Give the existing controls the same predecoded mob rolls as the full Rattle program."""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import time

from benchmark import GRIDS
from compare import digest
from matched import run
from phase_benchmark import FLAGS, ROOT, sources, verified

DATA = ROOT / "ordered/assignment"
EXTRA = ["assignment/proofs/Invariants.antt", "assignment/expanded.py"]


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Changed control source near {old!r}")
    return source.replace(old, new)


def expand_node(source):
    source = replace(source, "const draws = new Float64Array(ROWS);",
                     "const draws = new Float64Array(ROWS);\n  const rolls = new Array(ROWS);")
    source = replace(source, "inputs[base + 5] = mask;", """const row = new Float64Array(20);
    for (let j = 0; j < n; ++j) row[j] = (mask >>> j) & 1 ? 0 : 0.1;
    rolls[i] = row;""")
    source = replace(source, "return { inputs, draws };", "return { inputs, draws, rolls };")
    source = replace(source, "const { inputs, draws } = parse();", "const { inputs, draws, rolls } = parse();")
    # The original game wrapper already accepts explicit mob draws after the boss draw.
    source = replace(source, "      inputs[b + 5],\n      draws[i],", "      0,\n      draws[i],\n      rolls[i],")
    return replace(source, "const mask = inputs[b + 5];", """const row = rolls[i];
    let mask = 0;
    for (let j = 0; j < r0 + r1 + r2 + r3; ++j) mask |= (row[j] < 0.1) << j;""")


def expand_rust(source):
    source = replace(source, "    mask: u32,", "    rolls: [f64; 20],")
    source = replace(source, "        *row = InputRow {", """        let mut rolls = [0.1; 20];
        for j in 0..n { if (mask >> j) & 1 != 0 { rolls[j as usize] = 0.0; } }
        *row = InputRow {""")
    source = replace(source, "            mask,", "            rolls,")
    source = replace(source, "        let mut early_bits = inp.mask & early_full;", """        let mut mask = 0u32;
        for (j, &d) in inp.rolls[..n as usize].iter().enumerate() {
            mask |= u32::from(d < 0.1) << j;
        }
        let mut early_bits = mask & early_full;""")
    return replace(source, "inp.mask >> early_size", "mask >> early_size")


def programs():
    return {name: transform((ROOT / "roles" / name).read_text(encoding="utf-8"))
            for name, transform in (("bench.mjs", expand_node), ("bench.rs", expand_rust))}


def main():
    # A temporary sibling keeps the game loader's existing relative paths valid.
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        directory = Path(tmp)
        for name, text in programs().items():
            (directory / name).write_bytes(text.encode())
        shutil.copyfile(ROOT / "roles/game.mjs", directory / "game.mjs")
        rust = directory / "worker"
        start = time.perf_counter_ns()
        subprocess.run(["rustc", *FLAGS, directory / "bench.rs", "-o", rust], check=True)
        build_ns = time.perf_counter_ns() - start
        node = Path(shutil.which("node")).resolve()
        commands = {mode: ([node, directory / "bench.mjs", mode], "site.node.tsv")
                    for mode in ("game", "numeric")}
        commands.update(rust=([rust], "site.rust.tsv"),
                        rattle=([verified("assignment"), "bench"], "site.rattle.tsv"))
        data = run(DATA, "site", commands, 50000, 378906151, GRIDS)
        files = sources("roles", "assignment", EXTRA)
        data.update(node=subprocess.check_output([node, "--version"], text=True).strip(),
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    rust_flags=FLAGS, rust_build_ns=build_ns,
                    compiler_sha256=digest(ROOT / "deps/rattle/rattle/build/rattle"),
                    generated_sha256={p: digest(directory/p) for p in ("bench.rs", "bench.mjs")},
                    source_sha256={p: digest(ROOT/p) for p in sorted(files)})
        (DATA / "expanded.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
