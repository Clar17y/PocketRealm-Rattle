from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "measure"))
from kernel_benchmark import benchmark

GRIDS = {
    "ordered": ("1180345c12b13bfe874399633b6e48e739600d8cc77d03f3dd6d56f6599efd7b",
                "4d1400ac402c66c351fecb33f7b2f112db01d06c0af2e0118e698bafe7ff9388"),
    "shuffled": ("b133f32141c90103b795523904cc322fb0e48ff2c9ac3560b396dccdfeeeb61a",
                 "c53236426e3611112d6ae9c83bdf0d7d2728be17b930c88e926e42eb2bd66943"),
}

if __name__ == "__main__":
    benchmark("chests", "rewards", 120000, 675010736535138, GRIDS,
              ["inventory/pinned.mjs"])
