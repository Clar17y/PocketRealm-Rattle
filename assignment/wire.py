"""Probability endpoints use numerical comparisons, while masks must fit the layout."""
from pathlib import Path
import subprocess

WORKER = Path(__file__).resolve().parents[1] / "bazel-bin/assignment/replay/replay"
ONE = 0x3ff0000000000000
NEG_ZERO = 1 << 63
NAN = 0x7ff8000000000000


def run(mode, fields):
    return subprocess.run([WORKER, mode], input=("\t".join(map(str, fields))+"\n").encode("ascii"),
                          capture_output=True, timeout=10)


def check(mode, valid, expected, bad):
    result = run(mode, valid)
    if result.returncode or result.stdout != expected:
        raise ValueError(f"Incorrect {mode} positive control")
    cases = [valid[:-1], valid+[0]]
    for i, v in bad:
        row = valid.copy()
        row[i] = v
        cases.append(row)
    for row in cases:
        rejection = run(mode, row)
        if not rejection.returncode or rejection.stdout:
            raise ValueError(f"Bad {mode} row succeeded or returned output: {row}")
    return len(cases)


if __name__ == "__main__":
    layout = [1, 3, 1, 0, 2, 0]
    count = check("site", [*layout, 0, NEG_ZERO], b"1\t4\t2\t4\t0\t1\t1\n",
                  [(0, 2), (1, 5), (2, 19), (5, 1), (6, 8), (6, "+1"), (7, ONE), (7, NAN),
                   (7, NEG_ZERO+1)])
    count += check("raw", [*layout, 0, ONE, NEG_ZERO, 0, 0, NEG_ZERO], b"1\t4\t0\t1\t1\t0\t1\t2\n",
                   [(6, ONE+1), (6, NEG_ZERO+1), (7, NAN), (7, ONE+1), (8, ONE), (9, NEG_ZERO+1),
                    (10, 1 << 64), (11, NAN)])
    print(f"PASS two endpoint examples and {count} rejected rows")
