"""Challenge the exact roll, mapping and mitigation clauses."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject
from diagnostics import challenge_logs

FAULTS = {
    "weapon-first": ("select_skill", "if mode < 3", "if mode < 3 && weapon >= 3"),
    "tie-loses": ("select_skill", "melee < ranged.max(magic)", "melee <= ranged.max(magic)"),
    "round-accuracy": ("compute_accuracy", "level / 2", "(level + 1) / 2"),
    "full-hp": ("player", "hp.min(cap)", "cap"),
    "clamp-override": ("override_hp", "{ value }", "{ value.min(hp) }"),
    "exclusive-high": ("roll_range", "high - low + 1", "high - low"),
    "critical-tie": ("compute_critical", "draw < chance", "draw <= chance"),
    "no-negative-clamp": ("compute_reduction", "fp_u32(0).max(defence)", "defence"),
    "skip-critical-floor": ("scale_raw", "(base * factor).floor()", "base * factor"),
    "zero-damage": ("mitigate_damage", "truncated.max(1)", "truncated"),
    "ignore-dodge": ("strike", "let avoid = dodge + evasion;", "let avoid = evasion;"),
    "swap-initiative": ("strike", "roll_range(1, 20, initiative_draw)", "roll_range(1, 20, die_draw)"),
}

ALTERNATE = [
    ("select_skill", "melee < ranged.max(magic)", "melee < ranged || melee < magic"),
    ("mitigate_damage", "truncated.max(1)", "if truncated == 0 { 1 } else { truncated }"),
]


def goals(name):
    clause = {"full-hp": "hp", "ignore-dodge": "avoid", "swap-initiative": "initiative"}
    expected = ["returns-clause-" + clause.get(name, "exact")]
    if name == "zero-damage":
        expected.append("returns-clause-min_one")
    witnesses = expected if name in ("clamp-override", "round-accuracy") else []
    return expected, witnesses


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, "damage", "alternate", ALTERNATE, replay=True)
        modes = {name: name for name in ("strike", "player", "mob")}
        modes["edge"] = "strike"
        prove_and_replay([Path("damage"), alt], "damage", modes)
        for name, edit in FAULTS.items():
            reject(parent, "damage", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/damage/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
