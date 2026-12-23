from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("488f60219c12578563ae625a48514414949f50b650c35856eeefb6eeb8f2fddb",
                "b11917bdadade9f54a36542c160e745aeb775fbe4d0c98154c58069ed45da4bc"),
    "shuffled": ("230c4dbe8dfefbf9c9865169c58e10abecfc23a430885cba36a6a76d1016427c",
                 "c50c520a415d0376764c1dbf087527fd6a0aa52bfbf9ae86204f7ab2938382ac"),
}

if __name__ == "__main__":
    benchmark("escape", "defeat", 200000, 455080741442134, GRIDS,
              ["inventory/pinned.mjs"])
