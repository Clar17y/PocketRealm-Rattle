"""Measure the Arena and the raids with the game's own rules: python -B -m online.balance.measure --game GAME [arena] [raids]

The rules are those of the later original that knows the shared numbers, the points that gear asks for and the bonuses of
the raid sets. It needs Docker and the images of online/reference/later/README.md, and no network. The results are in
results/, and the page quotes them."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from online.reference.later import lab as later

from . import make

SCRIPTS = make.HERE / "measure"
RESULTS = make.HERE / "results"
LEVELS = 10, 12, 15, 18, 20, 25, 30, 40, 50, 60
# Level and size of a party, and whether it wears raid sets.
PARTIES = (15, 5, False), (20, 5, False), (15, 8, False), (30, 5, False), (15, 5, True), (20, 5, True)
# In simulated journeys the weapon skill of a hero who only fights grew almost twice as fast as the level.
SKILL = 1.85
# Talents begin at this skill.
TALENTS = 16
THEMES = "wolf_pack", "spider_nest", "bandit_camp", "corrupted_grove"
SHIELDS = "Wayfinder Buckler", "Wayfarer Aegis", "Spiritbound Aegis"
WEIGHTS = {"vanguard": "heavy", "sharpshooter": "medium", "arcanist": "light"}


def versions():
    """The rows that a hero and a raid need, with the original's values and with the balanced ones."""
    rows = make.world()
    items, mobs, recipes = rows.values()
    made, common = {r["result_template_id"] for r in recipes}, make.ordinary(recipes)
    changed = {row[:2]: row[-1] for row in make.item_changes(items, recipes)}
    monsters = {row[:2]: row[5:] for row in make.monster_changes(mobs)}
    sets = make.set_pieces(make.SHOP.read_text("utf-8"))
    potion = next(i for i in items if i["name"] == "Health Potion")
    for version, balanced in ("original", False), ("balanced", True):
        gear = [{**i, "rare": i["id"] in made - common,
                 "base_stats": changed.get((i["name"], i["tier"]), i["base_stats"]) if balanced else i["base_stats"]}
                for i in items if i["slot"] and i["slot"] != "backpack" and (i["id"] in made or i["name"] in SHIELDS)]
        foes = [dict(m) for m in mobs if m["is_expedition_mob"]]
        for mob in foes if balanced else ():
            old = mob["hp"], mob["damage_min"], mob["damage_max"]
            mob["hp"], mob["damage_min"], mob["damage_max"] = monsters.get((mob["name"], True), old)
        yield version, {
            "gear": gear, "mobs": foes,
            "sets": [{"set_id": family, "slot": slot, "base_stats": new if balanced else old, "item_type": "armor",
                      "weight_class": WEIGHTS[family], "required_level": 10} for family, slot, _, old, new in sets],
            "numbers": {key: float(pair[balanced]) for key, pair in make.NUMBERS.items()},
            "potion": {"name": potion["name"], "templateId": potion["id"], "potionType": "hp", "healAmount": potion["consumable_effect"]["value"]},
        }


def skill(level):
    return min(100, round(level * SKILL))


def play(image, script, level, job):
    job = {**job, "level": level, "skill": skill(level)}
    run = subprocess.run(["docker", "run", "--rm", "-i", "--pull=never", "--network", "none", "-v", f"{SCRIPTS}:/measure:ro", image,
                          "node", f"/measure/{script}.mjs"], input=json.dumps(job).encode(), stdout=subprocess.PIPE, check=True)
    return json.loads(run.stdout)


def arena(start):
    """By version, gear, attack and level."""
    jobs = {(version, gear, attack, level): start("arena", level, {**rows, "rare": gear == "all gear", "talent": attack == "talents", "fights": 1000})
            for version, rows in list(versions()) for gear in ("ordinary gear", "all gear") for attack in ("light attack", "talents")
            for level in LEVELS if attack == "light attack" or skill(level) >= TALENTS}
    return nested(jobs)


def raids(start):
    """By version, raid and party. The party wears ordinary gear with or without a raid set."""
    jobs = {(version, theme, f"{size} of level {level}" + (" in raid sets" if in_sets else "")):
            start("raids", level, {**rows, "theme": theme, "size": size, "inSets": in_sets, "raids": 500})
            for version, rows in list(versions()) for theme in THEMES for level, size, in_sets in PARTIES}
    return nested(jobs)


def nested(jobs):
    found = {}
    for (*path, last), job in jobs.items():
        place = found
        for key in path:
            place = place.setdefault(key, {})
        place[last] = job.result()
    return found


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--game", type=Path, required=True, help="a repository with the original and the later commit")
    options.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    options.add_argument("parts", nargs="*", choices=["arena", "raids", []], default=["arena", "raids"])
    chosen = options.parse_args()
    image = later.image(chosen.game)
    RESULTS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(chosen.jobs) as crew:
        for part in chosen.parts:
            found = globals()[part](lambda *job: crew.submit(play, image, *job))
            (RESULTS / f"{part}.json").write_text(json.dumps(found, indent=1) + "\n", "utf-8", newline="\n")
