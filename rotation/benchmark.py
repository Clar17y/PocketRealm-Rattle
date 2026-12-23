from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("e62ab19994af967f1e52bc3755281dfb315c310a892ea6bdf3635caae2c64c77",
                "8d613862bd746fffe4544ac46144cfb0b0edbda6fa49935765f782bf85323522"),
    "shuffled": ("04eeff5152a06b77489d2a705a60572caddd29b4f83f803bfd8a1cf9cdffeea7",
                 "f8c784462e0e66f425a26da9775f5e35d555ebd41f2b20c8c22a2581c0000f3b"),
}

if __name__ == "__main__":
    benchmark("rotation", "build", 8192, 94585577480179, GRIDS,
              ["inventory/pinned.mjs", "threat/game.mjs", "measure/combat.mjs", "rotation/proofs/Invariants.antt", "templates/proofs/Invariants.antt", "templates/BUILD.bazel", "templates/src/lib.rt", "templates/specs/Lib.antt", "templates/proofs/Lib.antt", "damage/BUILD.bazel", "damage/src/lib.rt", "damage/specs/Lib.antt", "damage/proofs/Lib.antt"])
