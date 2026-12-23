from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("34757506362bc781a7f9a4615a7d390128dd3542328e559a2198807fe268a1b9",
                "50313d3bbcd6782d942c8ccae5b47f92c75840d7350c70a3e477ff42df48246b"),
    "shuffled": ("af7d8469cb209b83f2bfd7f2b2d9d7121e5ce61d29805167e349594d93f29640",
                 "bd46523062fa1d265ef6b3faf7f4786be1f21d45157256db56cdfe21051ad343"),
}

if __name__ == "__main__":
    benchmark("accuracy", "hit", 200000, 932308358592981, GRIDS,
              ["inventory/pinned.mjs", "threat/game.mjs", "measure/combat.mjs"])
