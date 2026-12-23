"""Rebuild the historical curves rule in a temporary Bazel package."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from historical import reproduce

SNAPSHOT = "b6709e189c1cd1712f3049779c4aa68bd9351227"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, default=ROOT, help="Git checkout containing the original snapshot")
    reproduce(parser.parse_args().history, SNAPSHOT, "curves", "scores", 2017, 1)
