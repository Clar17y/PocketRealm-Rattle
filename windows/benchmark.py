from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("aeea282400663f79a5521a2aa2b9cb7c54fe06415a888879b898c524703d717d",
                "a62ba156e9b68bb374ce66aeedb09d993072eb82fe22d1953e38ebe8b960ea6f"),
    "shuffled": ("3dcbc8d177e013e4ba8354585dd0ea233c4d15f3e2982c5806c1bea50b1d8712",
                 "ddff14683c41dbda132a22108f8f45671a0345ec671954795705358453ebe9c1"),
}

if __name__ == "__main__":
    benchmark("windows", "grants", 12000, 119155793992502, GRIDS,
              ["inventory/pinned.mjs", "progression/BUILD.bazel", "progression/src/lib.rt", "progression/specs/Lib.antt", "progression/proofs/Lib.antt", "progression/proofs/Invariants.antt", "windows/proofs/Invariants.antt"])
