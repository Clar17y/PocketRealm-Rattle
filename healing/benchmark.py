from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from phase_benchmark import benchmark

GRIDS = {
    "ordered": ("db2a7e66d6d09594e370cceca20c66dda6f6dee38cc6d6fe26479a625e39ca52",
                "225e714d6f5bc22c494fe4e6991dd910ed14afa5650b419ad09e9b96b2b1a43e"),
    "shuffled": ("b20a39bfebcfcc350a556077bd1deb83dabdd9e53fa71dc4e94e74631e34ba83",
                 "f860bca704fab53a5b07aa12c60e6277230a640ddd238a951d71986a70fa9fcb"),
}


if __name__ == "__main__":
    benchmark("support", "healing", "group", 30000, 975498089, GRIDS,
              ["measure/combat.mjs",
               "threat/game.mjs",
               "support/proofs/Invariants.antt",
               "healing/proofs/Invariants.antt"])
