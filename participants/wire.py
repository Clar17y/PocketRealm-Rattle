"""Challenge the distinction between a rejected wire row and a total library call."""
from pathlib import Path
import subprocess

WORKER = Path(__file__).resolve().parents[1] / "bazel-bin/participants/replay/replay"


def run(row, mode="party"):
    data = ("\t".join(map(str, row)) + "\n").encode("ascii")
    return subprocess.run([WORKER, mode], input=data, capture_output=True, timeout=10)


def party(members=1, slots=1, effects=1):
    stats = [1, 10, 100, 50, 100, 5, 100]
    slot = [0, 0, 0, 2, 1, 0, 0, 0, 0, 0, 0]
    actor = [*stats, *([0] * 7), slots, effects, *(slot * slots), *([1] * effects)]
    return [1, members, *(actor * members)]


def main():
    good = party()
    sample = run(good)
    if sample.returncode or sample.stdout != b"1\t1\t2\t0\t2\t2\t2\t0\t0\n":
        raise ValueError("Valid control failed")
    # Include the complete payload for bad counts so truncation cannot explain rejection.
    cases = [party(33), party(slots=0), party(slots=65), party(effects=65), good[:-1], good + [0]]
    for i, value in ((0, 2), (2, 0), (2, 2**32), (2, "+1"), (3, 1000001), (9, -1),
                     (18, 9), (19, 3), (20, 101), (21, 0), (21, 1), (25, 1), (29, 512)):
        row = good.copy()
        row[i] = value
        cases.append(row)
    for i, row in enumerate(cases):
        result = run(row)
        if not result.returncode or result.stdout:
            raise ValueError(f"Bad participant row {i} succeeded or produced output")
    result = run([1, 1], "fallback")
    if not result.returncode or result.stdout:
        raise ValueError("Bad fallback row succeeded or produced output")
    print(f"PASS {len(cases) + 1} malformed or out-of-range rows refused")


if __name__ == "__main__":
    main()
