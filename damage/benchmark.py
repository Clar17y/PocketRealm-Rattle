from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("c0dc542296f48f576a4fb3ffeddbb8f4544b018d5e961eb7a0f9f21af4f27be9",
                "ec4d84f58b3663a0d650002c7b7c92dbc7a08a84f6bab10076670451c64948f0"),
    "shuffled": ("818111b66f9e76c1d362661d7002a3d15324b2a033eb2e82c01926343e0895f9",
                 "b2d5d1b8e19f7c8171907fb5a908d6d70152860f994207ebfa8e304e8a3a72d7"),
}

if __name__ == "__main__":
    benchmark("damage", "strike", 200000, 707424773190494, GRIDS,
              ["inventory/pinned.mjs", "threat/game.mjs", "measure/combat.mjs"])
