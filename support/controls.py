"""Reject errors in eligibility, scan order, targeting, signed healing and threat."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "prefer-last": ("better","hp < best","hp <= best"),
    "include-caster": ("better","if caster == i","if caster == 0"),
    "dead-acts": ("mode","if hp == 0","if hp == 1"),
    "any-category": ("mode","if supportive == 0","if supportive == 2"),
    "ignore-manual": ("target_of","0 < manual","1 < manual"),
    "solo": ("target_of","    } else {\n        caster","    } else {\n        0"),
    "record-self": ("recorded_of","if action == 2","if action > 0"),
    "skip-percent": ("amount_of","fraction * fp(caster_cap)","fp(0)"),
    "clip-early": ("after_of","if raw < limit { raw } else { limit }","limit"),
    "negative-credit": ("credited_of","total.saturating_sub(debit as u64)","total"),
    "lost-underflow": ("below_zero_of","under as u32","0"),
    "lost-heal": ("heal","let gain = after.saturating_sub(hp);","let gain = 0u32;"),
}

ALTERNATE = [
    ("better","if caster == i {\n        0\n    } else if hp == 0","if hp == 0 || caster == i"),
    ("mode","if hp == 0 {\n        0\n    } else if supportive == 0","if supportive == 0 || hp == 0"),
    ("after_of","if raw < limit { raw } else { limit }","raw.min(limit)"),
]


def goals(name):
    if name == "lost-heal":
        return ["returns-clause-gain","returns-clause-signed_balance"],[]
    expected = ["returns-clause-exact"]
    return expected,expected if name in ("clip-early","negative-credit","lost-underflow") else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"support","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("support"),alt],"support",{"group":"group"})
        for name,edit in FAULTS.items():
            reject(parent,"support",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/support/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
