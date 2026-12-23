"""Check both group boundaries, exact records, shared roll bounds and final LF."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/raidround"
BINARY = ROOT / "bazel-bin/raidround/replay/replay"


def line(words):
    return ("\t".join(map(str, words)) + "\n").encode("ascii")


def run(request):
    return subprocess.run([BINARY, "round"], input=request, capture_output=True, timeout=10)


def main():
    def sample(suffix):
        with (DATA / f"round.{suffix}").open("rb") as stream:
            rows = [list(map(int,next(stream).split())) for _ in range(5)]
        return b"".join(line([i, *rows[pos][1:]]) for i, pos in enumerate((4,2,0,1,3,4), 1))

    result = run(sample("in"))
    if result.returncode or result.stdout != sample("expected"):
        raise ValueError("Changed projection or stale state when reusing group buffers")

    player = [1000,100,100,1,1024,2,2,1000000000,3,0,1024]
    mob = [1000,1024,1,0,1024]
    row = [1,65535,1,1,*player,*mob,499,1,1,999,1024,0]
    valid = run(line(row))
    if valid.returncode or len(valid.stdout.split()) != 33:
        raise ValueError("Bad one-on-one control")
    invalid = [b"", line(row)[:-1], line(row[:-1]), line(row+[0]), line(row).replace(b"\n",b"\r\n"),
               line([1,1,9,1,*player*9,*mob,*([0,1,0]*10)]),
               line([1,1,1,9,*player,*mob*9,*([0,1,0]*10)])]
    changes = ((0,0),(0,"01"),(0,2**64),(1,0),(1,65536),(2,0),(3,0),(4,1001),(5,101),(6,101),
               (7,2),(7,3),(7,9),(7,10),(7,12),(8,1025),(9,3),(10,3),(11,1000000001),(12,4),
               (13,2),(14,1025),(15,1001),(16,1025),(17,2),(18,2),(19,1025),(20,1000),
               (21,0),(21,1025),(22,2),(23,-1),(24,""),(25,"+1"))
    for index, bad in changes:
        trial = row.copy()
        trial[index] = bad
        invalid.append(line(trial))
    for i, request in enumerate(invalid):
        result = run(request)
        if not result.returncode or result.stdout:
            raise ValueError(f"Malformed request {i} accepted or produced output")
    duplicate = run(line(row)*2)
    if not duplicate.returncode or duplicate.stdout not in (b"", valid.stdout):
        raise ValueError("Duplicate ID accepted or invalid prefix")
    print(f"PASS variable groups, single pair and {len(invalid) + 1} malformed requests")


if __name__ == "__main__":
    main()
