"""Build isolated Rattle packages and verify the exact rejection diagnostics."""
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BAZEL = ["bazel", "--batch", "--ignore_all_rc_files"]
# Materialize the checked program even on a cold output tree with an action cache.
BUILD_WITH_VERDICT = [*BAZEL, "build", "--remote_download_regex=.*[.]verdict([.]axioms)?$"]


def edit_body(source, function, old, new):
    # Match the top-level form used by the study libraries, ignoring signatures
    # quoted in line comments. Never drift into the next function's body.
    declarations = list(re.finditer(r"^(?:pub )?fn (\w+)\(", source, re.MULTILINE))
    matches = [i for i, item in enumerate(declarations) if item[1] == function]
    if len(matches) != 1:
        raise ValueError(f"Expected one declaration of {function}")
    i = matches[0]
    limit = declarations[i+1].start() if i+1 < len(declarations) else len(source)
    start = source.index("\n{\n", declarations[i].end(), limit)
    end = source.index("\n}", start, limit)
    body = source[start:end]
    if body.count(old) != 1 or old == new:
        raise ValueError(f"Expected a single edit in {function}")
    return source[:start] + body.replace(old, new) + source[end:]


def package(parent, crate, name, changes, replay=False):
    """Each experiment provides edits local to one or more function bodies."""
    base, dest = ROOT / crate, parent / name
    for folder in ("src", "specs", "proofs"):
        shutil.copytree(base / folder, dest / folder)
    shutil.copyfile(base / "BUILD.bazel", dest / "BUILD.bazel")
    source = dest / "src/lib.rt"
    text = source.read_text()
    for change in changes:
        text = edit_body(text, *change)
    source.write_text(text)
    relative = dest.relative_to(ROOT)
    if replay:
        shutil.copytree(base / "replay", dest / "replay")
        rule = dest / "replay/BUILD.bazel"
        old = f"//{crate}:{crate}"
        text = rule.read_text()
        if text.count(old) != 1:
            raise ValueError(f"Unexpected replay dependency for {crate}")
        rule.write_text(text.replace(old, f"//{relative}:{crate}"))
    return relative


def confirm(text, function, goals, examples):
    errors = re.findall(r"^error: (.+)$", text, re.MULTILINE)
    found = re.findall(r"^    goal ([^,\n]+),", text, re.MULTILINE)
    if ("error executing RattleTheorem" not in text or len(errors) != 1
            or not errors[0].startswith(f"`{function}` has goals")
            or sorted(found) != sorted(goals) or not goals):
        raise ValueError(f"Unexpected rejection for {function}: {errors}, {found}")
    for goal in goals:
        block = text.partition(f"\n    goal {goal},")[2].partition("\n    goal ")[0]
        witness = "The hypotheses hold, and the goal fails" in block.partition("if a goal is false")[0]
        if witness != (goal in examples):
            raise ValueError(f"Solver evidence differs for {function}/{goal}")


def reject(parent, crate, name, change, goals, examples=(), *, jobs=None, source=None):
    pkg = package(parent, source or crate, name, [change])
    path = ROOT / "ordered" / crate / "controls" / f"{name}.log"
    path.parent.mkdir(exist_ok=True, parents=True)
    options = [] if jobs is None else [f"--jobs={jobs}"]
    with path.open("wb") as log:
        result = subprocess.run([*BAZEL, "build", *options, f"//{pkg}:{crate}"], cwd=ROOT,
                                stdout=log, stderr=subprocess.STDOUT)
    if result.returncode != 1:
        raise RuntimeError(f"Expected rejected build. Inspect {path}")
    confirm(path.read_text(), change[0], goals, examples)
    print(f"PASS {name}, rejected {', '.join(goals)}")


def prove_and_replay(packages, crate, modes):
    subprocess.run([*BAZEL, "test", "--test_output=errors", *(f"//{p}:{crate}_test" for p in packages)],
                   cwd=ROOT, check=True)
    subprocess.run([*BUILD_WITH_VERDICT, *(f"//{p}/replay:replay" for p in packages)], cwd=ROOT, check=True)
    folder = ROOT / "ordered" / crate
    for pkg in packages:
        binary = ROOT / "bazel-bin" / pkg / "replay/replay"
        subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
        if binary.with_suffix(".verdict.axioms").exists():
            raise RuntimeError(f"Unexpected axioms for {pkg}")
        for grid, mode in modes.items():
            actual = folder / f"{pkg.name}-{grid}.actual"
            with (folder / f"{grid}.in").open("rb") as f, actual.open("wb") as out:
                subprocess.run([binary, mode], stdin=f, stdout=out, check=True)
            subprocess.run(["cmp", folder / f"{grid}.expected", actual], check=True)
            print(f"PASS {pkg} {grid}")
