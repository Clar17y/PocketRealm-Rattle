"""Challenge one rule at a time without changing its contract or tactic."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
BAZEL = ["bazel", "--batch", "--ignore_all_rc_files"]
SOLVER_EXAMPLES = {"exhaust-equal", "tick-the-dead", "discount-cost", "early-expiry", "extra-draw"}
# Each tuple localizes an edit to a particular function. Require a unique match.
FAULTS = {
    "exhaust-equal": ("compute_action", "if stamina < 20", "if stamina <= 20"),
    "threshold-hit": ("compute_action", "if player_roll < 500", "if player_roll <= 500"),
    "respond-after-kill": ("compute_response", "if hit < mob_hp", "if hit <= mob_hp"),
    "tick-the-dead": ("compute_tick", "if hit < hp", "if hit <= hp"),
    "discount-cost": ("compute_energy", "stamina - 20", "stamina - 19"),
    "early-expiry": ("compute_threat", "if taunt < 2", "if taunt < 3"),
    "extra-draw": ("compute_trace", "p * 10 + 4", "p * 100 + 45"),
}


def edit(text, function, old, new):
    start = text.index("\n{\n", text.index(f"fn {function}("))
    end = text.index("\n}", start)
    body = text[start:end]
    if body.count(old) != 1:
        raise ValueError(f"Expected one {old!r} in {function}")
    return text[:start] + body.replace(old, new) + text[end:]


def package(parent, name, source):
    folder = parent / name
    for f in ["BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "src/tests.rt"]:
        (folder / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "raid" / f, folder / f)
    (folder / "src/lib.rt").write_text(source)
    return folder.relative_to(ROOT)


def variants(original):
    for name, change in FAULTS.items():
        yield name, change[0], edit(original, *change)
    body = original[original.index("    let scaled_f:"):original.index("    if truncated < 1")]
    integer = "    let truncated = ((scaled * 100) / (defence + 100)) as u16;\n"
    yield "rational", "armour_damage", edit(original, "armour_damage", body, integer)


def equivalent(source):
    # Same floor of 1.5 times a positive integer. HP can be saturated
    # independently after each damage event instead of after their sum.
    source = edit(source, "armour_damage", "(raw * 3) / 2", "raw + raw / 2")
    source = edit(source, "compute_remaining",
                  "let total = hit + dot;\n    if hp < total { 0 } else { hp - total }",
                  "hp.saturating_sub(hit).saturating_sub(dot)")
    return edit(source, "compute_timer", "if taunt < 1 { 0 } else { taunt - 1 }",
                "taunt.saturating_sub(1)")


def check_rejection(name, function, text):
    block = text.partition(f"error: `{function}` has goals that its tactic doesn't prove")[2]
    goal = block.split("\nerror:", 1)[0].partition("goal returns,")[2]
    if "error executing RattleTheorem" not in text or not goal or "specs." not in goal.splitlines()[0]:
        raise ValueError(f"Missing targeted theorem failure in {function}")
    diagnostic = goal.partition("\n    goal ")[0].partition("if a goal is false")[0]
    example = "The hypotheses hold, and the goal fails" in diagnostic
    if example != (name in SOLVER_EXAMPLES):
        raise ValueError(f"Solver example classification changed for {name}. Inspect the control log.")
    return example


def main():
    source = (ROOT / "raid/src/lib.rt").read_text()
    folder = ROOT / "ordered/raid"
    logs = folder / "controls"
    logs.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        for name, function, changed in variants(source):
            dest = package(Path(tmp), name, changed)
            logfile = logs / f"{name}.log"
            start = time.perf_counter()
            with logfile.open("wb") as log:
                status = subprocess.run([*BAZEL, "build", f"//{dest}:raid"], cwd=ROOT,
                                        stdout=log, stderr=subprocess.STDOUT)
            if status.returncode != 1:
                raise RuntimeError(f"Expected a failed build for {name}. Inspect {logfile}")
            witness = check_rejection(name, function, logfile.read_text())
            print(f"{name}: return goal rejected, solver example={witness}, {time.perf_counter()-start:.2f}s")

        dest = package(Path(tmp), "equivalent", equivalent(source))
        shutil.copytree(ROOT / "raid/replay", dest / "replay")
        rule = dest / "replay/BUILD.bazel"
        text = rule.read_text()
        if text.count("//raid:raid") != 1:
            raise ValueError("Unexpected replay dependency")
        rule.write_text(text.replace("//raid:raid", f"//{dest}:raid"))
        subprocess.run([*BAZEL, "test", "--test_output=errors", f"//{dest}:raid_test"], check=True)
        subprocess.run([*BAZEL, "build", f"//{dest}/replay:replay"], check=True)
        binary = ROOT / "bazel-bin" / dest / "replay/replay"
        subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
        for grid in ("damage", "round", "series"):
            mode = "damage" if grid == "damage" else "round"
            actual = Path(tmp) / "actual.tsv"
            with (folder / f"{grid}.in").open("rb") as source_file, actual.open("wb") as out:
                subprocess.run([binary, mode], stdin=source_file, stdout=out, check=True)
            subprocess.run(["cmp", folder / f"{grid}.expected", actual], check=True)
            print(f"PASS equivalent {grid}")


if __name__ == "__main__":
    main()
