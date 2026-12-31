"""The files and the page of the balanced version: python -B -m unittest online.balance.test_make"""
from itertools import dropwhile, takewhile
import json
import re
import unittest

from . import make

STATS = {"armour": "armor", "magic defence": "magicDefence", "health": "health", "dodge": "dodge", "magic power": "magicPower",
         "accuracy": "accuracy", "critical chance": "critChance"}
RAIDS = {"wolf_pack": "Wolf Pack", "spider_nest": "Spider Nest", "bandit_camp": "Bandit Camp", "corrupted_grove": "Corrupted Grove"}
BOSSES = {"Wolf Pack": "Fenris, the Ancient", "Spider Nest": "The Broodqueen", "Bandit Camp": "The Bandit King"}


def table(page, heading):
    """The rows of the first table below a heading."""
    lines = page.split(f"\n{heading}\n", 1)[1].splitlines()
    below = dropwhile(lambda line: not line.startswith("|"), lines)
    rows = list(takewhile(lambda line: line.startswith("|"), below))[2:]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


def results(name):
    return json.loads((make.HERE / f"results/{name}.json").read_text(encoding="utf-8"))


def shares(numbers):
    return "/".join(f"{number:.0f}" for number in numbers)


def span(numbers):
    return f"{min(numbers):.0f} to {max(numbers):.0f}%"


def cells(arena, version):
    """Attack, level and results of each cell of the Arena."""
    return [(attack, int(level), one) for attacks in arena[version].values() for attack, levels in attacks.items() for level, one in levels.items()]


class Balance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, (cls.items, cls.monsters, cls.gear) = make.files()
        cls.page = (make.HERE / "README.md").read_text(encoding="utf-8")
        cls.world = make.world()

    def test_the_files_come_from_the_values(self):
        for name, text in self.files.items():
            self.assertEqual((make.HERE / name).read_bytes().decode("utf-8"), text, f"{name} is old: run make.py")

    def test_both_files_list_the_same_rows(self):
        first, second = (text[text.index("BEGIN;"):text.rindex(") AS listed (")] for text in self.files.values())
        self.assertEqual(first, second)

    def test_no_value_is_impossible(self):
        for name, _, old, new in self.items:
            self.assertNotEqual(old, new, name)
            self.assertTrue(all(value >= 0 for value in new.values()), (name, new))
        for name, _, *_, health, low, high in self.monsters:
            self.assertTrue(health > 0 and 0 < low <= high, name)

    def test_better_armour_stops_more_and_the_rarest_staff_is_the_best(self):
        changed = {row[:2]: row[-1] for row in self.items}
        ordinary, best = make.ordinary(self.world["crafting_recipes"]), {}
        for item in self.world["item_templates"]:
            stats = changed.get((item["name"], item["tier"]), item["base_stats"])
            if item["slot"] == "chest" and item["id"] in ordinary:
                for stat in ("armor", "magicDefence"):
                    key = item["weight_class"], stat, item["tier"]
                    best[key] = max(best.get(key, 0), stats.get(stat, 0))
        for (weight, stat, tier), value in best.items():
            self.assertGreaterEqual(best.get((weight, stat, tier + 1), value), value, (weight, stat, tier))
        staffs = {item["name"]: changed.get((item["name"], item["tier"]), item["base_stats"]).get("magicPower", 0)
                  for item in self.world["item_templates"] if item["required_skill"] == "magic"}
        self.assertEqual(max(staffs, key=staffs.get), "Lich Staff")

    def test_the_best_gear_dodges_no_more_than_before(self):
        changed = {row[:2]: row[-1] for row in self.items}
        gear = [(item["slot"], item["base_stats"], changed.get((item["name"], item["tier"]), item["base_stats"]))
                for item in self.world["item_templates"] if item["slot"]]
        gear += [(slot, old, new) for _, slot, _, old, new in make.set_pieces()]
        before, after = {}, {}
        for slot, old, new in gear:
            before[slot] = max(before.get(slot, 0), old.get("dodge", 0))
            after[slot] = max(after.get(slot, 0), new.get("dodge", 0))
        self.assertLessEqual(sum(after.values()), sum(before.values()))

    def test_each_ordinary_monster_drops_five_pieces_of_its_level(self):
        level = {item["name"]: item["required_level"] for item in self.world["item_templates"]}
        kind = {item["name"]: item["weight_class"] or ("weapon" if item["slot"] == "main_hand" else "jewellery") for item in self.world["item_templates"]}
        drops = {}
        for monster, height, item in self.gear:
            self.assertLessEqual(level[item], height, (monster, item))
            drops.setdefault((monster, height), []).append(kind[item])
        ordinary = {(mob["name"], mob["level"]) for mob in self.world["mob_templates"] if not mob["is_boss"] and not mob["is_expedition_mob"]}
        self.assertEqual(set(drops), ordinary)
        self.assertEqual({tuple(sorted(kinds)) for kinds in drops.values()}, {("heavy", "jewellery", "light", "medium", "weapon")})

    def test_the_page_tells_the_values(self):
        def gains(cell):
            found = re.findall(r"([+−])(\d+) ([a-z ]+)", cell)
            return {STATS[stat]: int(size) * (1 if sign == "+" else -1) for sign, size, stat in found}

        armour = {(int(tier.split()[0]), weight): gains(cell) for tier, *cells in table(self.page, "### Armour")
                  for weight, cell in zip(("heavy", "medium", "light"), cells, strict=True)}
        self.assertEqual({key: value for key, value in armour.items() if value}, make.ARMOUR)
        hands = {item["name"] for item in self.world["item_templates"] if item["slot"] == "main_hand"}
        weapons = {(name, str(old[stat]), str(new[stat])) for name, _, old, new in self.items if name in hands for stat in old if old[stat] != new[stat]}
        self.assertEqual({(name, old, new) for name, _, old, new in table(self.page, "### Weapons")}, weapons)
        sets = {name.lower(): {STATS[stat]: size if not percent else f"{int(size) / 100:.2f}"
                               for stat, size, percent in re.findall(r"([a-z ]+?) (\d+)(%?)(?:,|$)", new.replace(", ", ","))}
                for name, _, new in table(self.page, "### The sets of the raid shop")}
        self.assertEqual(sets, make.SETS)
        raids = {BOSSES[raid]: tuple(f"{int(percent) / 100:g}" for percent in re.findall(r"\d+", factors))
                 for raid, factors, *_ in table(self.page, "### Raids") if raid in BOSSES}
        self.assertEqual(raids, {names[-1]: factors for factors, names in make.RAIDS.items()})

    def test_the_summary_tells_the_other_numbers(self):
        road, level, armour, weapon = make.NUMBERS.values()
        self.assertIn(f"An ambush in {float(road[1]) * 100:g}% of the turns instead of {float(road[0]) * 100:g}%", self.page)
        self.assertIn(f"They open at level {level[1]} instead of {level[0]}", self.page)
        self.assertIn(f"Armour asks for {armour[1]} points for each level that it needs, a weapon for {weapon[1]}", self.page)
        self.assertIn(f"a piece of gear of its own level in {5 * float(make.CHANCE) * 100:g}% of the fights", self.page)
        self.assertIn(f"From level {make.LATE}: {float(make.LATE_HEALTH) * 100 - 100:.0f}% more health and {float(make.LATE_DAMAGE) * 100 - 100:.0f}% more damage", self.page)

    def test_the_page_tells_the_results(self):
        arena, raids = results("arena"), results("raids")
        rows = []
        for level in arena["balanced"]["ordinary gear"]["light attack"]:
            wins = [" → ".join(shares(by[level]["own armour"].values()) for by in (arena[version][gear].get(attack, {}) for version in arena) if level in by)
                    for gear in ("ordinary gear", "all gear") for attack in ("light attack", "talents")]
            rows.append([level, *wins])
        self.assertEqual(table(self.page, "### Who wins in the Arena"), rows)
        groups = "5 of level 15", "5 of level 20", "8 of level 15", "5 of level 15 in raid sets"
        self.assertEqual([[raid, *cells] for raid, _, *cells in table(self.page, "### Raids")],
                         [[name, *(" → ".join(shares(raids[version][theme][group].values()) for version in raids) for group in groups)]
                          for theme, name in RAIDS.items()])

    def test_the_page_tells_the_extremes(self):
        arena = results("arena")
        old, new = cells(arena, "original"), cells(arena, "balanced")
        most = max(win for _, _, one in old for win in one["own armour"].values())
        early = [win for _, level, one in new if level < 12 for win in one["own armour"].values()]
        later = [win for _, level, one in new if level >= 12 for win in one["own armour"].values()]
        self.assertIn(f"One style wins up to {most:.0f}% | From level 12 on each style wins {span(later)}", self.page)
        self.assertIn(f"At level 10 they win {span(early)}", self.page)
        mages = [one["own armour"]["magic"] for _, _, one in old]
        self.assertIn(f"the best mages win\n{span(mages)} of their fights against the best heroes of all three styles", self.page)
        foreign, level, style, armour = max((win, level, style, armour) for _, level, one in new for style, by in one["other armour"].items() for armour, win in by.items())
        own = [one["own armour"]["magic"] for attack, height, one in new if (attack, height) == ("light attack", level)]
        self.assertEqual((level, style, armour), (60, "magic", "heavy"))
        self.assertIn(f"Nobody wins more than {foreign:.0f}% in the armour of another style. That limit belongs to mages: at level {level} they win\n"
                      f"{foreign:.0f}% in plate with Light Attack, and {span(own)} in cloth", self.page)
        gain, win, style, armour = max((win - one["own armour"][style], win, style, armour) for _, _, one in old for style, by in one["other armour"].items() for armour, win in by.items())
        self.assertEqual((style, armour), ("melee", "light"))
        self.assertIn(f"In cloth\nthey won up to {max(one['other armour'][style][armour] for _, _, one in old):.0f}%", self.page)

    def test_the_page_tells_what_a_set_is_worth(self):
        arena = results("arena")
        before = {style: [one["raid set"][style] for _, level, one in cells(arena, "original") if level >= 30] for style in ("melee", "ranged")}
        new = cells(arena, "balanced")
        alone = [win for _, level, one in new if level >= 30 for win in one["raid set"].values()]
        self.assertIn(f"From level 30 on Vanguard wins {span(before['melee'])} against the best heroes without a set, "
                      f"and Sharpshooter only {span(before['ranged'])} | Each wins {span(alone)} |", self.page)
        both = []
        for _, level, one in new:
            if level >= 30:
                ranged, magic, other = one["all in raid sets"].values()
                both += (250 - ranged - magic) / 3, (150 + ranged - other) / 3, (50 + magic + other) / 3
        self.assertIn(f"wins {span(alone)} against the best heroes of all three styles without one, and if everybody wears one, each style wins {span(both)}", self.page)

    def test_the_page_tells_where_a_plan_is_not_needed(self):
        raids = results("raids")["balanced"]
        groups = "5 of level 20", "5 of level 15 in raid sets", "8 of level 15"
        wins = {(theme, group): by[group]["fixed roles"] for theme, by in raids.items() for group in groups}
        hard = [wins.pop(("corrupted_grove", group)) for group in groups[:2]]
        self.assertIn(f"win {span(wins.values())} without one too", self.page)
        self.assertIn(f"they win {hard[0]:.0f}% at level 20, and {hard[1]:.0f}% in raid sets", self.page)


if __name__ == "__main__":
    unittest.main()
