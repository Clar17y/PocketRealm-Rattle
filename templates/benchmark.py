from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("f9b920ce868d98a98718d39642b246fc9410793835c2d45e856b34e46b1ce971",
                "5a599466729bb4c68318383c945239338590c9a935936eb5a73cf8081a7de655"),
    "shuffled": ("523699cb5b40fb50bade9e20902f2a8815c9c3531237476b4aa3c36783d1528d",
                 "7d69b63b07cf42cb63f07fa9cf3ba99e9cf420651f1b562c5c85353e3bd8a94d"),
}

if __name__ == "__main__":
    benchmark("templates", "definition", 60000, 38813637453162, GRIDS,
              ["inventory/pinned.mjs", "threat/game.mjs", "measure/combat.mjs", "templates/proofs/Invariants.antt", "damage/BUILD.bazel", "damage/specs/Lib.antt", "damage/src/lib.rt", "damage/proofs/Lib.antt"])
