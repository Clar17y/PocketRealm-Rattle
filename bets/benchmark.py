from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("2a5b1b9219a85e4286145bace575e50fdcf9982b5f75a08c0006f86bd8882c83",
                "7102f6d504b174e93ec8d3a1b0e5b03492518bc304029b1a95067757347e0dde"),
    "shuffled": ("2a4133fbb04bf37eec422e2559745e0963e6cf65455da781de5ab144d67a38f8",
                 "06613bf1cfd85f4441179c2b19960aedb29df4d0d2fdbe0c657e9e3476a784d5"),
}


if __name__ == "__main__":
    benchmark("bets", "value", 120000, 342999, GRIDS,
              ["inventory/pinned.mjs",
               "roulette/game.mjs",
               "roulette/BUILD.bazel",
               "roulette/src/lib.rt",
               "roulette/specs/Lib.antt",
               "roulette/proofs/Lib.antt",
               "numerals/BUILD.bazel",
               "numerals/src/lib.rt",
               "numerals/specs/Lib.antt",
               "numerals/proofs/Lib.antt",
               "numerals/proofs/Invariants.antt",
               "bets/proofs/Invariants.antt"])
