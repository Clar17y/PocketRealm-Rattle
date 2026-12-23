"""Stage original PocketRealm artwork and license for the native game."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evidence.sources import _blobs, _regular_files

REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
IMAGES = {
    "town": "zones/zone_millbrook",
    "forest": "zones/zone_forest_edge",
    **{name: f"monsters/monster_{name}-pixelated-128" for name in (
        "field_mouse", "giant_rat", "rat_king", "web_spinner", "venomous_spider",
        "brood_mother", "wild_boar", "tusked_boar", "great_boar")},
    **{name: f"resources/resource_{name}-pixelated-128" for name in (
        "rat_tail", "rat_pelt", "spider_silk", "boar_hide", "boar_tusk")},
    **{name: f"resources/resource_{name}-pixelated-128" for name in (
        "copper_ore", "oak_log", "forest_sage", "rough_ruby", "tree_resin", "raw_amber")},
    **{name: f"skills/skill_{name}-pixelated-128" for name in ("mining", "woodcutting", "foraging")},
    **{name: f"items/item_{name}-pixelated-128" for name in (
        "rat_hide_gloves", "spider_silk_belt", "boar_hide_boots", "boar_tusk_mace")},
    "training": "screens/screen_training",
    "workshop": "screens/screen_refining",
    "alchemy": "skills/skill_alchemy-pixelated-128",
    "refining": "skills/skill_refining-pixelated-128",
    **{name: f"resources/resource_{name}-pixelated-128" for name in (
        "copper_ingot", "oak_plank", "cut_ruby", "cut_resin", "cut_amber")},
    **{name: f"consumables/consumable_{name}-pixelated-128" for name in (
        "minor_health_potion", "minor_stamina_potion")},
    "sword": "items/item_iron_longsword-pixelated-128",
    **{key: f"ui/ui_{key}-pixelated-128" for key in ("rest", "turn", "hp", "attack", "scroll", "inventory", "explore", "gold", "xp")},
    **{key: f"monsters/monster_forest_{key}-pixelated-128" for key in ("rat", "wolf", "spider")},
    **{key: f"consumables/consumable_{key}_potion-pixelated-128" for key in ("stamina", "mana")},
}


def stage(game, destination):
    paths = {name + ".webp": "apps/web/public/assets/" + path + ".webp"
             for name, path in IMAGES.items()}
    paths["LICENSE"] = "LICENSE"
    specs = [f"{REVISION}:{path}" for path in paths.values()]
    blobs = _blobs(game, specs, {REVISION: _regular_files(game, REVISION)})
    data = dict(zip(paths, blobs, strict=True))
    data["style.css"] = (ROOT / "realm/style.css").read_bytes()
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in data.items():
        path = destination / name
        if path.is_file() and not path.is_symlink() and path.read_bytes() == content:
            continue
        with path.open("xb") as handle:
            handle.write(content)
    print(f"Prepared {len(IMAGES)} game images, style sheet and original license")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--game", type=Path, default=ROOT / "game")
    args = parser.parse_args()
    stage(args.game, args.destination)
