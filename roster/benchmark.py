from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("77166f23ae6a44ac805e48c5b281f2d17797b6d920f053049e8cd4c5881c3617",
                "610ce61afe112af56499cf49bb9327983d76cd84b13cf4834182c240bdf78ed4"),
    "shuffled": ("9a63be259cefc2a7766fdd0b82f7d56942819a0d736c7572f72b0db915902788",
                 "f4da4fcea9b10ab1902b9f3f05db5f5763f5bf912dfbf45201aa8d5f7e124b2b"),
}

if __name__ == "__main__":
    benchmark("roster", "trip", 50000, 178056738767569, GRIDS,
              ["inventory/pinned.mjs", "spawns/game.mjs", "spawns/BUILD.bazel", "spawns/src/lib.rt", "spawns/specs/Lib.antt", "spawns/proofs/Lib.antt", "spawns/proofs/Invariants.antt", "roster/proofs/Invariants.antt"])
