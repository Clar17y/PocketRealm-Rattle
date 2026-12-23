from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("103eff550e5eb79318b26a130e02aa1a87957901c316a475509bf2fd819f38f9",
                "592ed59d1ced6f1d4914e82cafe74c1ff6c6d354fce433922d018d02db29da5f"),
    "shuffled": ("4e4b12aee4bdefb7eb2f68353a518d944d4e4015984127fec67ed73912fad2ad",
                 "e42b919bc05fc4bf953c5e779f30399654fc75dfb5dc89d1ffe442064fc58462"),
}

if __name__ == "__main__":
    benchmark("spawns", "pick", 100000, 540403, GRIDS,
              ["inventory/pinned.mjs", "spawns/proofs/Invariants.antt"])
