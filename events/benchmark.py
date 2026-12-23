from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("7cfc2eda51e9080ce40ea0144e21017408a37cc0d27f5efc6d3e86e03c5aa5bc",
                "cb83e11dfcfb7ef8015becbd1d7e53096622b331a63b926a0f223b4ac6ee6318"),
    "shuffled": ("99310721a4d7c498c0ea63d54501c32a31f965e0d5d9d1dfa9067bb1976f08b4",
                 "6d815e41cbf43a098898a1b06bb60f1c7d04e3f107fbb746fd8b24e69e287905"),
}

if __name__ == "__main__":
    benchmark("events", "gather", 160000, 499539683394, GRIDS,
              ["inventory/pinned.mjs", "events/proofs/Invariants.antt"])
