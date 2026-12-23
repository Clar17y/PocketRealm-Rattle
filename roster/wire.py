"""Exercise malformed inputs and confirm the two roles of signed zero."""
from pathlib import Path
import subprocess

BINARY = Path(__file__).resolve().parents[1] / "bazel-bin/roster/replay/replay"
ONE = 0x3ff0000000000000
NEG_ZERO = 1 << 63
NAN = 0x7ff8000000000000


def call(row):
    data = ("\t".join(map(str, row))+"\n").encode("ascii")
    return subprocess.run([BINARY, "trip"], input=data, capture_output=True, timeout=10)


def main():
    # A zero draw picks the first zero weight. Multiplying a negative zero
    # by two must keep its sign in the retained output, even though the total is positive.
    row = [1, NEG_ZERO, NEG_ZERO, 2, 2, 0, 1, NEG_ZERO, 2, 2, NEG_ZERO, 1, ONE]
    control = call(row)
    expected = [1, 2, 2, ONE, 1, 1, 1, 1, NEG_ZERO, 2, ONE]
    if control.returncode or control.stdout != ("\t".join(map(str, expected))+"\n").encode("ascii"):
        raise ValueError("Valid signed-zero control failed")
    bad = [row[:-1], row+[0], [1,0,0,65,*[v for k in range(1,66) for v in (k,0)],0],
           [1,0,0,0,4097,*([1,0]*4097)]]
    for column, replacement in ((0,2), (1,NAN), (2,ONE), (2,NEG_ZERO+1), (4,1), (4,0),
                                (6,1000001), (7,NAN), (9,0), (10,NAN), (11,"+1"), (12,1<<64)):
        altered = row.copy()
        altered[column] = replacement
        bad.append(altered)
    for i, altered in enumerate(bad):
        result = call(altered)
        if result.returncode == 0 or result.stdout:
            raise ValueError(f"Bad trip row {i} succeeded or returned output")
    print(f"PASS signed zero control and {len(bad)} refused trip rows")


if __name__ == "__main__":
    main()
