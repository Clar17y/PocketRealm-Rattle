from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from phase_benchmark import benchmark

GRIDS = {
    "ordered": ("c6f1c1102c583997a70aae39909e5f0175fdf2cec326aca5ebd47b2041b937fc",
                "cdeaaf570ba4a3fc040e844659b34753a2dfa634d277e6c67e57ac5bdaf6de45"),
    "shuffled": ("76572cd3550075198b309df98ee610615b63f0c2dff1922350004677dd17c6fb",
                 "3f155ffbb745264b0f361d165693a6bd4748b9745b1bda3bd51122979f068184"),
}

EXTRA = [
    "battle/proofs/Invariants.antt",
    "measure/combat.mjs",
    "threat/game.mjs",
    "actions/proofs/Invariants.antt",
    "damage/BUILD.bazel",
    "damage/src/lib.rt",
    "damage/specs/Lib.antt",
    "damage/proofs/Lib.antt",
    "actions/BUILD.bazel",
    "actions/src/lib.rt",
    "actions/specs/Lib.antt",
    "actions/proofs/Lib.antt",
]

if __name__ == "__main__":
    benchmark("duel", "battle", "battle", 2048, 30044506, GRIDS, EXTRA)
