"""Claim, wear and lose all nineteen family rewards on a packaged game.

Run on Linux with python3 -B collection.py BINARY ASSETS. The pinned original
supplies each reward's name, slot, stats and repair price. One character starts
at a full backpack with every zone known, Melee 30, and 5,000 kills and three
unlocks in every family. All of that is supplied, and so is the last point of
durability before a repair. Everything else is a form sent over loopback HTTP,
and each whole save is predicted before the form is sent.
"""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "realm/checks"))
from arrival_restart import Page
from artisan_restart import trained
from compare import check, request
from gear_restart import EQUIP, REMOVE, REPAIR
from gift_restart import DEPOSIT, EQUIPMENT, offered, receipt
from hunt_compare import compare_bytes
from journey_bench import word
from lifecycle import NOW, error, fixture, ok, preserved
from outfit_restart import DISCARD, rack, tracked
from pack_restart import packed
from reward_restart import CLAIM, PAGE, form, header, update
from upgrade import resume
from world_compare import prefix
from world_restart import veteran

ORIGINAL = """
import {fixture as badges} from './realm/checks/badge-reference.mjs';
import {fixture as gifts} from './realm/checks/gift-reference.mjs';
import {fixture as upkeep} from './realm/checks/upkeep-reference.mjs';
const {catalogue} = await badges(), {repair} = await upkeep(), f = await gifts();
const rows = [], worn = new Map();
for (const [award,kind] of f.gifts) {
  const template = f.templates[kind-1], slot = f.slots.indexOf(template.slot)+1;
  worn.set(slot, {template, currentDurability:null, maxDurability:null, bonusStats:null});
  rows.push({award, kind, slot, title:catalogue[award].title, name:template.name,
    totals:await f.totals([...worn.values()]), lost:[await repair(kind,50,1,5,0), await repair(kind,0,1,5,0)]});
}
console.log(JSON.stringify({rows, capacity:f.claims.capacity}));
"""
FIRST, REV, TURNS, SEED = 10, 10_000, 64_800, 1035
MELEE = 30  # just enough for the Bandit Lord's Blade
FULL, WORN_OUT = (20_000, 200), ((50, 1), (0, 1))  # hundredths left, and the maximum
SHOWN = {"HP bonus": ("health", 1), "Accuracy": ("accuracy", 1), "Armor": ("armor", 1), "Dodge": ("dodge", 1),
         "Magic defense": ("magicDefence", 1), "Gear luck": ("luck", 1),
         "Critical chance": ("critChance", 100), "Critical damage": ("critDamage", 100)}


def reference():
    cmd = ["node", "--input-type=module", "-e", ORIGINAL]
    return json.loads(subprocess.check_output(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, timeout=120))


def species():
    """The first monster of each family in the table that roster.mjs checks against the original."""
    table = (ROOT / "realm/roster/src/data.rt").read_text(encoding="utf-8")
    rows = re.findall(r'^ +(\d+) => \("[^"]*", "[^"]*", "[^"]*", \d+, (\d+), "', table, re.M)
    first = {}
    for mob, family in rows:
        first.setdefault(int(family), int(mob))
    check("families", sorted(first), list(range(19)))
    return sorted(first.values())


class Hero:
    """The predicted save. Rows hold serial: [award, kind, revision, time, removed, until]."""

    def __init__(self):
        kills = [1, 5_000, *[0]*10]  # seen without a prefix, then the plain count
        mobs = species()
        s = veteran(False)
        s.update(rev=REV, zone=0, previous=1, character_xp=1_000_000, attributes=99, turns=TURNS, seed=SEED,
                 melee=trained(MELEE), stamina=130)
        s["journey"]["gear"] = [23, *[0]*19]  # one potion stack fills the last slot
        for mob in mobs:
            if mob < 11:
                s["records"][mob].update(mask=kills[0], kills=kills[1:])
        self.base = s
        self.world = prefix(0, 1, 0, 2047, entries=[(mob, 0, 0, 0, *kills) for mob in mobs if mob >= 11])
        self.rev, self.at, self.spent, self.paid, self.draws = REV, NOW, 0, NOW, 0
        self.rows, self.wear, self.worn, self.stash = {}, {}, {}, set()

    def item(self, serial):
        return tracked(serial, self.rows[serial][1], 5)

    def live(self):
        return [n for n, row in self.rows.items() if not row[4]]

    def save(self, tracking=True):
        seed = self.base["seed"]
        for _ in range(self.draws):
            seed = word(seed)
        raw = packed(self.base, gear=sorted(map(self.item, self.stash)))
        raw = update(raw, {0: self.rev, 1: TURNS-self.spent, 3: self.paid, 20: seed})
        if not tracking:
            return self.world + raw
        claimed = {row[0] for row in self.rows.values()}
        book = [n for i in range(52, 109) for n in (i, NOW, int(i in claimed))]
        head = header("PR24", [NOW, self.at, FIRST, len(claimed), 155, *[0]*8, 57, *book])
        if self.rows:
            head = header("PR26", [len(self.rows), *(n for serial, (award, _, *times) in self.rows.items()
                                                     for n in (award, serial, *times))]) + head
            gear = [(self.item(n), *self.wear[n], int(n in self.worn.values())) for n in self.live()]
            head += rack(len(self.rows)+1, gear)
        return head + self.world + raw

    def retire(self, serial):
        self.rows[serial][4:] = self.rev+1, self.at
        self.stash.discard(serial)


class Game:
    def __init__(self, app, save, hero):
        self.app, self.save, self.hero, self.clock = app, save, hero, NOW
        self.sent, self.refused, self.largest = Counter(), Counter(), 0

    @contextmanager
    def reopen(self):
        """Restart the game one second later. The save keeps the time of its last change."""
        self.clock += 1000
        with resume(*self.app, self.save, self.clock) as self.port:
            yield

    def page(self, path):
        with preserved(self.save):
            return ok(request(self.port, path))

    def send(self, page, path, change, **args):
        """Press one offered button, predicting the save with change first."""
        attempt = offered(Page(self.page(page)), form("", self.hero.rev, path, **args))
        self.hero.at = self.clock
        change()
        self.hero.rev += 1
        html = ok(request(self.port, *attempt))
        raw = self.save.read_bytes()
        compare_bytes(raw, self.hero.save())
        self.sent[path.removeprefix("/play/")] += 1
        self.largest = max(self.largest, len(raw))
        return html

    def refuse(self, path, code, status=400, **args):
        with preserved(self.save):
            error(request(self.port, *form("", self.hero.rev, path, **args)), status, code)
        self.refused[code] += 1


def claim(game, gift):
    hero, serial = game.hero, len(game.hero.rows)+1

    def change():
        hero.rows[serial] = [gift["award"], gift["kind"], hero.rev+1, hero.at, 0, 0]
        hero.wear[serial] = FULL

    html = game.send(f"{PAGE}/detail/{gift['award']}", CLAIM, change, achievement=gift["award"])
    receipt(html, gift["name"], hero.item(serial))
    game.refuse(CLAIM, "ALREADY_CLAIMED", achievement=gift["award"])
    return serial


def equip(game, gift, serial):
    """Wear one more reward. The page must then add up the worn set as the original does."""
    game.send(EQUIPMENT, EQUIP, lambda: game.hero.worn.update({gift["slot"]: serial}), item=game.hero.item(serial))
    html, totals = game.page(EQUIPMENT), gift["totals"]
    shown = {name: int(n) for name, n in re.findall(r"<span>([A-Z][A-Za-z ]+) <b>\+?(\d+)%?</b></span>", html)}
    expected = {name: round(scale*totals[key]) for name, (key, scale) in SHOWN.items()}
    expected["Accuracy"] += MELEE//2  # an attack adds half its skill level
    check("worn totals", {name: shown[name] for name in SHOWN}, expected)
    check("gear attack", f"Attack combines Melee {MELEE} + Strength 0 + gear {totals['attack']}." in html, True)


def lose(game, gift, serial, way):
    hero, item = game.hero, game.hero.item(serial)
    if way == "repair":
        spent, draws, *left, destroyed = gift["lost"][WORN_OUT.index(hero.wear[serial])]
        check("destroyed", (draws, left, destroyed), (1, [0, 0], 1))

        def change():
            hero.retire(serial)
            hero.spent, hero.paid, hero.draws = hero.spent+spent, hero.at, hero.draws+1
            if hero.worn.get(gift["slot"]) == serial:
                del hero.worn[gift["slot"]]

        html = game.send(EQUIPMENT, REPAIR, change, item=item)
        check("price", f"destroyed during repair · Spent {spent} turns" in html, True)
    else:
        if hero.worn.get(gift["slot"]) == serial:
            game.send(EQUIPMENT, REMOVE, lambda: hero.worn.pop(gift["slot"]), slot=100+gift["slot"])
        cargo = dict(item=item+18, quantity=1)
        if way == "stash":
            game.send("/storage", DEPOSIT, lambda: hero.stash.add(serial), **cargo)
        game.send("/storage", DISCARD, lambda: hero.retire(serial), **cargo, stash=int(way == "stash"))
    game.refuse(EQUIP, "NOT_FOUND", 404, item=item)
    game.refuse(CLAIM, "ALREADY_CLAIMED", achievement=gift["award"])


def catalog(game, gifts, tracking=True):
    """Compare all nineteen entries with what the character has and had."""
    held = {game.hero.rows[n][1]: n for n in game.hero.live()}
    claimed = {row[1] for row in game.hero.rows.values()}
    articles = re.findall(r'<article id="template-(\d+)" class="(\w+)">(.*?)</article>', game.page("/catalog"), re.S)
    shown = {int(kind): (state, unescape(re.sub(r"<[^>]+>", "", re.search(r"<p>(.*?)</p>", body)[1])))
             for kind, state, body in articles}
    for gift in gifts:
        kind = gift["kind"]
        state, text = ("owned", "Owned × 1") if kind in held else \
            ("grant", "No longer owned") if kind in claimed else ("find", "Unowned")
        if held.get(kind) in game.hero.worn.values():
            text += f" · Worn #{game.hero.item(held[kind])}"
            text += "" if game.hero.wear[held[kind]][0] else " · Broken"
        goal = "Claimed" if kind in claimed else "Ready to claim" if tracking else "5,000 kills"
        check(gift["name"], shown[kind], (state, f"{text} · {gift['title']} reward · {goal}"))


def run(*app):
    data = reference()
    gifts, hero = data["rows"], Hero()
    order = [*gifts[1::2], *gifts[::-2]]  # neither rising nor falling award IDs
    with fixture(hero.save(tracking=False)) as save:
        game = Game(app, save, hero)
        with game.reopen():
            catalog(game, gifts, tracking=False)
        save.write_bytes(hero.save())
        with game.reopen():
            catalog(game, gifts)
            serials = {gift["award"]: claim(game, gift) for gift in order}
            catalog(game, gifts)
            used = data["capacity"]+len(gifts)
            check("overfull", f"{used} / {data['capacity']} slots used" in game.page(EQUIPMENT), True)
        with game.reopen():
            for gift in gifts:
                equip(game, gift, serials[gift["award"]])
            catalog(game, gifts)
        ways = {gift["award"]: ("backpack", "stash", "repair")[i % 3] for i, gift in enumerate(gifts)}
        tired = [serials[award] for award, way in ways.items() if way == "repair"]
        hero.wear |= {serial: WORN_OUT[i % 2] for i, serial in enumerate(tired)}
        save.write_bytes(hero.save())
        with game.reopen():
            for gift in order:
                lose(game, gift, serials[gift["award"]], ways[gift["award"]])
                catalog(game, gifts)
        with game.reopen():
            catalog(game, gifts)
            for gift in gifts:
                game.refuse(CLAIM, "ALREADY_CLAIMED", achievement=gift["award"])
        compare_bytes(save.read_bytes(), hero.save())
    check("all lost", (len(hero.rows), hero.live(), hero.worn, hero.stash), (19, [], {}, set()))
    return dict(binary_sha256=sha256(app[0].read_bytes()).hexdigest(),
                script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                rewards=len(gifts), slots=len({gift["slot"] for gift in gifts}), slots_used=used,
                lost=dict(Counter(ways.values())), accepted=dict(game.sent), refused=dict(game.refused),
                largest_save=game.largest)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: collection.py BINARY ASSETS")
    print(json.dumps(run(*(Path(x).resolve() for x in sys.argv[1:])), indent=2))
