"""Challenge the ordered list, the ending state and the continuation pointer."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package,prove_and_replay,reject
from variant import stage

FAULTS = {
    "forget-exit": ("carry","exit: x,","exit: 0,"),
    "forget-event": ("carry","event: e }","event: 0 }"),
    "wrong-ambush": ("carry","draws[0]","draws[1]"),
    "wrong-event": ("carry","draws[5]","draws[4]"),
    "drop-mask": ("carry","*first = s.mask;","*first = 0;"),
    "one-less-draw": ("carry","s.used as usize","(s.used - 1) as usize"),
    "reset-during-call": ("carry","carry(r, s.next_exit, s.next_event","carry(r, 1, 1"),
    "lose-tail": ("carry","prior + step_used","prior"),
    "swap-ending": ("carry","s.next_exit, s.next_event","s.next_event, s.next_exit"),
    "fresh-exit": ("simulate","r.active,","1,"),
    "no-cache-override": ("simulate","resource, present, cache","resource, 0, cache"),
    "wrong-scaling": ("simulate","exit, progress);","exit, spawn);"),
    "drop-travel": ("travel","exploration::travel(*d)","0"),
    "zero-travel-count": ("travel","1 + travel(rest_draws, rest_out)","travel(rest_draws, rest_out)"),
}

ALTERNATE = [
    ("carry","let (_, next_draws) = draws.split_at(step_used);","let next_draws = &draws[step_used..];"),
    ("carry","prior + step_used","step_used + prior"),
    ("travel","1 + travel(rest_draws, rest_out)","let _ = travel(rest_draws, rest_out);\n            draws.len()"),
]


def goals(name):
    primary = "count" if name=="zero-travel-count" else "exact"
    expected = ["returns-clause-"+primary]
    if name in ("one-less-draw","lose-tail"):
        expected.append("returns-clause-used_bounds")
    return expected,[]


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"traversal","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("traversal"),alt,stage(parent)],"traversal",{"tours":"tours","travel":"travel","split":"split"})
        for name,edit in FAULTS.items():
            reject(parent,"traversal",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/traversal/controls",FAULTS,goals)


if __name__=="__main__":
    main()
