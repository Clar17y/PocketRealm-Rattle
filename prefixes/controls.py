"""Proof checks for selection, scaling, periodic spells and raid conversion."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "tie": ("roll","r0 < zero","r0 <= zero"),
    "weight": ("roll","r6 - fp(3)","r6 - fp(4)"),
    "zero-stat": ("scaled","floor.max(truncated)","truncated"),
    "unknown": ("compute_stat","if k == 0","if k == 1"),
    "raw-max": ("compute_upper","low.max(high)","high"),
    "shaman-type": ("compute_magic","k == 7","k == 8"),
    "venom-step": ("compute_interval","k == 8","k == 9"),
    "wrong-base": ("compute_formula","k == 8","k == 7"),
    "round-up": ("compute_base","(low + high) / 2","(low + high + 1) / 2"),
    "round-limit": ("compute_count","100 < first","100 <= first"),
    "slot": ("compute_position","if i < cnt","if i <= cnt"),
    "skip-start": ("compute_due","q < first","q <= first"),
    "wrong-index": ("find_round","return seen + 1","return seen"),
    "base-wins": ("choose","if generated == 0","if generated == 1"),
    "raid-speed": ("raid","speed: 10","speed: 0"),
    "missing-crit": ("optional_float","if flag == 0","if flag == 1"),
}

ALTERNATE = [
    ("compute_magic","if k == 7 {\n        1\n    } else if k == 10","if k == 7 || k == 10"),
    ("compute_count","if first == 0 {\n        0\n    } else if gap == 0 {\n        0\n    } else if 100 < first",
     "if first > 100 || first == 0 || gap == 0"),
    ("compute_upper","low.max(high)","if low < high { high } else { low }"),
]


def goals(name):
    special = {"wrong-index":"returns-then-q-r-clause-exact","base-wins":"returns-clause-index",
               "raid-speed":"returns-clause-speed"}
    expected = [special.get(name,"returns-clause-exact")]
    extra = {"zero-stat":"floor_bound","raw-max":"ordered","missing-crit":"disabled"}
    if name in extra:
        expected.append("returns-clause-"+extra[name])
    witnessed = {"raw-max","shaman-type","wrong-base","round-limit","slot","skip-start"}
    return expected,expected if name in witnessed else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"prefixes","alternate",ALTERNATE,replay=True)
        modes = {x:x for x in ("stats","spell","query","raid")}
        modes["edge"] = "stats"
        prove_and_replay([Path("prefixes"),alt],"prefixes",modes)
        for name,edit in FAULTS.items():
            reject(parent,"prefixes",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/prefixes/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
