from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("e0834f3fb64daf0233004bb3d3bb360602d550cd38a125162032a670c893aad9",
                "5e2a4d25846728701e59284e89d6f768a2c827450a5b132fbf3be758ada08c4c"),
    "shuffled": ("d3e4e32be7ed4609f994dbb6615df192eccf541de5cc803d319540ab0777f621",
                 "d4bbf3ca2194530b4d0bb1f474997cf78d672db1e3f32c70de0c980d0060351b"),
}

if __name__ == "__main__":
    benchmark("rarity", "forge", 200000, 617795313332871, GRIDS,
              ["inventory/pinned.mjs", "rolls/game.mjs"])
