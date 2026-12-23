from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("cc9cd12a160ac7f6ab89f51d0dc2ffe712c0826926b2c59a81d13121a1989ece",
                "5e6f76581a5d68b7467847bf7525ff5b32337e57f67a4e72eec7a047ea8da1b3"),
    "shuffled": ("462fe315c6269c68c62dc1f811fe8f3616a75866284e3c05b5d050c297b6f568",
                 "c308e6a56f23150a3411e4806ae4d4e71683014b5269e6b31624282a5fd0ace7"),
}

if __name__ == "__main__":
    benchmark("exploration", "tours", 4096, 1307279, GRIDS,
              ["inventory/pinned.mjs"])
