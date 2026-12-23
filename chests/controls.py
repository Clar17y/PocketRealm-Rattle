"""Check rejected return clauses and a second equivalent room classifier."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "cap-rare": ("compute_tier", ".min(3)", ".min(2)"),
    "exclude-high": ("compute_material", "(hi - lo) + 1", "hi - lo"),
    "inclusive-recipe": ("compute_hit", "draw < chance", "draw <= chance"),
    "all-bonus": ("compute_auto_factor", "frac(bonus, rooms)", "fp(1)"),
    "floor-attempts": ("compute_attempts", "scaled.ceil()", "scaled.floor()"),
    "one-signature": ("compute_signature", "2 * bosses", "bosses"),
    "ignore-pool": ("compute_extra", "if 0 < enabled", "if 0 <= enabled"),
    "unlock-known": ("compute_unlocked", "known < count", "known <= count"),
    "advanced-tie": ("compute_grant", "draw < chance", "draw <= chance"),
    "forget-prefix": ("compute_picked", "1u64 + (known as u64) + (idx as u64)", "1u64 + (idx as u64)"),
    "extra-draw": ("compute_trace", "        123\n", "        1234\n"),
}

ALTERNATE = [
    ("compute_tier", "rooms.saturating_sub(1).min(3)",
     "if rooms < 2 { 0 } else if rooms < 3 { 1 } else if rooms < 4 { 2 } else { 3 }"),
    ("compute_extra", "reported.saturating_sub(base)",
     "if reported > base { reported - base } else { 0 }"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    examples = expected if name in ("cap-rare", "ignore-pool", "one-signature", "unlock-known") else []
    return expected, examples


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alternate = package(parent, "chests", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("chests"), alternate], "chests", {"lookup":"lookup", "rewards":"rewards"})
        for name, edit in FAULTS.items():
            reject(parent, "chests", name, edit, *goals(name))


if __name__ == "__main__":
    main()
