"""Recompute the saved spell counts, combat probes and four-worker timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_kernel import run

GRIDS = {
    "ordered": ("cd862359592a1d98c5dcb66deff26caf309a5872ae67fc0b0729e74a43c9a881",
                "ed0ce288e8ed09313a5f83043682a2869043f218a6a915df1934d61a67e099a7"),
    "shuffled": ("e5ee4aac16b9fc57f9c1c7f973d37ee2849b8213d24966f157aee4ebb9ba3428",
                 "468a676904be8db0e4284a9edd3d5f26031be0a63c3e87e1b33c389f34d156c7"),
}
DEPENDENCIES = {"spellbook/proofs/Invariants.antt", "prefixes/game.mjs", "prefixes/BUILD.bazel",
                "prefixes/src/lib.rt", "prefixes/specs/Lib.antt", "prefixes/proofs/Lib.antt",
                "prefixes/proofs/Invariants.antt"}


def coverage(ref, model):
    names = ("rows", "input", "rawZero", "duplicates", "wins", "generated",
             "output", "longest", "changes", "preserved")
    if any(ref[k] != model[k] for k in names):
        raise ValueError("Reference and independent model disagree")
    if (ref["input"] - ref["rawZero"] - ref["duplicates"] - ref["wins"] + ref["generated"]
            != ref["output"] or ref["longest"] != 178 or len(ref["byPrefix"]) != 11
            or min(ref["byPrefix"]) < 1 or sum(ref["byPrefix"]) != ref["rows"]):
        raise ValueError("Invalid spell accounting or prefix coverage")
    for probe, before, after in (("dedupe", [1, 1], [1]), ("sort", [2, 1], [1, 2])):
        original, weak = ref["combats"][probe]
        if (original["sourceRounds"] != before or weak["sourceRounds"] != after
                or original["slots"] != ["mob_spell_spark"] * len(after)
                or original["slots"] != weak["slots"]):
            raise ValueError(f"Different input order or rotation in {probe}")
        outcomes = [(x["kind"], x["outcome"], x["rounds"], x["hp"], x["draws"]) for x in (original, weak)]
        if outcomes != [("heal_self", "defeat", 3, [0, 14], 14), ("damage_spell", "victory", 2, [8, 0], 14)]:
            raise ValueError(f"Different action or battle in {probe}")
    return [f"| {label} | {model[key]:,} |" for key, label in (
        ("input", "Original entries"), ("rawZero", "Invalid rounds removed"),
        ("duplicates", "Later base entries at the same round removed"),
        ("wins", "Base winners replaced by a generated spell"),
        ("generated", "Generated spells added"), ("output", "Returned entries"),
        ("changes", "Lists changed"), ("changed_without_generated", "Lists changed without a generated schedule"),
        ("keep_last_changes", "Lists affected by keeping the last duplicate instead"),
        ("after_100", "Returned entries beyond round 100"))]


if __name__ == "__main__":
    run(HERE, GRIDS, DEPENDENCIES, 20000, 31003674559398, coverage)
