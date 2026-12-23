from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("04d670c67e2752a99e00c132d9cc3518f35e968e351f355f829c5c6d1956358b",
                "eda9f34156162138c9d57468be1b207037d5fec92eaf64676370617313b36499"),
    "shuffled": ("b13a4a683bd2c08abc5b26664ea6daf737aab5e3f953a21fbbdd12962e8bbd1c",
                 "fe72f2bc8ee6b4b9bf77f2d69eae5f6ffe8abb6a9581763dc696a094e6775499"),
}

if __name__ == "__main__":
    benchmark("accrual", "time", 200000, 316772886148198, GRIDS,
              ["inventory/pinned.mjs", "bank/game.mjs"])
