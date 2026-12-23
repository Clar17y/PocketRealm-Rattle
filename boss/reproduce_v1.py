"""Rebuild the historical boss rule in a temporary Bazel package."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from historical import reproduce

SNAPSHOT = "25a9e3966e220a8b4bab19d4e8efd3c3d3317ac7"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, default=ROOT, help="Git checkout containing the original snapshot")
    reproduce(parser.parse_args().history, SNAPSHOT, "boss", "round", 183, 2817)
