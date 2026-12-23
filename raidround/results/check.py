"""Check both group totals, draw alignment, saved timing tables and the example."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
sys.path.insert(0, str(HERE))
from check_kernel import run
from flow import svg

GRIDS = {
    "ordered": ("9252ed4c2486363f47f8be2aa929cc44b35e362af65e1ee3058ef3ecc5c4182d",
                "aee3087b24eb5968732bd90a30d09ebb8ac93fa18e4d540ddfca20f36c1ef676"),
    "shuffled": ("d1f1183c5fd97d60f414fadf149a6b1a00722c53922901b5cf4862cd43585c69",
                 "249a640f8813e37f9852895217ee1190083957e11ecf97534cf945cc0a86bf7f"),
}

EXTRA = {"measure/party.mjs", "measure/combat.mjs", "threat/game.mjs",
         "raidround/proofs/Invariants.antt"}
for dep in ("actions", "boss", "healing", "raid", "support", "threat"):
    EXTRA.update(f"{dep}/{f}" for f in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
    if dep not in ("boss","raid"):
        EXTRA.add(f"{dep}/proofs/Invariants.antt")


def coverage(ref, model):
    for key in ("rows","players","enemies","response","hitCalls","damageCalls","critCalls","changes","checksum"):
        if ref[key] != model[key]:
            raise ValueError(f"Different {key} in game and model")
    if (len(ref["response"]) != 6 or min(ref["response"]) < 1
            or sum(ref["response"]) != ref["enemies"] or sum(ref["actions"]) != ref["players"]
            or ref["damageCalls"] != ref["response"][5] + ref["critCalls"]
            or ref["hitCalls"] > ref["players"] + ref["enemies"]
            or ref["examples"]["capacity"]["out"][:2] != [8, 8]
            or ref["examples"]["capacity"]["out"][7:10] != [16, 16, 8]):
        raise ValueError("Incorrect group or callback accounting")
    summary = ref["contrast"]
    numeric = model["contrast"]
    if {k:v for k,v in summary.items() if k != "examples"} != numeric:
        raise ValueError("Pin comparisons differ")
    if numeric["groups"] != 24000 or numeric["rows"] != 3*numeric["groups"]:
        raise ValueError("Wrong number of aligned experiments")
    if numeric["sameAlive"] != numeric["alignedAlive"] or numeric["alignedLosses"] != 0:
        raise ValueError("Different survival totals or a lost aligned comparison")
    pairs = []
    for k, label in (("same","Same sequence"), ("aligned","Same enemy rolls")):
        alive, saved, lost = (numeric[k+s] for s in ("Alive","Saves","Losses"))
        if numeric["baselineAlive"] + saved - lost != alive:
            raise ValueError("Incorrect paired outcome deltas")
        pairs.append(f"| {label} | {numeric['baselineAlive']:,} | {alive:,} | {saved:,} | {lost:,} |")
    examples = summary["examples"]
    if [(e["first"],e["second"]) for e in examples] != [(499,499),(499,500),(500,499),(500,500)]:
        raise ValueError("Incomplete paired example")
    case = examples[1]
    if [(r["id"],r["calls"],r["physical"],r["magic"],r["remaining"]) for r in case["runs"]] != [
            (6592, "HDH", 1, 0, 9), (6593, "HD", 0, 10, 0), (6594, "H", 0, 0, 10)]:
        raise ValueError("Different directed result")
    if (HERE / "rolls.svg").read_bytes() != svg(case).encode():
        raise ValueError("Illustration differs from the recorded run")
    labels = ("Dead before acting", "Pinned", "No target", "Blocked", "Missed", "Hit")
    counts = [f"| {label} | {value:,} |" for label, value in zip(labels, ref["response"], strict=True)]
    return pairs + counts


if __name__ == "__main__":
    run(HERE, GRIDS, EXTRA, 8192, 6747144171974, coverage)
