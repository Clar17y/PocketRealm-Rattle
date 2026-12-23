from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("bd47d3b3e7a319ef9497b6ce593dc04c2312ec1915317aa15ef8ff4757092577",
                "5ad659e13355698b7b461f0c9c895f8f31094a7c73aef3326a28cc9af7ad2045"),
    "shuffled": ("606ad2673e267c6ef27d2a0f977267127662a68e35514e0008d25bba44568080",
                 "bbbba71c21b241d053ce9ab5c18b0859bea2ad68f6178d8180092197bbc4e891"),
}

if __name__ == "__main__":
    benchmark("roulette", "bet", 120000, 50122215, GRIDS,
              ["inventory/pinned.mjs"])
