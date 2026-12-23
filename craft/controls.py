"""Reconstruct the initial verified version and challenge the joined rules."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package,prove_and_replay,reject

FAULTS = {
    "bad-entry": ("entry","i < 7","i < 6"),
    "same-bit": ("bit","(mask / place) % 2","(mask / place) % 1"),
    "advance-supplied": ("advance","supplied == 0","supplied != 0"),
    "clamp-generated": ("draw","entry(tape, cursor)","frac(999_999_999, 1_000_000_000).min(entry(tape, cursor))"),
    "no-low-clamp": ("draw","fp(0).max(explicit)","explicit"),
    "skip-first": ("pick_one","pos >= count","pos >= count || pos == 0"),
    "wrong-amount-bit": ("pick_one","bit(mask, 2)","bit(mask, 1)"),
    "reuse-key-draw": ("pick_one","amount_draw, tape, next","amount_draw, tape, cursor"),
    "input-priority": ("resolve_multiplier","if 0 < override_present","if 0 < override_present && present == 0"),
    "keep-infinity": ("resolve_multiplier","magnitude < 0x7ff0","magnitude <= 0x7ff0"),
    "accept-tie": ("compute_tier","d < crit_c","d <= crit_c"),
    "rare-before-epic": ("compute_tier","d < epic_c","d < epic_c || d < rare_c"),
    "empty-draw": ("first_cursor","0 < code","0 <= code"),
    "swap-amounts": ("bonus","bonuses::total(10, k0, v0, k1, v1","bonuses::total(10, k0, v1, k1, v0"),
    "last-slot": ("bonus","bonuses::total(12,","bonuses::total(11,"),
    "omit-multiplier": ("crit","base.base_crit * factor","base.base_crit"),
}

ALTERNATE = [
    ("pick_one","    // An unused pick has no amount and does not advance either draw.\n"
                "    if pos >= count {\n        return Pick { key: 0, value: fp(0), after: cursor };\n    }\n",""),
    ("pick_one","let after = advance(next, v);",
                "let after = if pos < count {\n        advance(next, v)\n    } else {\n        cursor\n    };"),
]


def goals(name):
    changed = {
        "skip-first": ["returns-then-pos-eq0-clause-key","returns-then-pos-eq0","returns-then-pos-eq0-clause-after"],
        "wrong-amount-bit": ["returns","returns-clause-after"],
        "reuse-key-draw": ["returns"],
        "swap-amounts": ["returns-clause-crit_chance"],
        "last-slot": ["returns-clause-inventory_slots"],
        "omit-multiplier": ["returns-clause-crit","returns-clause-tier"],
    }
    expected = changed.get(name,["returns-clause-exact"])
    return expected,expected if name in {"same-bit","advance-supplied","empty-draw"} else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        folder = Path(tmp)
        alternate = package(folder,"craft","initial",ALTERNATE,replay=True)
        prove_and_replay([Path("craft"),alternate],"craft",{"chain":"chain","crit":"crit","bonus":"bonus"})
        for name,edit in FAULTS.items():
            reject(folder,"craft",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/craft/controls",FAULTS,goals)


if __name__=="__main__":
    main()
