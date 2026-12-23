"""Check tape bounds separately from the checked short-request outcome."""
from pathlib import Path
import subprocess

WORKER = Path(__file__).resolve().parents[1] / "bazel-bin/rooms/replay/replay"


def run(mode, row):
    request = ("\t".join(map(str,row))+"\n").encode("ascii")
    return subprocess.run([WORKER, mode], input=request, capture_output=True, timeout=10)


def main():
    one = 0x3ff0000000000000
    short = [1, 0, 17, *([1,0]*8), *([0]*17)]
    result = run("full", short)
    if result.returncode or list(map(int,result.stdout.split())) != [1,0,0]+[2**32-1]*144:
        raise ValueError("Short request did not preserve the old output")
    cases = {
        "layout": [[1, 0, 0]+[0]*17, [1, 0, 4]+[0]*18, [1, 3, 0]+[0]*36],
        "orders": [[1, 32768]+[0]*8, [1, 0]+[0]*7, [1, 0]+[2**32]*8],
        "full": [short[:-1], short+[0], [1, 0, 47]+[0]*63, [2]+short[1:],
                 [1, "-1"]+short[2:], [1, 2**32]+short[2:]],
    }
    for raw in [one, one+1, (1<<63)+1, 0x7ff8000000000000, "+0", ""]:
        cases["full"].append(short[:-1]+[raw])
    for mode, rows in cases.items():
        for i, row in enumerate(rows):
            bad = run(mode, row)
            if not bad.returncode or bad.stdout:
                raise ValueError(f"Malformed {mode} request {i} accepted")
    print("PASS preserved short response and",sum(map(len,cases.values())),"malformed inputs refused")


if __name__ == "__main__":
    main()
