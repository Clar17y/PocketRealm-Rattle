from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("df75361f002975557eb704c3f9936ccb4def4aaafbd11df7d0643182f9a4e2e2",
                "edfa84734df6a7f6d6f1d1e450f4463c8e8372ffabc872ea6c82d50c9bb2b290"),
    "shuffled": ("beedcca04bd7b63b0ea399440cd146f029690ff26c42234169b2e5d54512a5b6",
                 "a1cc262c8e78a60fedcfc1f090c556ae28ce2c78c0126a35bdaf7707289b4dc9"),
}

if __name__ == "__main__":
    benchmark("rolls", "roll", 240000, 3307324167197714, GRIDS,
              ["inventory/pinned.mjs", "rolls/proofs/Invariants.antt"])
