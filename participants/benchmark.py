from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("5943b6609acf5e7098959f1dd6e4d9f4652c68421df5a979fb7b73f87137bbf4",
                "44ca5e3dc79afe63673d10e40f3eec965f49d9cd716c91dee6ba01692ddc200d"),
    "shuffled": ("b6d1e4268a73ceefc1e338c2fff5fedaccaa64cca8ba89d218caeb972d1c5bf1",
                 "860cfebce4cec9fee236c21c20118c77da6c432002977d7a061e3f255ed29dff"),
}

if __name__ == "__main__":
    benchmark("participants", "party", 20000, 30074570903, GRIDS,
              ["inventory/pinned.mjs", "measure/combat.mjs", "threat/game.mjs", "actions/game.mjs",
               "actions/BUILD.bazel", "actions/src/lib.rt", "actions/specs/Lib.antt",
               "actions/proofs/Lib.antt", "actions/proofs/Invariants.antt",
               "participants/proofs/Invariants.antt"])
