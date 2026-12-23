from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("68df170f6dc3f675486036e98881d47e231e01db204f073a1f37d1312913019a",
                "8e94af69a0eae4553a3f85a699d6c801abed4748e098b5bde6ad6273962f277c"),
    "shuffled": ("8d7a8e35b317d29ededb578d15355695a3c15a055d40f2268f2545b868821106",
                 "ae66e091ad17856202ee84b2664fcbbf5a669e0257d8a84ac387f9c9f2c7fe6b"),
}

if __name__ == "__main__":
    benchmark("resources", "rest", 362994, 912243599654445, GRIDS, ["inventory/pinned.mjs"])
