from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from phase_benchmark import benchmark

GRIDS = {
    "ordered": ("6c294739565d197727b20b723c9c97ee6c7fcde20c758343a03d333c25fa9def",
                "aece6a7e9e730c281b1ee2016af68d629fbb7ad990abf5e00b270497fc259f18"),
    "shuffled": ("4fecb176508ce802e9315a354e5cc505e6f82d4cdca38150217df04298628a44",
                 "60bfb32733b470f114011aaecec43bf9cb8fa9720b51cd13fdb4f294abbca836"),
}


if __name__ == "__main__":
    benchmark("expedition", "rooms", "layout", 24000, 3328573, GRIDS,
              ["rooms/proofs/Invariants.antt"])
