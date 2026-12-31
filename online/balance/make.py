"""Write the two SQL files of the balanced version from the original's rows: python -B make.py [--check]"""
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
import gzip
import json
import re
import sys

HERE = Path(__file__).resolve().parent
WORLD = HERE.parent / "reference/recordings/world.json.gz"
SHOP = HERE.parents[1] / "realm/online/raid_shop.sql"

# What a chest piece gains. The other pieces have their share of its values, as in the original's seed, and at least 1 of each.
# Rare pieces have values of their own. They gain their share of the change, at least 1, and no value falls below 0.
SHARES = {"chest": "1", "legs": "0.9", "head": "0.8", "boots": "0.6", "gloves": "0.5", "belt": "0.5"}
ARMOUR = {
    (2, "heavy"): {"magicDefence": 6, "health": 5}, (2, "medium"): {"magicDefence": 1}, (2, "light"): {"magicDefence": 4, "dodge": -1},
    (3, "heavy"): {"magicDefence": 6, "health": 3}, (3, "medium"): {"magicDefence": 2, "health": 2, "dodge": -1}, (3, "light"): {"magicDefence": 1, "dodge": -2},
    (4, "heavy"): {"magicDefence": 6}, (4, "medium"): {"magicDefence": 3}, (4, "light"): {"health": 1, "dodge": -1},
    (5, "heavy"): {"magicDefence": 8}, (5, "medium"): {"armor": 2, "magicDefence": 3, "health": 3}, (5, "light"): {"health": 2},
}
# What the main number of a bow gains, by its tier.
BOWS = {3: 3, 4: 8, 5: 8}
ITEMS = {
    "Spirit Staff": {"magicPower": -4},
    "Crystal Staff": {"magicPower": 2},
    "Witch's Sceptre": {"magicPower": -2},
    "Lich Staff": {"magicPower": -6},
}
# The sets of the raid shop have these values instead of the original's, again for the chest piece.
SETS = {
    "vanguard": {"armor": "23", "magicDefence": "7", "health": "8"},
    "sharpshooter": {"armor": "18", "dodge": "5", "magicDefence": "4", "accuracy": "3", "critChance": "0.04"},
    "arcanist": {"armor": "7", "dodge": "3", "magicDefence": "16", "magicPower": "5"},
}
# Ordinary monsters from this level on: factors for health and damage.
LATE, LATE_HEALTH, LATE_DAMAGE = 20, "1.1", "1.25"
# Monsters of raids: factors for health and damage. Those of the Corrupted Grove stay as they are.
RAIDS = {
    ("0.7", "0.9"): ["Cavern Spider", "Webweaver", "Broodguard", "Silk Stalker", "Spider Matriarch", "Spiderling",
                     "Venomous Spitter", "The Broodqueen"],
    ("0.85", "1"): ["Timber Wolf", "Snarler", "Dire Wolf", "Shadow Wolf", "Pack Alpha", "Frenzied Wolf",
                    "Howling Spirit", "Fenris, the Ancient"],
    ("0.75", "1"): ["Bandit Thug", "Bandit Archer", "Bandit Assassin", "Bandit Shaman", "War Chief", "Bandit Grunt",
                    "Knife Thrower", "The Bandit King"],
}
# Every ordinary monster drops five pieces of gear, each with this chance.
CHANCE = "0.0008"
NUMBERS = {
    "EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN": ("0.04", "0.03"),
    "EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.1": ("10", "15"),
    "EQUIPMENT_CONSTANTS.ARMOR_ATTRIBUTE_PER_LEVEL": ("0", "0.75"),
    "EQUIPMENT_CONSTANTS.WEAPON_ATTRIBUTE_PER_LEVEL": ("0", "0.5"),
}


def world():
    """The original's rows, as the yardstick recorded them."""
    tables = json.loads(gzip.decompress(WORLD.read_bytes()))
    return {name: list(tables[name].values()) for name in ("item_templates", "mob_templates", "crafting_recipes")}


def rounded(value):
    return int(Decimal(value).quantize(Decimal(1), ROUND_HALF_UP))


def scaled(value, factor):
    return max(1, rounded(value * Decimal(factor)))


def ordinary(recipes):
    """The items that everybody can make."""
    special = {r["result_template_id"] for r in recipes if r["soulbound"] or r["is_advanced"]}
    return {r["result_template_id"] for r in recipes} - special


def armour(item, chest, common):
    """The new values of a piece of armour."""
    gain, part = ARMOUR[item["tier"], item["weight_class"]], SHARES[item["slot"]]
    if common:
        whole = {stat: chest.get(stat, 0) + gain.get(stat, 0) for stat in [*chest, *gain]}
        return {stat: scaled(value, part) for stat, value in whole.items() if value}
    new = dict(item["base_stats"])
    for stat, value in gain.items():
        new[stat] = max(0, new.get(stat, 0) + scaled(abs(value), part) * (1 if value > 0 else -1))
    return new


def item_changes(items, recipes):
    common = ordinary(recipes)
    chests = {(i["tier"], i["weight_class"]): i["base_stats"] for i in items if i["slot"] == "chest" and i["id"] in common}
    rows = []
    for item in items:
        old = item["base_stats"]
        new, key = dict(old), (item["tier"], item["weight_class"])
        if item["slot"] in SHARES and key in ARMOUR:
            new = armour(item, chests[key], item["id"] in common)
        if item["slot"] == "main_hand" and item["required_skill"] == "ranged":
            new["rangedPower"] += BOWS.get(item["tier"], 0)
        for stat, value in ITEMS.get(item["name"], {}).items():
            new[stat] += value
        new = {stat: value for stat, value in new.items() if value or old.get(stat) == 0}
        if new != old:
            rows.append((item["name"], item["tier"], old, new))
    both = Counter((item["name"], item["tier"]) for item in items)
    assert all(both[row[:2]] == 1 for row in rows)
    return rows


def share(value, slot):
    """A piece's part of the chest value. A chance keeps two digits."""
    if "." not in value:
        return scaled(int(value), SHARES[slot])
    return float(max(Decimal("0.01"), (Decimal(value) * Decimal(SHARES[slot])).quantize(Decimal("0.01"), ROUND_HALF_UP)))


def set_pieces():
    """Set, slot, name and both values of each item in the raid shop. The recorded world is older than their rows."""
    rows = re.findall(r"\('expedition_(\w+)_(\w+)', '([^']+)', '\w+', '\1', '\2', '(.+)'\)", SHOP.read_text(encoding="utf-8"))
    assert len(rows) == 5 * len(SETS)
    return [(family, slot, name, json.loads(old), {stat: share(value, slot) for stat, value in SETS[family].items()})
            for family, slot, name, old in rows]


def monster_changes(monsters):
    factors = {name: pair for pair, names in RAIDS.items() for name in names}
    rows = []
    for mob in monsters:
        if mob["is_expedition_mob"] and mob["name"] in factors:
            health, damage = factors.pop(mob["name"])
        elif mob["level"] >= LATE and not mob["is_boss"] and not mob["is_expedition_mob"]:
            health, damage = LATE_HEALTH, LATE_DAMAGE
        else:
            continue
        old = mob["hp"], mob["damage_min"], mob["damage_max"]
        new = scaled(old[0], health), scaled(old[1], damage), scaled(old[2], damage)
        rows.append((mob["name"], mob["is_expedition_mob"], *old, *new))
    assert not factors, factors
    assert len({row[:2] for row in rows}) == len(rows)
    return sorted(rows, key=lambda row: (row[1], row[0]))


def loot(items, monsters, recipes):
    """Five pieces for each ordinary monster: plate, leather, cloth, a weapon and jewellery of its own level. They take turns."""
    made = ordinary(recipes)
    kinds = (
        lambda i: i["weight_class"] == "heavy", lambda i: i["weight_class"] == "medium", lambda i: i["weight_class"] == "light",
        lambda i: i["slot"] == "main_hand", lambda i: i["slot"] in ("ring", "neck", "charm"),
    )
    slots = ["head", "chest", "legs", "boots", "gloves", "belt", "main_hand", "ring", "neck", "charm", "backpack"]
    gear = sorted((i for i in items if i["id"] in made and i["slot"]), key=lambda i: (
        i["tier"], slots.index(i["slot"]), i["required_level"], ("melee", "ranged", "magic", None).index(i["required_skill"])))
    common = [m for m in monsters if not m["is_boss"] and not m["is_expedition_mob"]]
    rows = []
    for number, mob in enumerate(sorted(common, key=lambda m: (m["level"], m["name"]))):
        for fits in kinds:
            fitting = [i for i in gear if fits(i) and i["required_level"] <= mob["level"]]
            best = max(i["tier"] for i in fitting)
            fitting = [i for i in fitting if i["tier"] == best]
            rows.append((mob["name"], mob["level"], fitting[number % len(fitting)]["name"]))
    assert len(set(rows)) == len(rows)
    names = Counter(i["name"] for i in items)
    assert all(names[item] == 1 for _, _, item in rows)
    return rows


def quoted(value):
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, dict):
        value = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return "'" + value.replace("'", "''") + "'" if isinstance(value, str) else str(value)


def listed(name, columns, types, rows):
    """A list that the statements below use. It is gone after the COMMIT."""
    casts = ", ".join(f"{c}::{t} AS {c}" if t else c for c, t in zip(columns, types))
    lines = ",\n".join("  (" + ", ".join(map(quoted, row)) + ")" for row in rows)
    return f"CREATE TEMPORARY TABLE {name} ON COMMIT DROP AS\nSELECT {casts} FROM (VALUES\n{lines}\n) AS listed ({', '.join(columns)});\n"


LOCK = """-- Until the COMMIT everybody can read these rows, and nobody else can change them. As long as somebody is changing one,
-- this waits without holding any of them, so the two cannot block each other. Somebody who only holds a row, for example with
-- SELECT ... FOR UPDATE, is not noticed here. A statement below then waits for it, at most 30 seconds for each row.
SET LOCAL lock_timeout = '30s';
DO $$
BEGIN
  FOR attempt IN 1..300 LOOP
    BEGIN
      LOCK TABLE item_templates, mob_templates, drop_tables, game_numbers IN SHARE ROW EXCLUSIVE MODE NOWAIT;
      RETURN;
    EXCEPTION WHEN lock_not_available THEN
      PERFORM pg_sleep(0.1);
    END;
  END LOOP;
  RAISE EXCEPTION 'Nothing was changed. Another change or a VACUUM has held these tables for 30 seconds.';
END
$$;
"""


def files():
    items, monsters, recipes = world().values()
    sets = [(name, 4, old, new) for _, _, name, old, new in set_pieces()]
    changed_items = sorted(item_changes(items, recipes) + sets, key=lambda row: row[:2])
    changed_monsters, gear = monster_changes(monsters), loot(items, monsters, recipes)
    numbers = "\n".join(f"UPDATE game_numbers SET value = {{{i}}} WHERE key = '{key}';" for i, key in enumerate(NUMBERS))
    pairs = """  JOIN mob_templates AS mob ON mob.name = gear.monster AND mob.level = gear.level AND NOT mob.is_expedition_mob
  JOIN item_templates AS item ON item.name = gear.item AND item.season_id IS NOT DISTINCT FROM mob.season_id"""
    tables = (
        listed("balanced_items", ("name", "tier", "old", "new"), ("", "", "jsonb", "jsonb"), changed_items) + "\n"
        + listed("balanced_monsters", ("name", "raid", "old_hp", "old_min", "old_max", "hp", "damage_min", "damage_max"),
                 ("",) * 8, changed_monsters) + "\n"
        + listed("balanced_gear", ("monster", "level", "item"), ("",) * 3, gear)
    )
    head = "-- The better balanced PocketRealm: {}. README.md explains the values. Made by make.py.\n-- {}\nBEGIN;\n\n"
    apply = head.format("put it in place", "Nothing changes if a row does not have the original's values. The error then names up to ten of them.") + tables + "\n" + LOCK + f"""
DO $$
DECLARE
  many int;
  gone int;
  who text;
BEGIN
  WITH others AS (
    SELECT listed.name, item.season_id AS season, item.id IS NULL AS missing
    FROM balanced_items AS listed LEFT JOIN item_templates AS item ON item.name = listed.name AND item.tier = listed.tier
    WHERE item.base_stats IS DISTINCT FROM listed.old
    UNION ALL
    SELECT listed.name, mob.season_id, mob.id IS NULL
    FROM balanced_monsters AS listed LEFT JOIN mob_templates AS mob ON mob.name = listed.name AND mob.is_expedition_mob = listed.raid
    WHERE (mob.hp, mob.damage_min, mob.damage_max) IS DISTINCT FROM (listed.old_hp, listed.old_min, listed.old_max)
    UNION ALL
    SELECT gear.monster || ' with ' || gear.item, mob.season_id, false
    FROM balanced_gear AS gear
{pairs}
    JOIN drop_tables AS old ON old.mob_template_id = mob.id AND old.item_template_id = item.id
    UNION ALL
    SELECT gear.monster || ' with ' || gear.item, NULL, true
    FROM balanced_gear AS gear
    WHERE NOT EXISTS (SELECT FROM mob_templates AS mob WHERE mob.name = gear.monster AND mob.level = gear.level
        AND NOT mob.is_expedition_mob AND mob.season_id IS NULL)
      OR NOT EXISTS (SELECT FROM item_templates AS item WHERE item.name = gear.item AND item.season_id IS NULL)
    UNION ALL
    SELECT number.key, NULL, now.key IS NULL
    FROM (VALUES {", ".join(f"('{key}', {old})" for key, (old, _) in NUMBERS.items())}) AS number (key, old)
    LEFT JOIN game_numbers AS now ON now.key = number.key
    WHERE now.value IS DISTINCT FROM number.old
  )
  SELECT max(total), max(lost), string_agg(name || coalesce(' in season ' || season, '') || CASE WHEN missing THEN ' (missing)' ELSE '' END, ', ' ORDER BY missing DESC, name, season)
  INTO many, gone, who
  FROM (SELECT *, count(*) OVER () AS total, count(*) FILTER (WHERE missing) OVER () AS lost FROM others ORDER BY missing DESC, name, season LIMIT 10) AS shown;
  IF many > 0 THEN
    RAISE EXCEPTION 'Nothing was changed. Rows without the original values: %, among them %', many, who
      USING HINT = CASE WHEN gone > 0 THEN 'A row with another name, tier or level counts as missing. NUMBERS.md and REPAIRS.md in realm/online tell how to add the shared numbers and the items of the raid shop.'
        ELSE 'original.sql gives them the original values and discards what somebody chose.' END;
  END IF;
END
$$;

UPDATE item_templates AS item SET base_stats = listed.new
FROM balanced_items AS listed WHERE item.name = listed.name AND item.tier = listed.tier;

UPDATE mob_templates AS mob SET hp = listed.hp, damage_min = listed.damage_min, damage_max = listed.damage_max
FROM balanced_monsters AS listed WHERE mob.name = listed.name AND mob.is_expedition_mob = listed.raid;

INSERT INTO drop_tables (id, mob_template_id, item_template_id, drop_chance, min_quantity, max_quantity)
SELECT gen_random_uuid()::text, mob.id, item.id, {CHANCE}, 1, 1
FROM balanced_gear AS gear
{pairs};

{numbers.format(*(new for _, new in NUMBERS.values()))}

COMMIT;
"""
    undo = head.format("take it back", "These rows get the original's values whatever they hold now. It can run again at any time.") + tables + "\n" + LOCK + f"""
UPDATE item_templates AS item SET base_stats = listed.old
FROM balanced_items AS listed WHERE item.name = listed.name AND item.tier = listed.tier;

UPDATE mob_templates AS mob SET hp = listed.old_hp, damage_min = listed.old_min, damage_max = listed.old_max
FROM balanced_monsters AS listed WHERE mob.name = listed.name AND mob.is_expedition_mob = listed.raid;

DELETE FROM drop_tables AS old USING balanced_gear AS gear
{pairs}
WHERE old.mob_template_id = mob.id AND old.item_template_id = item.id;

{numbers.format(*(old for old, _ in NUMBERS.values()))}

COMMIT;
"""
    return {"balanced.sql": apply, "original.sql": undo}, (changed_items, changed_monsters, gear)


if __name__ == "__main__":
    made, _ = files()
    for name, text in made.items():
        path = HERE / name
        if "--check" in sys.argv:
            assert path.read_bytes().decode("utf-8") == text, f"{name} is old: run make.py"
        else:
            path.write_bytes(text.encode("utf-8"))
