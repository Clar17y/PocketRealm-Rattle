"""Specify exact proof failures for rotation and definition mutations."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "drop-nine": ("normalize","c < 58","c < 57"),
    "keep-uppercase": ("normalize","c + 32","c"),
    "no-basic": ("rotation","if nonempty { best } else { 1 }","best"),
    "zero-index": ("first","return seen + 1","return seen"),
    "wrong-key": ("last","if key == k","if key != k"),
    "next-turn": ("slot","turn.saturating_sub(1)","turn"),
    "ignore-zero": ("optional","0 < flag","1 < flag"),
    "healer-first": ("compute_kind","0 < damage","0 < damage && heal == 0"),
    "empty-no-channel": ("compute_channel","yes(effects)","compute_has_effect(effects)"),
    "empty-effect": ("compute_has_effect","effects == 2","effects > 0"),
    "positive-debuff": ("define","effect_modifier < zero()","effect_modifier <= zero()"),
    "mana-cost": ("define","mana: 0","mana: 1"),
    "damage-multiplier": ("define","multiplier: offensive,\n        has_heal","multiplier: damage,\n        has_heal"),
}

ALTERNATE = [
    ("compute_channel","if 0 < heal {\n        1\n    } else if damage == 0 {\n        yes(effects)",
     "if damage == 0 && effects != 0 {\n        1\n    } else if 0 < heal {\n        1"),
    ("compute_kind","if 0 < damage { 2 } else { yes(heal) }",
     "if damage == 0 { yes(heal) } else { 2 }"),
]


def goals(name):
    special = {"zero-index":"returns-then-q-r-clause-exact","wrong-key":"loop-k-preserved",
               "positive-debuff":"returns-clause-debuff","mana-cost":"returns-clause-mana"}
    if name == "damage-multiplier":
        return ["returns-clause-multiplier","returns-clause-multiplier_bound"],[]
    expected = [special.get(name,"returns-clause-exact")]
    examples = {"next-turn","ignore-zero","healer-first","empty-no-channel","empty-effect"}
    return expected,expected if name in examples else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"templates","alternate",ALTERNATE,replay=True)
        modes = {x:x for x in ("definition","rotation","name","mob")}
        prove_and_replay([Path("templates"),alt],"templates",modes)
        for name,edit in FAULTS.items():
            reject(parent,"templates",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/templates/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
