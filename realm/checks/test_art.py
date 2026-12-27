"""Offline checks for the native map's staged keys. No game checkout needed."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from realm import assets

ROSTER = (ROOT / "realm/roster/src/data.rt").read_text(encoding="utf-8")
ART = (ROOT / "realm/app/src/art.rt").read_text(encoding="utf-8")


class ArtTests(unittest.TestCase):
    def test_scenes_and_native_keys(self):
        atlas = (ROOT / "realm/atlas/src/lib.rt").read_text(encoding="utf-8")
        names = atlas.split("pub fn name(", 1)[1].split("}", 1)[0]
        zones = re.findall(r'(\d+) => "([^"]+)"', names)
        self.assertEqual(len(zones), 11)
        scenes = dict(re.findall(r'(\d+) => "([^"]+)"', ART))
        self.assertEqual(scenes["0"], "town")
        self.assertEqual(scenes["1"], "forest")
        for index, name in zones:
            self.assertEqual(assets.IMAGES[scenes[index]], "zones/zone_" + name.lower().replace(" ", "_"))

        # The native allowlist adds only UI/workshop keys to scenes and roster icons.
        extras = ART.split("matches!(key,", 1)[1].split(")", 1)[0]
        keys = set(scenes.values()) | set(re.findall(r'"(\w+)"', extras))
        self.assertEqual(keys, set(assets.EXTRAS))
        for kind, count in (("mob", 107), ("item", 88), ("family", 19)):
            table = ROSTER.split(f"pub fn {kind}(", 1)[1].split("};", 1)[0]
            icons = re.findall(r'=> \("[^"]+", "[^"]+", "([^"]+)"', table)
            self.assertEqual(len(icons), count)
            keys.update(icons)
        for kind, count in (("gem", 15), ("piece", 36)):
            table = assets.RELICS.split(f"pub fn {kind}(", 1)[1].split("};", 1)[0]
            icons = re.findall(r'=> \("[^"]+", "[^"]+", "([^"]+)"', table)
            self.assertEqual(len(icons), count)
            keys.update(icons)
        self.assertEqual(keys, set(assets.IMAGES))
        self.assertEqual(len(keys), 295)
        for key in keys:
            self.assertRegex(key, r"\A[a-z0-9_]+\Z")

    def test_equipment_catalog(self):
        source = (ROOT / "realm/wardrobe/src/data.rt").read_text(encoding="utf-8")
        items = assets._icons(source, "piece", 126, r'"', first=37)
        self.assertEqual(len(assets.GEAR_IMAGES), 417)
        self.assertEqual(set(assets.IMAGES) | {key for _, key in items}, set(assets.GEAR_IMAGES))
        for _, key in items:
            self.assertEqual(assets.ALL_IMAGES[key], f"items/item_{key}-pixelated-128")
        for bad in ("../town", "town", "sword.webp", "a/b"):
            with self.subTest(key=bad), self.assertRaises(ValueError):
                assets._with_gear(assets.IMAGES, source.replace('"wooden_sword"', f'"{bad}"'))
        with self.assertRaises(ValueError):
            assets._with_gear(assets.IMAGES, source.replace(assets.REVISION, "wrong"))

    def test_workshop_catalog(self):
        data = (ROOT / "realm/artisan/src/data.rt").read_text(encoding="utf-8")
        keys = re.findall(r'=> \("[^"]+", "[^"]+", "([a-z0-9_]+)", [0-9]+, [0-9]+, "', data)
        self.assertEqual(len(keys), 141)
        self.assertFalse(set(keys) - assets.ALL_IMAGES.keys())
        # Pictures of later screens do not count here. Each screen tests its own.
        self.assertEqual(len(assets._with_materials(assets.GEAR_IMAGES, data)), 458)
        self.assertEqual(assets.ALL_IMAGES["greater_mana_potion"], assets.IMAGES["greater_mana_potion"])
        for key in ("../bad", "town", "oak/log", "broken.png"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                assets._with_materials(assets.GEAR_IMAGES, data.replace('"tin_ingot"', f'"{key}"'))
        with self.assertRaises(ValueError):
            assets._with_materials(assets.GEAR_IMAGES, data.replace(assets.REVISION, "old"))

    def test_expedition_catalog(self):
        data = (ROOT / "realm/raidfight/src/data.rt").read_text(encoding="utf-8")
        before = {key: path for key, path in assets.ALL_IMAGES.items()
                  if key == "adventurers_expedition_pack" or not path.startswith("screens/screen_expedition_")}
        images = assets._with_expeditions({}, data)
        self.assertEqual(len(images), 8 + 28)
        self.assertEqual(images["expedition_wolf_pack_boss"], "screens/screen_expedition_wolf_pack_boss")
        self.assertEqual(images["fenris_the_ancient"], "monsters/monster_fenris_the_ancient-pixelated-128")
        self.assertFalse(assets.UNSEEN & images.keys())
        # The native allowlist leaves out the same four.
        self.assertEqual(set(re.findall(r'"(\w+)"', ART.split("matches!(key.as_str(),", 1)[1].split(")", 1)[0])), assets.UNSEEN)
        self.assertEqual(assets._with_expeditions(before, data), assets.ALL_IMAGES)
        for old, new in (('"Webweaver"', '"Dire Wolf 2"'), ('"Spider Nest"', '"../nest"'), ('"Thorn Vine"', '"Vine"'),
                         (assets.REVISION, "old"), ('        7 => ("The Broodqueen"', '        9 => ("The Broodqueen"')):
            with self.subTest(change=new), self.assertRaises(ValueError):
                assets._with_expeditions(before, data.replace(old, new))
        with self.assertRaises(ValueError):
            assets._with_expeditions({**before, "webweaver": "items/item_webweaver"}, data)

    def test_pictures_of_later_screens(self):
        for key in ("arena", "guild"):
            self.assertEqual(assets.ALL_IMAGES[key], f"screens/screen_{key}")
            self.assertNotIn(key, assets.IMAGES)
        self.assertEqual(ART.count('if matches!(key, "arena" | "guild") { return true; }'), 1)

    def test_inventory_and_trade_scenes(self):
        for name in ("inventory", "equipment", "forge", "alchemy", "refining", "tanning", "weaving",
                     "weaponsmithing", "armorsmithing", "leatherworking", "tailoring", "jewelcrafting"):
            self.assertEqual(assets.ALL_IMAGES[f"screen_{name}"], f"screens/screen_{name}")

    def test_casino_picture(self):
        self.assertEqual(assets.ALL_IMAGES["casino"], "screens/screen_casino")
        self.assertEqual(ART.count('if matches!(key, "casino") { return true; }'), 1)

    def test_aliases_and_family_fallbacks(self):
        images = assets.IMAGES
        for key in ("rat", "wolf", "spider"):
            self.assertEqual(images[key], f"monsters/monster_forest_{key}-pixelated-128")
        self.assertEqual(images["goblin_chieftan"], "monsters/monster_goblin_chieftan-pixelated-128")
        self.assertEqual(images["mana"], images["mana_potion"])
        self.assertEqual(images["minor_health_potion"], "consumables/consumable_minor_health_potion-pixelated-128")
        self.assertEqual(images["ancient_amber"], "resources/resource_ancient_amber-pixelated-128")
        for family, key in re.findall(r'(\d+) => \("families\.[^"]+", "[^"]+", "([^"]+)"', ROSTER):
            member = re.search(r'=> \("mobs\.[^"]+", "[^"]+", "([^"]+)", \d+, ' + family + ', ', ROSTER)
            self.assertEqual(images[key], images[member[1]])

    def test_reject_unsafe_or_conflicting_roster(self):
        for key in ("", "/rat", "../rat", "a/b", "a\\b", "rat.webp", "rat.png",
                    "%2e%2e%2frat", "rat?x", "Rat", "town", "rat_tail"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                assets._images(ROSTER.replace('"field_mouse"', f'"{key}"'))
        with self.assertRaises(ValueError):
            assets._images(ROSTER.replace(assets.REVISION, "other"))


if __name__ == "__main__":
    unittest.main()
