"""Check both wire formats, extreme lengths, invalid flags and refused buffers."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/rotation"
WORKER = ROOT / "bazel-bin/rotation/replay/replay"


def line(words):
    return ("\t".join(map(str, words)) + "\n").encode("ascii")


def run(mode, data):
    return subprocess.run([WORKER, mode], input=data, capture_output=True, timeout=15)


def main():
    for mode, count in (("id", 134), ("build", 7)):
        # The first rows include every ASCII byte or all targeted converter cases,
        # ending with the full 128-source, 256-byte name and 256-slot request.
        def prefix(kind):
            with (DATA / f"{mode}.{kind}").open("rb") as source:
                return b"".join(next(source) for _ in range(count))

        result = run(mode, prefix("in"))
        if result.returncode or result.stdout != prefix("expected"):
            raise ValueError(f"Failed {mode} boundary cases")

    header = [1, 1, 2, 10, 0, 3, 1, 5, 1, 1, 1, 1, 1, 7, 0, 0, 1, 1]
    spell = [1, 1, 65, 8, 1, 2, 2, 3, 0, 1]
    words = header + spell
    if run("build", line(words)).returncode:
        raise ValueError("Control request failed")
    invalid = [("id", line(row)) for row in ([1], [1, 1, 128], [1, 2, 65], [1, 0, 0],
                                             [1, 257, *([65] * 257)], [0, 0])]
    invalid.extend(("build", data) for data in (line(words)[:-1], line(words[:-1]), line(words + [0]),
                                                line(header[:15] + [128, 1, 1] + spell * 129)))
    for i, bad in ((0, "01"), (0, 2), (1, 2**32), (2, -1), (3, 1000001), (4, 2),
                   (6, 2), (12, ""), (14, 2), (17, 257), (18, 257), (19, 257), (20, 128),
                   (21, 1000001), (22, 2), (23, 1000001), (24, 3), (25, 5), (26, 2**64),
                   (26, 0x7ff0000000000000), (26, 0xfff8000000000001),
                   (26, 0x412e848000000001), (27, 1000001)):
        altered = words.copy()
        altered[i] = bad
        invalid.append(("build", line(altered)))
    for i, (mode, data) in enumerate(invalid):
        result = run(mode, data)
        if not result.returncode or result.stdout:
            raise ValueError(f"Invalid {mode} case {i} accepted or produced output")
    print(f"PASS boundary cases and {len(invalid)} malformed requests")


if __name__ == "__main__":
    main()
