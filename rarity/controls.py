"""Regression controls tied to the exact return goals."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "cap-at-rare": ("rank", "slots.min(4)", "slots.min(2)"),
    "early-shift": ("shift_amount", "level < 326", "level < 325"),
    "open-common": ("choose_tier", "if r0 <= zero", "if r0 < zero"),
    "always-clip": ("unit_draw", "if 0 < supplied", "if 0 <= supplied"),
    "draw-on-empty": ("draws_used", "sum <= fp(0)", "sum < fp(0)"),
    "no-epsilon": ("discounted", "reduced + frac(1, 1_000_000_000)", "reduced"),
    "discount-unknown": ("forge", "if 0 < known", "if 0 <= known"),
    "win-on-tie": ("forge_status", "draw < probability", "draw <= probability"),
    "spend-protection": ("consumed_buffs", "        present(buff)\n", "        present(buff) + 2 * protected\n"),
    "hide-protection": ("reported_buff", "if 0 < buff { 1 } else { 2 * protected }", "present(buff)"),
}

ALTERNATE = [
    ("shift_amount", """    if level < 326 {
        2 * level.saturating_sub(1)
    } else {
        650
    }""", "    2 * level.saturating_sub(1).min(325)"),
    ("after_rank", """    if code < 1 {
        k
    } else if code < 2 {
        k + 1
    } else if code < 3 {
        k
    } else {
        5
    }""", """    if code == 1 { k + 1 } else if code >= 3 { 5 } else { k }"""),
]


def goals(name):
    expected = ["returns-clause-price" if name == "discount-unknown" else "returns-clause-exact"]
    examples = expected if name in ("cap-at-rare", "early-shift", "hide-protection") else []
    return expected, examples


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "rarity", "alternate", ALTERNATE, replay=True)
        grids = {name: name for name in ("forge", "price", "drop", "select")}
        prove_and_replay([Path("rarity"), other], "rarity", grids)
        for name, edit in FAULTS.items():
            reject(parent, "rarity", name, edit, *goals(name))


if __name__ == "__main__":
    main()
