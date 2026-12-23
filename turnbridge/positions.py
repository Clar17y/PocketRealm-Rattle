"""Lengthen the original warm sequence without changing the measured service driver."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess

import timing

HERE = Path(__file__).resolve().parent
SAMPLES = 64
ORDER = [mode for group in timing.PERMUTATIONS for mode in group]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run():
    worker = Path(os.environ["RATTLE_TURN_WORKER"])
    if (not worker.is_absolute() or digest(worker) != digest(Path(str(worker) + ".verdict"))
            or os.path.lexists(str(worker) + ".verdict.axioms")):
        raise ValueError("Expected the checked worker")
    binary = digest(worker)
    node = subprocess.check_output(["node", "--version"], text=True).strip()
    runs = []
    for mode in ORDER:
        env = {"PATH": os.environ["PATH"], "TZ": "UTC", "LC_ALL": "C.UTF-8",
               "RATTLE_TURN_WORKER": str(worker)}
        if mode != "original":
            env["RATTLE_TURN_MODE"] = mode
        raw = subprocess.check_output(["node", "benchmark.mjs", "--child", "warm", mode,
                                       str(timing.WARM_WARMUPS_PER_CHILD), str(SAMPLES)],
                                      cwd=HERE, env=env, timeout=120)
        runs.append({"mode": mode, **timing.loads_strict(raw.decode())})
    if digest(worker) != binary:
        raise ValueError("Worker changed during trial")
    return {"node": node, "worker_sha256": binary, "warmups": timing.WARM_WARMUPS_PER_CHILD,
            "runs": runs}


def summarize(data, worker):
    if (data["node"] != timing.EXPECTED_NODE or data["worker_sha256"] != worker
            or timing._exact_int(data["warmups"], "warmups") != timing.WARM_WARMUPS_PER_CHILD
            or len(data["runs"]) != len(ORDER)):
        raise ValueError("Unexpected runtime, worker or run plan")
    groups = {mode: [] for mode in timing.MODES}
    for mode, row in zip(ORDER, data["runs"]):
        timing._check_run_common(row, mode, mode)
        samples = row["durations_ns"]
        if len(samples) != SAMPLES or any(type(ns) is not int or ns <= 0 for ns in samples):
            raise ValueError("Invalid sample count or duration")
        groups[mode].append(samples)
    lines = []
    for start, end in ((1, 1), (2, 2), (3, 8), (9, 16), (17, 32), (33, 48), (49, 64)):
        label = str(start) if start == end else f"{start}–{end}"
        values = [median(ns for row in runs for ns in row[start-1:end]) / 1e6
                  for runs in groups.values()]
        lines.append(f"| {label} | " + " | ".join(f"{x:.3f}" for x in values) + " |")
    return lines


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.run:
        data = run()
        summarize(data, data["worker_sha256"])
        print(json.dumps(data, indent=2))
    else:
        data = timing.loads_strict((HERE / "results/positions.json").read_text())
        expected = timing.loads_strict((HERE / "results/build.json").read_text())["worker_sha256"]
        print(*summarize(data, expected), sep="\n")
