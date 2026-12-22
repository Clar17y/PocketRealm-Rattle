"""Check the guarded full scan, its early-exit variant and deliberate faults."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

from variants import FAULTS, ROOT, early_exit, once, stage

BAZEL = ["bazel", "--batch", "--ignore_all_rc_files"]
DATA = ROOT / "ordered/inventory"
GOALS = {
    "keep-exact": ["loop-x-preserved"],
    "ignore-stop": ["loop-x-preserved"],
    "skip-partial": ["loop-x-preserved"],
    "wrong-rollback": ["returns-clause-committed_deletes", "returns-clause-consumed"],
    "wrong-shortage": ["returns-clause-status"],
    "block-full": ["returns-clause-blocked"],
    "phantom-pack": ["returns-clause-backpack"],
}


def confirm(name, text):
    function = "capacity" if name in ("block-full", "phantom-pack") else "plan"
    block = text.partition(f"error: `{function}` has goals that its tactic doesn't prove")[2]
    block = block.partition("\nerror:")[0]
    goals = re.findall(r"^    goal ([^,]+),", block, re.MULTILINE)
    if ("error executing RattleTheorem" not in text or len(re.findall(r"^error:", text, re.MULTILINE)) != 1
            or sorted(goals) != sorted(GOALS[name])):
        raise ValueError(f"Unexpected failure for {name}, goals {goals}")
    for clause in GOALS[name]:
        goal = block.partition(f"\n    goal {clause},")[2]
        if not goal:
            raise ValueError(f"{name} did not reach {clause}")
        details = goal.partition("\n    goal ")[0].partition("if a goal is false")[0]
        example = "The hypotheses hold, and the goal fails" in details
        if example != (function == "capacity"):
            raise ValueError(f"Unexpected solver evidence for {name}/{clause}")


def main():
    controls = DATA / "controls"
    controls.mkdir(exist_ok=True)
    summary = json.loads((DATA / "reference.json").read_text())
    if set(summary["witnesses"]) != set(GOALS):
        raise ValueError("Missing concrete fixture witnesses")
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = stage(parent, "early", early_exit, replay=True)
        packages = ["inventory", str(alt)]
        subprocess.run([*BAZEL, "test", "--test_output=errors",
                        *(f"//{p}:inventory_test" for p in packages)], check=True)
        subprocess.run([*BAZEL, "build", *(f"//{p}/replay:replay" for p in packages)], check=True)
        for p in packages:
            binary = ROOT / "bazel-bin" / p / "replay/replay"
            subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
            # Pinned rules declare a sidecar only for opted-in axioms.
            if binary.with_suffix(".verdict.axioms").exists():
                raise RuntimeError("Unexpected inventory axioms")
            for grid in ("capacity", "fifo"):
                actual = DATA / f"{Path(p).name}-{grid}.actual"
                with (DATA / f"{grid}.in").open("rb") as f, actual.open("wb") as out:
                    subprocess.run([binary, grid], stdin=f, stdout=out, check=True)
                subprocess.run(["cmp", DATA / f"{grid}.expected", actual], check=True)
                print(f"PASS {p} {grid}")
        for name, (old, new) in FAULTS.items():
            package = stage(parent, name, lambda code: once(code, old, new))
            path = controls / f"{name}.log"
            with path.open("wb") as log:
                rc = subprocess.run([*BAZEL, "build", f"//{package}:inventory"],
                                    stdout=log, stderr=subprocess.STDOUT).returncode
            if rc != 1:
                raise RuntimeError(f"Expected rejected build for {name}. See {path}")
            confirm(name, path.read_text())
            print(f"PASS {name}: {', '.join(GOALS[name])} rejected")


if __name__ == "__main__":
    main()
