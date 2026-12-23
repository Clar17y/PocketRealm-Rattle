from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("6a3ab90d0a2e0caa860129ac2cd6669ab2a82290062764cf58efbf58db9698eb",
                "c9e87ec5e130168ff416a8a03bd9a9eb82a6f632d886eaaca1b2a33b9aad4ea2"),
    "shuffled": ("5231cfcd2afbf3c6fb302445535ea357ebaf7b3ab2aa4ae4adf95e254e063273",
                 "c9a50ed9c475f5dc8e275a102386a5d9199d9b7db626fd1dc37248eeb5aae301"),
}

if __name__ == "__main__":
    benchmark("curves", "estimate", 100000, 1400401225443675, GRIDS,
              ["inventory/pinned.mjs", "accuracy/game.mjs", "exploration/game.mjs", "measure/combat.mjs", "threat/game.mjs", "accuracy/BUILD.bazel", "accuracy/src/lib.rt", "accuracy/specs/Lib.antt", "accuracy/proofs/Lib.antt", "exploration/BUILD.bazel", "exploration/src/lib.rt", "exploration/specs/Lib.antt", "exploration/proofs/Lib.antt", "power/BUILD.bazel", "power/src/lib.rt", "power/specs/Lib.antt", "power/proofs/Lib.antt"])
