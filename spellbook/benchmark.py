from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("cd862359592a1d98c5dcb66deff26caf309a5872ae67fc0b0729e74a43c9a881",
                "ed0ce288e8ed09313a5f83043682a2869043f218a6a915df1934d61a67e099a7"),
    "shuffled": ("e5ee4aac16b9fc57f9c1c7f973d37ee2849b8213d24966f157aee4ebb9ba3428",
                 "468a676904be8db0e4284a9edd3d5f26031be0a63c3e87e1b33c389f34d156c7"),
}

if __name__ == "__main__":
    benchmark("spellbook", "list", 20000, 31003674559398, GRIDS,
              ["inventory/pinned.mjs", "prefixes/game.mjs", "prefixes/BUILD.bazel", "prefixes/src/lib.rt", "prefixes/specs/Lib.antt", "prefixes/proofs/Lib.antt", "prefixes/proofs/Invariants.antt", "spellbook/proofs/Invariants.antt"])
