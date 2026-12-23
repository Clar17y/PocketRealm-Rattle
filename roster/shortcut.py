"""Stage the verified zero-top filter shortcut under the same public contract."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package

FILTER_EDIT = (
    "filter", "    let top = highest(p, tiers);",
    "    let top = highest(p, tiers);\n"
    "    if top == 0 {\n"
    "        return (top, 0);\n"
    "    }",
)


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"Expected a single {label} anchor in proofs/Lib.antt")
    return text.replace(old, new, 1)


def stage(parent: Path) -> Path:
    rel = package(parent, "roster", "shortcut", [FILTER_EDIT], replay=True)
    proof_file = ROOT / rel / "proofs/Lib.antt"
    declarations = (ROOT / "roster/Shortcut.antt").read_text(encoding="utf-8").strip()
    if not declarations:
        raise ValueError("Empty proof declarations in roster/Shortcut.antt")

    text = proof_file.read_text(encoding="utf-8")
    text = _replace_once(
        text,
        "from Prim.Native.Nat use ℕ, ◌+◌, ◌≤◌\n",
        "from Prim.Native.Nat use ℕ, max, ◌+◌, ◌≤◌\n",
        "Nat import",
    )
    text = _replace_once(
        text,
        "from Rattle.roster.specs use Mob, Tier, fill, unlocked\n",
        "from Rattle.roster.specs use Mob, Tier, different, fill, filtered, highest, unlocked\n"
        "from Rattle.spawns.specs use eligible\n",
        "specs import",
    )
    text = _replace_once(
        text,
        "from std.Path use ◌≡◌\n",
        "from std.Path use refl, ◌≡◌\n",
        "Path import",
    )
    text = _replace_once(
        text,
        "pub ruleset default_tactic = (with_elements, fill_skip)\n",
        f"{declarations}\n\n"
        "pub ruleset default_tactic = (with_elements, fill_skip, fill_highest_zero, filtered_highest_zero)\n",
        "default_tactic",
    )
    proof_file.write_text(text, encoding="utf-8", newline="\n")
    return rel
