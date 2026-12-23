from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("55ea8b9ce2b97e60502c27bddca89507981bf1a93af8e71c26b6dfccceb333b1",
                "73d35cb41feea958fbf7b8023e5e3e2eab16765ee45bb11ec6d43c068de5d38a"),
    "shuffled": ("f244a737ccc03c3800aeaf44c68f91f8a5de0b8b95ecd94fbe51d0a517022036",
                 "b8f6adfff22e772e5485786427057dc27e5bf849dcf2a091989301249b048a83"),
}

if __name__ == "__main__":
    benchmark("actions", "choose", 160000, 3056695, GRIDS,
              ["inventory/pinned.mjs", "threat/game.mjs", "measure/combat.mjs", "actions/proofs/Invariants.antt"])
