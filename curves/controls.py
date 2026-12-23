"""Reject faults in the composition while holding the linked libraries fixed."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "keep-zero-sign": ("finite","if magnitude == 0","if raw == 0"),
    "keep-infinity": ("finite","magnitude < 0x7ff0","magnitude <= 0x7ff0"),
    "swap-draw": ("chosen","supplied == 0","supplied != 0"),
    "extra-draw": ("draw_used","{ 1 } else { 0 }","{ 1 } else { 1 }"),
    "accept-tie": ("hit","clamped < breakdown.value","clamped <= breakdown.value"),
    "avoid-as-hit": ("chance","finite(h, fp(1))","finite(a, fp(1))"),
    "wrong-exponent": ("chance","key_bits(prepared.exponent)","key_bits(prepared.ratio)"),
    "square-only": ("cumulative","pre.kind == 2","pre.kind == 2 && turns == 2"),
    "missing-zero": ("factor","fp(1)","fp(0)"),
    "numeric-options": ("option_factor","numeric == 0","numeric == 1"),
    "cache-presence": ("selected_cache","numeric == 0","numeric == 1"),
    "cache-amount": ("cache_value","numeric == 0","numeric == 1"),
    "exit-rescaled": ("estimate","exit,\n        fp(0),","exit,\n        fp(100),"),
    "wrong-probability": ("estimate","cumulative(turns, r.resource)","cumulative(turns, r.site)"),
    "wrong-expectation": ("estimate","key_bits(r.expected_site)","key_bits(r.expected_ambush)"),
}

ALTERNATE = [
    ("chosen","if supplied == 0 {\n        generated\n    } else {\n        draw",
              "if supplied != 0 {\n        draw\n    } else {\n        generated"),
    ("option_factor","if numeric == 0 { factor(present, value) } else { fp(1) }",
                     "if numeric != 0 { fp(1) } else { factor(present, value) }"),
    ("finite","if magnitude == 0 {\n        fp(0)\n    } else if magnitude < 0x7ff0_0000_0000_0000 {\n"
              "        MaybeNan::new(f64::from_bits(raw))\n    } else {\n        fallback",
              "if magnitude >= 0x7ff0_0000_0000_0000 {\n        fallback\n    } else if magnitude == 0 {\n"
              "        fp(0)\n    } else {\n        MaybeNan::new(f64::from_bits(raw))"),
]


def goals(name):
    special = {"accept-tie":["landed"],"avoid-as-hit":["hit","chance","value"],
               "wrong-exponent":["chance","value"],"exit-rescaled":["exit"],
               "wrong-probability":["resource"],"wrong-expectation":["expected_site"]}
    goals = ["returns" if field=="value" else "returns-clause-"+field
             for field in special.get(name,["exact"])]
    return goals,goals if name in {"swap-draw","extra-draw","cache-presence"} else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"curves","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("curves"),alt],"curves",
                         {"estimate":"estimate","scores":"scores","prior":"scores","cumulative":"cumulative"})
        for name,edit in FAULTS.items():
            reject(parent,"curves",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/curves/controls",FAULTS,goals)


if __name__=="__main__":
    main()
