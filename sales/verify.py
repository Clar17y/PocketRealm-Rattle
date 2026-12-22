"""Run the checked sale trial and distinguish return failures from concrete examples."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from variants import ROOT, stage, FAULTS

DATA = ROOT / "ordered/sales"
BAZEL = ["bazel", "--batch", "--ignore_all_rc_files"]
CLAUSES = {"underpay": ["returns-clause-exact"],
           "no-minimum": ["returns-clause-exact", "returns-clause-positive"]}
SOLVER = {"limit-inclusive": {"gold_after": 2147483648},
          "ignore-whole": {"stock": 0, "quantity": 1, "whole": 1}}


def confirm(name, log):
    function = FAULTS[name][0]
    failures = re.findall(r"^error: (.+)$", log, re.MULTILINE)
    expected = CLAUSES.get(name, ["returns"])
    goals = re.findall(r"^    goal ([^,\n]+),", log, re.MULTILINE)
    if ("error executing RattleTheorem" not in log or len(failures) != 1
            or not failures[0].startswith(f"`{function}` has goals")
            or sorted(goals) != sorted(expected)):
        raise ValueError(f"Unexpected failure for {name}: {failures}, {goals}")
    for clause in goals:
        goal = log.partition(f"\n    goal {clause},")[2].partition("\n    goal ")[0]
        details = goal.partition("if a goal is false")[0]
        reported = "The hypotheses hold, and the goal fails" in details
        if reported != (name in SOLVER):
            raise ValueError(f"Solver evidence changed for {name}/{clause}")
        for key, value in SOLVER.get(name, {}).items():
            if f"`known.args.{key}` = `{value}`" not in details:
                raise ValueError(f"Missing {key} in {name} witness")


def replay(package, label):
    binary = ROOT / "bazel-bin" / package / "replay/replay"
    subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
    if binary.with_suffix(".verdict.axioms").exists():
        raise RuntimeError("Unexpected axiom list")
    for name in ("quote", "sale", "bulk"):
        mode = "quote" if name == "quote" else "sale"
        with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.actual").open("wb") as out:
            subprocess.run([binary, mode], stdin=rows, stdout=out, check=True)
        subprocess.run(["cmp", DATA / f"{name}.expected", DATA / f"{name}.actual"], check=True)
        print(label, name, "matched")
    report = DATA / f"{label}.json"
    with report.open("wb") as log:
        subprocess.run([sys.executable, "-B", "sales/model.py", "actual"], stdout=log, check=True)
    subprocess.run(["cmp", DATA / "model.json", report], check=True)


def main():
    logs = DATA / "controls"
    logs.mkdir(exist_ok=True)
    model = json.loads((DATA / "model.json").read_text())
    if set(model["witnesses"]) != set(FAULTS):
        raise ValueError("Missing line-level examples for deliberate faults")
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        packages = [Path("sales"), stage(Path(tmp), "equivalent")]
        subprocess.run([*BAZEL, "test", "--test_output=errors",
                        *(f"//{p}:sales_test" for p in packages)], check=True)
        subprocess.run([*BAZEL, "build", *(f"//{p}/replay:replay" for p in packages)], check=True)
        for package, label in zip(packages, ("original", "equivalent"), strict=True):
            replay(package, label)
        for name in FAULTS:
            package = stage(Path(tmp), name)
            path = logs / f"{name}.log"
            with path.open("wb") as log:
                rc = subprocess.run([*BAZEL, "build", f"//{package}:sales"],
                                    stdout=log, stderr=subprocess.STDOUT).returncode
            if rc != 1:
                raise ValueError(f"Unexpected build result {rc} for {name}")
            confirm(name, path.read_text())
            print(f"PASS {name}: targeted failure, solver witness={name in SOLVER}")


if __name__ == "__main__":
    main()
