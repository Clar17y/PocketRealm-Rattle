from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("9f34f3933205cbefeb445e807ef70a6b573c0bdb9d987a3b75ba6de8ec598ff1",
                "5de2e9e2feb4d9833bb1603134fb5a75b5d385b47082a1e82e15d2a8d7e84174"),
    "shuffled": ("d4d474511581627063c3b24da5c77ed3a4c2034eb7243dc626d7c8a0853a78c8",
                 "4c894cc4e341ef20b741fa91feba951a3f8ee97460c78e1153f8ad5f974dfb74"),
}

if __name__ == "__main__":
    benchmark("boss", "round", 24000, 661928085, GRIDS,
              ["inventory/pinned.mjs", "measure/combat.mjs", "threat/game.mjs", "actions/BUILD.bazel", "actions/src/lib.rt", "actions/specs/Lib.antt", "actions/proofs/Lib.antt", "actions/proofs/Invariants.antt", "damage/BUILD.bazel", "damage/src/lib.rt", "damage/specs/Lib.antt", "damage/proofs/Lib.antt", "support/BUILD.bazel", "support/src/lib.rt", "support/specs/Lib.antt", "support/proofs/Lib.antt", "support/proofs/Invariants.antt", "threat/BUILD.bazel", "threat/src/lib.rt", "threat/specs/Lib.antt", "threat/proofs/Lib.antt", "threat/proofs/Invariants.antt"])
