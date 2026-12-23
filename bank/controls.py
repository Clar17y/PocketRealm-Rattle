"""Change one decision at a time in copies of the checked bank package."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/bank"
BAZEL = ["bazel", "--batch", "--ignore_all_rc_files"]
FAULTS = {
    "invalid-as-missing": ("project", "return empty_step(1);", "return empty_step(2);"),
    "retry-insufficient": ("project", "None => return empty_step(3)", "None => return empty_step(4)"),
    "accept-conflict": ("project", "if matched == 0", "if matched > 1"),
    "clear-on-read-cap": ("project", "if balance == cap", "if balance == cap || previous == cap"),
    "report-zero-refund": ("project", "reported: amount, wait",
                           "reported: if refund == 1 && balance == previous { 0 } else { amount }, wait"),
    "stop-at-two": ("decide", "if b < 4", "if b <= 4"),
    "count-missing-write": ("decide", "code == 0 || code == 4", "code == 0 || code == 2 || code == 4"),
    "drop-free-carry": ("raw_fraction", "if tier == 0 { carry }", "if tier == 0 { 0 }"),
}


def stage(parent, name):
    function, old, new = FAULTS[name]
    dest = parent / name
    for filename in ("BUILD.bazel", "src/tests.rt", "specs/Lib.antt", "proofs/Lib.antt"):
        (dest / filename).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / "bank" / filename, dest / filename)
    source = (ROOT / "bank/src/lib.rt").read_text()
    start = source.index("\n{\n", source.index(f"fn {function}("))
    end = source.index("\n}", start)
    body = source[start:end]
    if body.count(old) != 1:
        raise ValueError(f"Expected one {name} edit")
    (dest / "src/lib.rt").write_text(source[:start] + body.replace(old, new) + source[end:])
    return dest.relative_to(ROOT)


EXPECTED = {
    "invalid-as-missing": ["returns-then-amount-eq0-clause-status"],
    "retry-insufficient": ["returns-in-None-clause-status"],
    "accept-conflict": ["returns-clause-status"],
    "clear-on-read-cap": ["returns-clause-progress_ok"],
    "report-zero-refund": ["returns-clause-reported_ok"],
    "stop-at-two": ["returns-clause-terminal_code", "returns-clause-read_count"],
    "count-missing-write": ["returns-clause-update_count"],
    "drop-free-carry": ["returns"],
}
WITH_EXAMPLE = {"invalid-as-missing", "retry-insufficient", "accept-conflict", "report-zero-refund", "drop-free-carry"}


def confirm(name, text):
    function = FAULTS[name][0]
    errors = re.findall(r"^error: (.+)$", text, re.MULTILINE)
    goals = re.findall(r"^    goal ([^,\n]+),", text, re.MULTILINE)
    if ("error executing RattleTheorem" not in text or len(errors) != 1
            or not errors[0].startswith(f"`{function}` has goals") or sorted(goals) != sorted(EXPECTED[name])):
        raise ValueError(f"Unexpected rejection for {name}: {errors}, {goals}")
    for goal in goals:
        detail = text.partition(f"\n    goal {goal},")[2].partition("\n    goal ")[0].partition("if a goal is false")[0]
        if ("The hypotheses hold, and the goal fails" in detail) != (name in WITH_EXAMPLE):
            raise ValueError(f"Solver evidence changed for {name}/{goal}")


def main():
    logs = DATA / "controls"
    logs.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        for name in FAULTS:
            package = stage(Path(tmp), name)
            path = logs / f"{name}.log"
            with path.open("wb") as log:
                result = subprocess.run([*BAZEL, "build", f"//{package}:bank"], cwd=ROOT,
                                        stdout=log, stderr=subprocess.STDOUT)
            if result.returncode != 1:
                raise RuntimeError(f"Unexpected build outcome for {name}. Inspect {path}")
            confirm(name, path.read_text())
            print(f"PASS {name}: targeted failure, solver example={name in WITH_EXAMPLE}")


if __name__ == "__main__":
    main()
