from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from phase_benchmark import benchmark

GRIDS = {
    "ordered": ("050baea956453ed26d81d8996a48312483bbb00e5b1ac4d3a80b5b129da42b78",
                "e0f6b063a5d026144c417903f502df57c154a3fb528f4e0d0bd600bd5eab0d67"),
    "shuffled": ("9f365d987c424b930ccb377bc4276458a91d5de866c4697df8f36a935fab558c",
                 "22bb93f5eb7d25051a05a5e0cb826e6e90ea803d1b462b785efc6f3cd8fd5e0d"),
}


if __name__ == "__main__":
    benchmark("roles", "assignment", "site", 50000, 378906151, GRIDS,
              ["assignment/proofs/Invariants.antt"])
