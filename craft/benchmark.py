from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("2f28a6f42688129b25c2a20fef18081dcffafc3b0581c8baa20c3b008bba2414",
                "29c6e209a2c6eb062ec83f01aa49b08a1431357b91f574f9cdad8b533fb714ee"),
    "shuffled": ("6980606e8dc21dd87d6aa5ab9cbf3846c543689c6c542648bbcec5719aea257f",
                 "c3641e3e3134916979934a08c645dba51954c31bc7644e5cf37cb3b889f07cfe"),
}

if __name__ == "__main__":
    benchmark("craft", "chain", 100000, 711688648157091, GRIDS,
              ["inventory/pinned.mjs", "rolls/game.mjs", "bonuses/game.mjs", "bonuses/BUILD.bazel", "bonuses/src/lib.rt", "bonuses/specs/Lib.antt", "bonuses/proofs/Lib.antt", "rolls/BUILD.bazel", "rolls/src/lib.rt", "rolls/specs/Lib.antt", "rolls/proofs/Lib.antt", "rolls/proofs/Invariants.antt", "accuracy/BUILD.bazel", "accuracy/src/lib.rt", "accuracy/specs/Lib.antt", "accuracy/proofs/Lib.antt"])
