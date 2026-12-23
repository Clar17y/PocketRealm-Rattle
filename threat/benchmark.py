from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("1ca3777e9a4cd2c92f6fbad0a9d9996d8c84598bc89bba2005c7cca4b56f374c",
                "fe042493b1b70a2470c46b80c2afc8cdf9ffd3b6eb77de141848129322ab2146"),
    "shuffled": ("61a0bbf8204f5b38a12bbd55acca225c5d9dc1ce117f7e2a355dc6a05a4432a2",
                 "d43165293dff7ae46aea01739aeefd6e5246a4f4b8dbe772345572161fd55ff6"),
}

if __name__ == "__main__":
    benchmark("threat", "party", 100000, 305691475425967, GRIDS,
              ["inventory/pinned.mjs", "threat/proofs/Invariants.antt"])
