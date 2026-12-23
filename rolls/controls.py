"""Mutate one body at a time and verify which obligations fail."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "closed-gem": ("hit", "draw < chance", "draw <= chance"),
    "closed-batch": ("wins", "draw < chance", "draw <= chance"),
    "ignore-surplus": ("gem", "skill.saturating_sub(need)", "0"),
    "unsigned-gap": ("base_chance", "fp(skill) - fp(need)", "fp(skill.saturating_sub(need))"),
    "uncapped-boost": ("adjusted_chance", "clamp_chance(k, value * champion_factor(champion))",
                       "value * champion_factor(champion)"),
    "closed-critical": ("compute_tier", "draw < crit", "draw <= crit"),
    "closed-epic": ("compute_tier", "draw < epic", "draw <= epic"),
    "closed-rare": ("compute_tier", "draw < rare", "draw <= rare"),
    "ignore-eligibility": ("compute_tier", "if 0 < eligible", "if eligible <= 1"),
    "skip-discard": ("roll", "let initial = eligible + 2 * success;", "let initial = eligible;"),
}

# Count a proved 0/1 result per draw. Gate the tier with one short-circuit
# expression instead of a pair of nested conditionals.
ALTERNATE = [
    ("wins", """        if draw < chance {
            count += 1;
        }""", "        count += hit(chance, draw) as usize;"),
    ("compute_tier", """    if 0 < eligible {
        if draw < crit {
            if draw < epic {
                3
            } else if draw < rare {
                2
            } else {
                1
            }
        } else {
            0
        }
    } else {
        0
    }""", """    if eligible > 0 && draw < crit {
        if draw < epic { 3 } else if draw < rare { 2 } else { 1 }
    } else {
        0
    }"""),
]


def goals(name):
    if name == "closed-batch":
        return ["loop-draw-preserved"]
    if name == "skip-discard":
        return ["returns-clause-initial", "returns-clause-draws"]
    return ["returns-clause-exact"]


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "rolls", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("rolls"), other], "rolls", {"roll": "roll", "batch": "batch"})
        for name, edit in FAULTS.items():
            reject(parent, "rolls", name, edit, goals(name))


if __name__ == "__main__":
    main()
