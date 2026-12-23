"""Separate an invalid in-game value from malformed replay framing."""
from pathlib import Path
import subprocess

WORKER = Path(__file__).resolve().parents[1] / "bazel-bin/bets/replay/replay"
ONE = 0x3ff0000000000000


def run(mode,row):
    data = ("\t".join(map(str,row))+"\n").encode("ascii")
    return subprocess.run([WORKER,mode],input=data,capture_output=True,timeout=10)


def check():
    # A valid frame with malformed text must yield a game reason or the NaN marker.
    for mode,row,code in (("value",[1,1,ONE,1,0xd800],4),("token",[1,1,0xd800],38),
                          ("value",[1,1,ONE,2,44,49],0),("token",[1,0],0)):
        result = run(mode,row)
        if result.returncode or result.stdout != f"1\t{code}\n".encode("ascii"):
            raise ValueError(f"Valid {mode} control failed")
    bad = [[1,10,ONE,0],[1,1,1<<64,0],[1,1,-1,0],[2,0,ONE,0]]
    cases = [("value",row) for row in bad]
    for mode,head in (("value",[1,0,ONE]),("token",[1])):
        for suffix in ([33]+[49]*33, [1,65536], [1,-1], [1,"+1"], [1], [0,49], [1,""]):
            cases.append((mode,head+suffix))
    for i,(mode,row) in enumerate(cases):
        result = run(mode,row)
        if result.returncode == 0 or result.stdout:
            raise ValueError(f"Bad frame {i} succeeded or returned output")
    print(f"PASS four valid and {len(cases)} malformed frames")


if __name__ == "__main__":
    check()
