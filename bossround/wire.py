"""Exercise an invalid input field at a time and both sides of the hit cutoff."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "bazel-bin/bossround/replay/replay"


def send(row):
    return subprocess.run([WORKER, "round"], capture_output=True, timeout=10,
                          input=("\t".join(map(str, row)) + "\n").encode("ascii"))


def main():
    half = 0x3fe0000000000000
    one = 0x3ff0000000000000
    # One player able to attack, an ordinary die, an unknown manual target and no reply.
    row = [1,1,1000000,10000,8,100,1000,20,0,1,200,200,1,2,1000000000,3,10,half,1000,1]
    outputs = {}
    for bits in (0, 1 << 63, 1, half-1, half, half+1, one-1):
        trial = row.copy()
        trial[17] = bits
        result = send(trial)
        hit = int(bits < half or bits == 1 << 63)
        words = list(map(int, result.stdout.split()))
        if (result.returncode or len(words) != 29 or words[6:11] != [1,1,hit,hit,0]
                or words[13:15] != [hit,hit] or words[22] != 1000001):
            raise ValueError(f"Unexpected cutoff outcome for {bits}")
        outputs[bits] = words
    if outputs[0] != outputs[1 << 63]:
        raise ValueError("Signed zeros disagree")
    invalid = [row[:-1], row + [0], row[:1] + [9] + row[2:6] + row[6:]*9]
    for pos, value in ((0,"01"), (0,2), (0,2**64), (1,0), (2,0), (2,1000001),
                       (3,0), (3,10001), (4,9), (5,0), (5,101), (6,1001), (7,-1),
                       (8,101), (9,14), (10,201), (11,201), (12,2), (13,3),
                       (14,1000000001), (15,4), (16,0), (16,21), (17,one),
                       (17,0x8000000000000001), (17,0x7ff0000000000000),
                       (17,0x7ff8000000000001), (17,2**64), (18,0), (18,1001), (19,2), (19,"+1")):
        trial = row.copy()
        trial[pos] = value
        invalid.append(trial)
    for i, trial in enumerate(invalid):
        result = send(trial)
        if not result.returncode or result.stdout:
            raise ValueError(f"Invalid request {i} produced output or exited normally")
    print(f"PASS signed zero and hit boundaries, {len(invalid)} invalid requests")


if __name__ == "__main__":
    main()
