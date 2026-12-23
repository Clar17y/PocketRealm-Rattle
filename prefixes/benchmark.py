from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("a4d1a15a00cb36ce6b24297864628d7799d74a8dfc6daedb6a0da2e3f8f8a5cf",
                "f196840f579fcd85e78aec68968ebb29be68fb4f6282378f1bcee4df31965594"),
    "shuffled": ("0af4c25fa6b6f3d3db721f3e0bf765038b76132935c4331157ef1e9383e0e8cd",
                 "164827a218f077949a194c48d99860ac02a5443747ce947a85da01bf95efd2f5"),
}

if __name__ == "__main__":
    benchmark("prefixes", "stats", 100000, 128144294197866, GRIDS,
              ["inventory/pinned.mjs", "prefixes/proofs/Invariants.antt"])
