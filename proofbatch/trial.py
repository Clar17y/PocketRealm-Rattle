"""Time one run of the same 21 world-boss faults, including diagnostic checks."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bossround.controls import FAULTS, goals
from batch import reject_batch
from diagnostics import challenge_logs

MODES = {"serial": (True, 3), "one": (False, 1), "three": (False, 3)}


def inputs():
    paths = ["proofbatch/trial.py", "bossround/controls.py", "bossround/BUILD.bazel",
             "measure/batch.py", "measure/diagnostics.py", "measure/mutations.py"]
    for name in ("src", "specs", "proofs"):
        paths.extend(p.relative_to(ROOT).as_posix() for p in (ROOT / "bossround" / name).rglob("*")
                     if p.is_file())
    return {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in sorted(paths)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    mode = parser.parse_args().mode
    serial, jobs = MODES[mode]
    hashes = inputs()
    start = perf_counter_ns()
    with redirect_stdout(sys.stderr), TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        reject_batch(Path(tmp), "bossround", FAULTS, goals, jobs=jobs, serial=serial)
        challenge_logs(ROOT / "ordered/bossround/controls", FAULTS, goals)
    elapsed = perf_counter_ns() - start
    if inputs() != hashes:
        raise ValueError("Sources changed during trial")
    print(json.dumps({"mode": mode, "wall_ns": elapsed, "faults": list(FAULTS),
                      "source_sha256": hashes}, indent=2))


if __name__ == "__main__":
    main()
