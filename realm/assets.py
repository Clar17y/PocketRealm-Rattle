"""Stage original PocketRealm artwork, descriptions and license for the native game."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evidence.sources import _blobs, _regular_files

REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
EXTRAS = {
    "town": "zones/zone_millbrook",
    "forest": "zones/zone_forest_edge",
    **{name: f"zones/zone_{name}" for name in (
        "deep_forest", "cave_entrance", "ancient_grove", "deep_mines", "whispering_plains",
        "thornwall", "haunted_marsh", "crystal_caverns", "sunken_ruins")},
    **{name: f"skills/skill_{name}-pixelated-128" for name in ("mining", "woodcutting", "foraging")},
    **{name: f"items/item_{name}-pixelated-128" for name in (
        "rat_hide_gloves", "spider_silk_belt", "boar_hide_boots", "boar_tusk_mace")},
    "training": "screens/screen_training",
    "workshop": "screens/screen_refining",
    "alchemy": "skills/skill_alchemy-pixelated-128",
    "refining": "skills/skill_refining-pixelated-128",
    **{name: f"resources/resource_{name}-pixelated-128" for name in (
        "copper_ingot", "oak_plank", "cut_ruby", "cut_resin", "cut_amber")},
    "minor_stamina_potion": "consumables/consumable_minor_stamina_potion-pixelated-128",
    "sword": "items/item_iron_longsword-pixelated-128",
    **{key: f"ui/ui_{key}-pixelated-128" for key in ("rest", "turn", "hp", "attack", "scroll", "inventory", "explore", "gold", "xp")},
    **{key: f"consumables/consumable_{key}_potion-pixelated-128" for key in ("stamina", "mana")},
}


def _icons(data, kind, count, fields, first=0):
    """Read the icon column and relevant fields from roster.mjs's generated tuples."""
    table = data.split(f"pub fn {kind}(", 1)[1].split("Some(", 1)[0]
    rows = re.findall(r'^ +([0-9]+) => \("[^"]+", "[^"]+", "([a-z0-9_]+)", ' + fields,
                      table, re.MULTILINE)
    if [int(row[0]) for row in rows] != list(range(first, first + count)):
        raise ValueError(f"Incomplete or invalid roster {kind} icons")
    return rows


RELICS = (ROOT / "realm/relics/src/data.rt").read_text(encoding="utf-8")


def _images(data):
    if not all(source.startswith(f"// Generated from {REVISION} ") for source in (data, RELICS)):
        raise ValueError("Roster and artwork revisions differ")
    images = EXTRAS.copy()

    def add(key, source):
        # Multiple templates can share a URL only for identical artwork.
        if images.setdefault(key, source) != source:
            raise ValueError(f"Conflicting artwork for {key}")

    # The pin has no dedicated family art. Use the first seeded member of
    # each family under the family's own key, including the forest aliases.
    representatives = {}
    for _, key, family in _icons(data, "mob", 107, r'[0-9]+, ([0-9]+),'):
        name = f"forest_{key}" if key in ("rat", "wolf", "spider") else key
        source = f"monsters/monster_{name}-pixelated-128"
        add(key, source)
        representatives.setdefault(family, source)
    for family, key in _icons(data, "family", 19, r'"'):
        add(key, representatives[family])
    for _, key, potion in _icons(data, "item", 88, r'[0-9]+, (true|false)\),'):
        prefix = "consumables/consumable" if potion == "true" else "resources/resource"
        add(key, f"{prefix}_{key}-pixelated-128")
    for _, key in _icons(RELICS, "gem", 15, r'[0-9]+'):
        add(key, f"resources/resource_{key}-pixelated-128")
    for _, key in _icons(RELICS, "piece", 36, r'"', first=1):
        add(key, f"items/item_{key}-pixelated-128")
    return images


IMAGES = _images((ROOT / "realm/roster/src/data.rt").read_text(encoding="utf-8"))


def _with_gear(images, data):
    if not data.startswith(f"// Generated from {REVISION} "):
        raise ValueError("Equipment and artwork revisions differ")
    result = images.copy()
    for _, key in _icons(data, "piece", 126, r'"', first=37):
        path = f"items/item_{key}-pixelated-128"
        if result.setdefault(key, path) != path:
            raise ValueError(f"Conflicting equipment artwork for {key}")
    return result


GEAR_IMAGES = _with_gear(IMAGES, (ROOT / "realm/wardrobe/src/data.rt").read_text(encoding="utf-8"))


def _with_materials(images, data):
    if not data.startswith(f"// Generated from {REVISION} "):
        raise ValueError("Workshop and artwork revisions differ")
    result = images.copy()
    for skill in ("tanning", "weaving", "weaponsmithing", "armorsmithing",
                  "leatherworking", "tailoring", "jewelcrafting"):
        result[skill] = f"skills/skill_{skill}-pixelated-128"
    rows = re.findall(r'^ +([0-9]+) => \("[^"]+", "[^"]+", "([a-z0-9_]+)", [0-9]+, [0-9]+, "([a-z_]*)",',
                      data, re.MULTILINE)
    new = [(int(i), icon, effect) for i, icon, effect in rows if int(i) >= 100_000_248]
    if [i for i, _, _ in new] != list(range(100_000_248, 100_000_283)):
        raise ValueError("Incomplete or invalid workshop icons")
    for _, key, effect in new:
        prefix = "consumables/consumable" if effect else "resources/resource"
        source = f"{prefix}_{key}-pixelated-128"
        if result.setdefault(key, source) != source:
            raise ValueError(f"Conflicting workshop artwork for {key}")
    return result


ALL_IMAGES = _with_materials(GEAR_IMAGES, (ROOT / "realm/artisan/src/data.rt").read_text(encoding="utf-8"))
ALL_IMAGES.update({key: f"screens/screen_{key}" for key in ("arena", "guild", "casino")})

# The icons for inventory and the trades keep their existing names.
for scene in ("inventory", "equipment", "forge", "alchemy", "refining", "tanning", "weaving",
              "weaponsmithing", "armorsmithing", "leatherworking", "tailoring", "jewelcrafting"):
    ALL_IMAGES[f"screen_{scene}"] = f"screens/screen_{scene}"

# The original has no picture of these enemies of an expedition.
UNSEEN = {"spiderling", "frenzied_wolf", "bandit_grunt", "thorn_vine"}


def _with_expeditions(images, data):
    if not data.startswith(f"// Generated from {REVISION} "):
        raise ValueError("Expeditions and artwork revisions differ")
    result = images.copy()
    names = {}
    for kind, row in (("theme", r'"([A-Za-z ]+)",$'), ("enemy", r'\("([A-Za-z, ]+)", [0-9]+,')):
        table = data.split(f"pub fn {kind}(", 1)[1].split("_ =>", 1)[0]
        rows = re.findall(r"^ +([0-9]+) => " + row, table, re.MULTILINE)
        if [int(i) for i, _ in rows] != list(range(4 if kind == "theme" else 32)):
            raise ValueError(f"Incomplete or invalid expedition {kind} names")
        names[kind] = [re.sub("[^a-z]+", "_", name.lower()) for _, name in rows]
    if not UNSEEN < set(names["enemy"]):
        raise ValueError("Unknown enemy without a picture")
    for key in names["theme"]:
        for room in ("", "_boss"):
            result[f"expedition_{key}{room}"] = f"screens/screen_expedition_{key}{room}"
    for key in names["enemy"]:
        source = f"monsters/monster_{key}-pixelated-128"
        if key not in UNSEEN and result.setdefault(key, source) != source:
            raise ValueError(f"Conflicting expedition artwork for {key}")
    return result


ALL_IMAGES = _with_expeditions(ALL_IMAGES, (ROOT / "realm/raidfight/src/data.rt").read_text(encoding="utf-8"))


# The descriptions that a screen of the original shows. Others have no reader.
TEXTS = tuple(f"packages/database/prisma/seed-data/{name}.ts" for name in ("flavorText", "mobFlavorText", "zoneFlavorText"))
TEXTS_SHA256 = "a878d9cdd2df475dfe668e69c8aa292d458abb9978e189d64bd05ca5de14ea4f"
ESCAPE = r"\\(?:['\"]|u[0-9a-f]{4})"
TOKEN = re.compile(rf"""\s*(?://.*|('(?:[^'\\\n]|{ESCAPE})*'|"(?:[^"\\\n]|{ESCAPE})*")|([A-Za-z_]+)|([{{}}:,]))\s*""")


def _plain(escape):
    return escape[0][1] if len(escape[0]) == 2 else chr(int(escape[0][2:], 16))


def _table(source, name):
    """Read one table of plain strings from the pinned TypeScript."""
    source = source.split(f"export const {name}: ", 1)[1]
    source = source[source.index(" = {") + 3:source.index("\n};") + 2]
    parts, at = [], 0
    while at < len(source):
        found = TOKEN.match(source, at)
        if not found:
            raise ValueError(f"Unexpected text in {name}")
        at = found.end()
        text, key, mark = found.groups()
        if text or key:
            parts.append(json.dumps(key or re.sub(ESCAPE, _plain, text[1:-1])))
        elif mark:
            if mark == "}" and parts[-1] == ",":
                parts.pop()
            parts.append(mark)
    return json.loads("".join(parts))


def _texts(items, creatures, places):
    """One line for each description: its kind, whom it describes, and the text."""
    lines = [("item", name, text) for name, text in _table(items, "ITEM_FLAVOR_TEXT").items()]
    for name, row in _table(creatures, "MOB_FLAVOR_TEXT").items():
        lines += [(part, name, row[part]) for part in ("appearance", "behavior", "lore")]
    for name, row in _table(places, "ZONE_FLAVOR_TEXT").items():
        lines += [("arrival", name, row["arrivalText"]), *(("mood", name, text) for text in row["ambientTexts"].values())]
    data = "".join("\t".join(line) + "\n" for line in lines).encode()
    if sha256(data).hexdigest() != TEXTS_SHA256:
        raise ValueError("Unexpected descriptions")
    return data


# The two sizes that a browser asks for before it installs the game as an app.
ICONS = {f"icon-{size}.png": f"apps/web/public/icons/icon-{size}.png" for size in (192, 512)}


def stage(game, destination):
    paths = {name + ".webp": "apps/web/public/assets/" + path + ".webp"
             for name, path in ALL_IMAGES.items()}
    paths.update(ICONS)
    paths["LICENSE"] = "LICENSE"
    specs = [f"{REVISION}:{path}" for path in (*paths.values(), *TEXTS)]
    blobs = list(_blobs(game, specs, {REVISION: _regular_files(game, REVISION)}))
    data = dict(zip(paths, blobs[:len(paths)], strict=True))
    data["texts.tsv"] = _texts(*(blob.decode() for blob in blobs[len(paths):]))
    for name in ("style.css", "manifest.json"):
        data[name] = (ROOT / "realm" / name).read_bytes()
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in data.items():
        path = destination / name
        if path.is_file() and not path.is_symlink() and path.read_bytes() == content:
            continue
        with path.open("xb") as handle:
            handle.write(content)
    print(f"Prepared {len(ALL_IMAGES) + len(ICONS)} game images, descriptions, style sheet, app manifest and original license")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--game", type=Path, default=ROOT / "game")
    args = parser.parse_args()
    stage(args.game, args.destination)
