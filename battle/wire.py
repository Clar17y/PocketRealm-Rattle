"""Exercise both fighter blocks, the edge of the draw tape and output reuse."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/battle"
BIN = ROOT / "bazel-bin/battle/replay/replay"


def line(fields):
    return ("\t".join(map(str, fields))+"\n").encode("ascii")


def play(raw):
    return subprocess.run([BIN, "battle"], input=raw, capture_output=True, timeout=10)


def main():
    with (DATA / "battle.in").open("rb") as source, (DATA / "battle.expected").open("rb") as reference:
        inputs = [list(map(int, next(source).split())) for _ in range(9)]
        outputs = [list(map(int, next(reference).split())) for _ in inputs]
    if outputs[8][2] != 100 or outputs[0][2] != 1:
        raise ValueError("Expected a timeout and an immediate victory")

    def sequence(rows):
        return b"".join(line([i, *rows[j][1:]]) for i, j in enumerate((8, 0, 8, 1), 1))

    result = play(sequence(inputs))
    if result.returncode or result.stdout != sequence(outputs):
        raise ValueError("Alternating long and short traces changed the projection")
    first = inputs[0]
    duplicate = play(line(first) + line(first))
    if not duplicate.returncode or duplicate.stdout not in (b"", line(outputs[0])):
        raise ValueError("A second row with the first ID succeeded or changed the prefix")
    invalid = [b"", line(first[:-1]), line(first + [0])]
    edits = [(0, "01"), (0, 0), (0, 2**64), (21, 1000), (821, -1), (822, ""), (822, "+1")]
    for start in (1, 11):
        for offset, value in ((0, 0), (0, 101), (1, 101), (2, 101), (3, 31), (4, 101), (5, 101),
                              (6, 0), (7, 61), (8, 15), (9, 15)):
            edits.append((start + offset, value))
        row = first.copy()
        row[start+6:start+8] = [2, 1]
        invalid.append(line(row))
    for index, value in edits:
        row = first.copy()
        row[index] = value
        invalid.append(line(row))
    for i, request in enumerate(invalid):
        result = play(request)
        if not result.returncode or result.stdout:
            raise ValueError(f"Unexpected acceptance or output for malformed frame {i}")
    print(f"PASS long/short reuse and {len(invalid) + 1} invalid requests")


if __name__ == "__main__":
    main()
