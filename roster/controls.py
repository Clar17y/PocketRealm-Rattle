"""Exercise the ordered result, fallback and draw against single-site faults."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from shortcut import stage
from mutations import package, prove_and_replay, reject

FAULTS = {
    "lowest-tier": ("highest", "e.max(h)", "e.min(h)"),
    "skip-threshold": ("unlocked", "spawns::eligible(k, p, t.1)", "k"),
    "wrong-key": ("unlocked", "if k == t.0", "if k != t.0"),
    "missing-counts": ("different", "k != 0 && k != top", "k != top"),
    "same-tier": ("different", "k != top", "k == top"),
    "use-compact-id": ("fill", "*i = pos;", "*i = 1;"),
    "skip-position": ("fill", "pos + 1, ms, ids, weights", "pos, ms, ids, weights"),
    "unboosted": ("fill", "spawns::weight(k, top, other, m.1)", "m.1"),
    "overwrite-suffix": ("fill", "if k == 0 {", "if k == 0 && top != 0 {"),
    "lose-row": ("fill", "rest + 1", "rest"),
    "omit-fallback": ("chosen", "ids[0]", "0"),
    "wrong-position": ("chosen", "ids[hit - 1]", "hit"),
    "always-boost": ("filter", "fill(p, top, other,", "fill(p, top, 1,"),
    "pick-unused": ("travel", "spawns::pick(kept, draw)", "spawns::pick(&*weights, draw)"),
    "ignore-draw": ("travel", "spawns::pick(kept, draw)", "spawns::pick(kept, p)"),
    "suppress-consumption": ("travel", "orig, pick.used", "orig, 0"),
}

ALTERNATE = [
    ("highest", "e.max(h)", "if e < h { h } else { e }"),
    ("chosen", "    } else if hit == 0 {\n        ids[0]\n    } else {\n        ids[hit - 1]",
               "    } else {\n        ids[hit.saturating_sub(1)]"),
    ("travel", "let (kept, _) = (&*weights).split_at(count);", "let kept = &weights[0..count];"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    if name == "pick-unused":
        expected.extend(["chosen-orig-requires-clause-hit_le_count", "returns-clause-index_bound"])
    return expected, []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "roster", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("roster"), alt, stage(folder)], "roster", {"trip": "trip", "edge": "trip"})
        for name, edit in FAULTS.items():
            reject(folder, "roster", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/roster/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
