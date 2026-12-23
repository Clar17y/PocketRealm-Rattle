from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("9252ed4c2486363f47f8be2aa929cc44b35e362af65e1ee3058ef3ecc5c4182d",
                "aee3087b24eb5968732bd90a30d09ebb8ac93fa18e4d540ddfca20f36c1ef676"),
    "shuffled": ("d1f1183c5fd97d60f414fadf149a6b1a00722c53922901b5cf4862cd43585c69",
                 "249a640f8813e37f9852895217ee1190083957e11ecf97534cf945cc0a86bf7f"),
}

EXTRA = ["inventory/pinned.mjs", "measure/combat.mjs", "measure/party.mjs",
         "threat/game.mjs", "raidround/proofs/Invariants.antt"]
for dep in ("actions", "boss", "healing", "raid", "support", "threat"):
    EXTRA.extend(dep + "/" + f for f in ("BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt"))
    if dep not in ("raid", "boss"):
        EXTRA.append(f"{dep}/proofs/Invariants.antt")


if __name__ == "__main__":
    benchmark("raidround", "round", 8192, 6747144171974, GRIDS, EXTRA)
