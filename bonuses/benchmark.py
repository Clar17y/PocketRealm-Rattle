from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("31001eec9eda99ed13956f02096c6a45bd6315fda0614585bc69676898fe0f85",
                "d2050f2f256dc029a4a45f938e12c90a691f7c740913384d6e312551cc02af2b"),
    "shuffled": ("b65710069aad8056d9c720a7c5f4337c2d8e0438ada619097316422ab8591945",
                 "e776c61a28fa7911b956ef77cc31cc9e2791484714f03c0facc7d836a59d8b74"),
}

if __name__ == "__main__":
    benchmark("bonuses", "bonus", 100000, 472470474540605, GRIDS,
              ["inventory/pinned.mjs", "rolls/game.mjs"])
