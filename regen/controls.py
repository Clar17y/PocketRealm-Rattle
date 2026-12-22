"""Build isolated copies of the checked crates, changing only executable bodies."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
BAZEL = ["bazel", "--batch", "--ignore_all_rc_files"]
# A strict *final* clamp is a fault. The earlier stored-balance shortcut
# below is redundant, so both comparisons there must still be provable.
FAULTS = {
    "round-elapsed": [("(elapsed_ms / 1000)", "((elapsed_ms + 500) / 1000)", 2)],
    "lose-carry": [(" + carry + ", " + ", 2)],
    "round-wait-down": [("(remaining + 99)", "remaining", 1),
                        ("(remaining + 109)", "remaining", 1)],
    "strict-final-clamp": [("if hundredths < ", "if hundredths <= ", 2)],
    "reject-exact-spend": [("if balance < cost", "if balance <= cost", 1)],
}


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Expected {count} occurrences of {old!r}")
    return text.replace(old, new)


def implementation(original, variant):
    if variant in FAULTS:
        result = original
        for change in FAULTS[variant]:
            result = replace(result, *change)
    elif variant == "alternative":
        result = (ROOT / "regen/alternative.rt").read_text()
    else:
        comparison = {"early-inclusive": ">=", "early-strict": ">"}[variant]
        result = original
        for cap, rate in [("64_800", 100), ("95_040", 110)]:
            start = f"    let hundredths = stored * 100 + carry + (elapsed_ms / 1000) * {rate};"
            branch = f"    if stored {comparison} {cap} {{ return ({cap}, 0, None); }}\n"
            result = replace(result, start, branch + start)

    # Leave all signatures, attributes and contract clauses byte-identical.
    bodies = re.compile(r"^\{\n.*?^\}", re.MULTILINE | re.DOTALL)
    if result == original or bodies.sub("", result) != bodies.sub("", original):
        raise ValueError(f"Missing change or contract drift for {variant}")
    return result


def stage(folder, variant):
    spend = variant == "reject-exact-spend"
    base = ROOT if spend else ROOT / "regen"
    dest = folder / variant
    for file in ["BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "src/lib.rt"]:
        (dest / file).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(base / file, dest / file)
    source = dest / "src/lib.rt"
    source.write_text(implementation(source.read_text(), variant))
    if not spend:
        shutil.copyfile(base / "src/tests.rt", dest / "src/tests.rt")
    if variant not in FAULTS:
        shutil.copytree(base / "replay", dest / "replay")
        build = dest / "replay/BUILD.bazel"
        build.write_text(replace(build.read_text(), "//regen:regen", f"//{dest.relative_to(ROOT)}:regen"))
    return dest.relative_to(ROOT)


# These are the concrete witnesses returned by the pinned tactic for each
# tier, not merely examples from the independent arithmetic model.
WITNESSES = {
    "round-elapsed": ("credit", (0, 0, 500), (0, 0, 500)),
    "lose-carry": ("credit", (0, 1, 0), (0, 1, 0)),
    "round-wait-down": ("earliest", (64_799, 1, 0), (95_038, 91, 0)),
    "strict-final-clamp": ("earliest", (64_800, 0, 0), (95_040, 0, 0)),
}


def check_rejection(variant, text):
    """A syntax error, timeout or unknown proof goal is not a positive control."""
    if "error executing RattleTheorem" not in text:
        raise ValueError(f"{variant}: no failed theorem action")
    failures = dict(re.findall(r"(?ms)^error: `(\w+)` has goals(.*?)(?=^error: |^found \d+ errors?\b|\Z)", text))

    def require(function, clause, assignments, result):
        goal = failures.get(function, "").partition(f"goal returns-clause-{clause},")[2]
        example = goal.partition("goal returns-clause-")[0].partition("if a goal is false")[0]
        fragments = ["The hypotheses hold, and the goal fails", result]
        fragments.extend(f"`known.args.{name}` = `{value}`" for name, value in assignments.items())
        if not all(part in example for part in fragments):
            raise ValueError(f"{variant}: inspect the {function}/{clause} counterexample")

    if variant == "reject-exact-spend":
        for clause in ("outcome", "exact"):
            require("spend_turns", clause, {"balance": 1, "cost": 1}, "`std.Option.none`")
    else:
        clause, free, champion = WITNESSES[variant]
        for function, inputs, speed in [("read_free", free, 100), ("read_champion", champion, 110)]:
            args = dict(zip(("stored", "carry", "elapsed_ms"), inputs, strict=True))
            if clause == "earliest":
                result = "`std.Option.some 0`"
            else:
                credited = speed if variant == "round-elapsed" else 0
                result = f"`known.hundredths.result` = `{credited}`"
            require(function, clause, args, result)


def main():
    logs = ROOT / "ordered/controls"
    logs.mkdir(exist_ok=True)
    positives = ["early-inclusive", "early-strict", "alternative"]
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        packages = {name: stage(Path(tmp), name) for name in [*FAULTS, *positives]}
        for name in FAULTS:
            target = "turns" if name == "reject-exact-spend" else "regen"
            log = logs / f"{name}.log"
            start = time.perf_counter()
            with log.open("wb") as out:
                result = subprocess.run([*BAZEL, "build", f"//{packages[name]}:{target}"],
                                        stdout=out, stderr=subprocess.STDOUT, cwd=ROOT)
            if result.returncode != 1:
                raise RuntimeError(f"Expected failed Bazel build for {name}, see {log}")
            check_rejection(name, log.read_text())
            print(f"PASS {name}: concrete rejection in {time.perf_counter()-start:.2f}s, see {log}", flush=True)

        subprocess.run([*BAZEL, "test", "--test_output=errors",
                        *(f"//{packages[name]}:regen_test" for name in positives)], cwd=ROOT, check=True)
        subprocess.run([*BAZEL, "build", *(f"//{packages[name]}/replay:replay" for name in positives)],
                       cwd=ROOT, check=True)
        for name in positives:
            binary = ROOT / "bazel-bin" / packages[name] / "replay/replay"
            subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
            for grid in [ROOT / "ordered", ROOT / "ordered/edge"]:
                actual = Path(tmp) / "actual.tsv"
                with (grid / "inputs.tsv").open("rb") as source, actual.open("wb") as out:
                    subprocess.run([binary], stdin=source, stdout=out, check=True)
                subprocess.run(["cmp", grid / "expected.tsv", actual], check=True)
                print(f"PASS {name}: {grid.name} matches byte for byte", flush=True)


if __name__ == "__main__":
    main()
