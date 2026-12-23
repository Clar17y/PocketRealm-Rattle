"""Check the replacement search and named fault controls in independent crates."""
from pathlib import Path
import sys
import tempfile

from alternate import ROOT, stage

sys.path.insert(0, str(ROOT / "measure"))
from mutations import reject, prove_and_replay

FAULTS = {
    "charge-level-one": ("threshold", "if level < 2", "if level < 1"),
    "reject-equal": ("level_from_xp", "if total < next", "if total <= next"),
    "late-reset": ("compute_reset", "now - last < 43_200_000", "now - last <= 43_200_000"),
    "floor-gain": ("compute_gain", "scaled.round()", "scaled.floor()"),
    "boost-window": ("grant", "(active as u64) + (base_gain as u64)",
                     "(active as u64) + (compute_boosted(base_gain, guild, shop) as u64)"),
    "clamp-window": ("grant", "(active as u64) + (base_gain as u64)",
                     "((active as u64) + (base_gain as u64)).min(cap as u64)"),
    "skip-relevel": ("grant", "let level = level_from_xp(skill_after);", "let level = base_level;"),
    "base-character": ("grant", "compute_character(boosted)", "compute_character(base_gain)"),
}


def goals(name):
    clause = {
        "reject-equal": "level", "skip-relevel": "level", "base-character": "character_gain",
        "boost-window": "window_after", "clamp-window": "window_after",
    }.get(name, "exact")
    expected = ["returns-clause-" + clause]
    witnesses = expected if name in ("reject-equal", "late-reset") else []
    return expected, witnesses


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        prove_and_replay([Path("progression"), stage(parent)], "progression",
                         {"curve": "curve", "grant": "grant", "threshold": "grant"})
        for name, edit in FAULTS.items():
            reject(parent, "progression", name, edit, *goals(name))


if __name__ == "__main__":
    main()
