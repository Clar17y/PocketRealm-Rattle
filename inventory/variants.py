"""Generate isolated packages that share the original contracts and invariant."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
FAULTS = {
    "keep-exact": ("if remaining < x {", "if remaining <= x {"),
    "ignore-stop": ("if remaining > 0 {", "if remaining >= 0 {"),
    "skip-partial": ("partial_left = x - remaining;", "partial_left = x;"),
    "wrong-rollback": ("if rollback > 0 && missing > 0", "if rollback == 0 && missing > 0"),
    "wrong-shortage": ("if missing > 0 { 2 }", "if missing > 0 { 0 }"),
    "block-full": ("if slots < used", "if slots <= used"),
    "phantom-pack": ("if tier > 0", "if tier >= 0"),
}


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return text.replace(old, new)


def early_exit(text):
    return once(text, """        if remaining > 0 {
            if remaining < x {
                partial_left = x - remaining;
                remaining = 0;
            } else {
                remaining -= x;
                deleted += 1;
            }
        }""", """        if remaining == 0 {
            break;
        }
        if remaining < x {
            partial_left = x - remaining;
            remaining = 0;
            break;
        }
        remaining -= x;
        deleted += 1;""")


def stage(parent, name, change, replay=False):
    dest = parent / name
    for file in ("BUILD.bazel", "src/tests.rt", "specs/Lib.antt", "proofs/Lib.antt", "proofs/Invariants.antt"):
        (dest / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "inventory" / file, dest / file)
    original = (ROOT / "inventory/src/lib.rt").read_text()
    (dest / "src/lib.rt").write_text(change(original))
    relative = dest.relative_to(ROOT)
    if replay:
        shutil.copytree(ROOT / "inventory/replay", dest / "replay")
        rule = dest / "replay/BUILD.bazel"
        rule.write_text(once(rule.read_text(), "//inventory:inventory", f"//{relative}:inventory"))
    return relative
