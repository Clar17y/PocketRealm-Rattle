"""Direct-hunt acceptance on private fixed-clock servers.

python3 -B realm/checks/tactics_restart.py BINARY ASSETS
python3 -B realm/checks/tactics_restart.py --reference-only --game ../turns-lab

The second invocation independently checks the frozen battle observations.
Only the HTTP run needs a native executable. Injury, stash, capacity, skill
windows and old campaigns are fixtures. All player submissions use HTTP.
"""
from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import subprocess
import sys

from arrival_restart import (BUCKLER, CREATE, FIRST, ROOT, SECOND, Page, initial as check_start,
                             scoped, sibling, unread, untouched)
from build_restart import journal
from compare import canonical, check, request
from gear_restart import EQUIP, FIGHT, REMOVE
from hunt_bench import schedule, verify_fight
from hunt_compare import before_history, compare_bytes
from hunt_restart import patch
from journey_bench import word
from lifecycle import NOW, fixture, ok, preserved, refused_start, reject
from outfit_restart import base_fields, logs_match, rack, worn
from pack_restart import packed, storage
from rotations_restart import LIST, POST, form, library, record, screen, slot, submit as edit
from site_bench import initial
from styles_restart import BOW, CLAIM, practice, starter
from talents_restart import BUY, RESET, book, race, revised
from upgrade import resume
from world_compare import prefix
from world_restart import TRAVEL, submit, veteran


LABELS = {1: "Normal Attack · 20 stamina", 2: "Heavy Attack · 35 stamina", 3: "Defend · Free",
          6: "Use Health Potion · 5 stamina", 7: "Use Stamina Potion · 5 stamina",
          34: "Fire Bolt · 15 mana"}
HEALTH = (1, 0) + (0,)*7
STAMINA = (0, 1) + (0,)*7
FIRE = (0, 0, 1, 0)
SPELLS = (slot(34), slot(2), slot(1))


@dataclass(frozen=True)
class Plan:
    seed: int
    pools: tuple
    slots: tuple
    # Actual action, player hit, enemy hit, then HP, enemy HP, stamina, mana.
    rows: dict
    after: int  # includes loot or flight
    cost: tuple
    raw: tuple
    loot: tuple = ()  # pairs of harvest-reference item index and quantity
    mob: int = 1
    outcome: int = 1
    levels: tuple = (1, 1, 1)
    profile: tuple = (5, 0, 0, 0, 0, 0)
    gear: tuple = ()
    masks: tuple = (0,)*4
    reset: bool = False
    stock: tuple = (0,)*9
    enemy: int = 0
    windows: tuple = (0, 0, 0)  # effective windows after any reset
    reduced: tuple | None = None

    @property
    def paid(self):
        return self.raw if self.reduced is None else self.reduced

    @property
    def character(self):
        return sum(n*3//10 for n in self.paid)

    def log(self, gold=119):
        seed = word(self.seed)
        return [NOW, self.mob, 0, *self.pools, self.levels[0], self.enemy,
                word(seed) if self.enemy else seed, gold, sum(self.paid), self.character]

    def archive(self):
        # PR17 reuses PR16's count and six-token slot encoding.
        steps = record(1, "A", *self.slots).split(" ", 4)[4]
        return " ".join(map(str, (*self.masks, *self.stock, *self.paid, steps)))


# All combat rows for short battles. Sample both ends of the 100-round draw.
MIXED = Plan(3, (70, 103, 53), (slot(6), slot(1, 2, 2, 70, then=34), slot(2), slot(1)), {
    1: (6, 0, 4, 116, 8, 98, 53), 2: (34, 0, 3, 113, 8, 103, 38),
    3: (2, 3, 4, 109, 5, 68, 43), 4: (1, 0, 2, 107, 5, 58, 48),
    5: (3, 0, 0, 107, 5, 68, 53), 6: (34, 1, 1, 106, 4, 78, 38),
    7: (2, 0, 6, 100, 4, 53, 43), 8: (1, 0, 3, 97, 4, 44, 48),
    9: (3, 0, 1, 96, 4, 54, 53), 10: (34, 6, 2, 94, 0, 64, 38),
}, 3958512707, (115, 0, 45), (3, 0, 1), (0, 1, 1, 1), masks=FIRE, stock=HEALTH)

NAMED = Plan(12345, (100, 100, 50), (slot(1), slot(2)), {
    1: (1, 2, 0, 100, 6, 80, 50), 2: (2, 5, 4, 96, 1, 55, 53),
    3: (1, 3, 2, 94, 0, 45, 53),
}, 1818069995, (75, 0, 0), (4, 0, 0), (0, 1), profile=(0,)*6, gear=(136,))

WOLF = Plan(44, (125, 103, 53), SPELLS, {
    1: (34, 5, 5, 120, 17, 103, 38), 2: (2, 7, 7, 113, 10, 68, 43),
    3: (1, 0, 6, 107, 10, 58, 48), 4: (34, 0, 4, 103, 10, 68, 38),
    5: (2, 5, 9, 94, 5, 43, 43), 6: (1, 0, 4, 90, 5, 33, 48),
    7: (34, 3, 5, 85, 2, 44, 38), 8: (2, 7, 9, 76, 0, 19, 43),
}, 1854203050, (0, 145, 45), (0, 14, 4), mob=11, gear=(42,), masks=FIRE, windows=(0, 0, 79))

LOCKED = Plan(WOLF.after, (76, 19, 43), SPELLS, {
    1: (3, 0, 1, 75, 8, 19, 43), 2: (3, 0, 1, 74, 8, 29, 48),
    3: (1, 2, 3, 71, 6, 19, 53), 4: (3, 0, 1, 70, 6, 29, 56),
    5: (2, 7, 4, 66, 0, 4, 56),
}, 2733565514, (0, 55, 0), (0, 4, 0), levels=(1, 2, 2), reset=True, windows=(0, 14, 83))

RAT = Plan(14, (80, 202, 53), (slot(6), slot(2)), {
    1: (6, 0, 3, 122, 22, 197, 53), 2: (2, 64, 0, 122, 0, 167, 53),
}, 3658847653, (40, 0, 0), (14, 0, 0), (0, 2, 1, 1, 11, 1), mob=2, stock=HEALTH,
    levels=(100, 1, 1), windows=(3500, 0, 0), reduced=(11, 0, 0))

DRAW = Plan(4, (90, 10, 3), (slot(6), slot(3)), {
    1: (6, 0, 3, 122, 8, 5, 3), 2: (3, 0, 1, 121, 8, 15, 8),
    100: (3, 0, 1, 46, 8, 103, 53),
}, 1213118984, (5, 0, 0), (0, 0, 0), outcome=3, stock=HEALTH)

BOAR = Plan(5, (12, 0, 53), (slot(7), slot(2)), {
    1: (7, 0, 9, 3, 50, 70, 53), 2: (2, 8, 10, 0, 42, 45, 53),
}, 3630221717, (40, 0, 0), (0, 0, 0), mob=10, outcome=2, stock=STAMINA)

RETURN = Plan(8, (125, 103, 53), (slot(2), slot(1)), {
    1: (2, 5, 4, 121, 0, 68, 53),
}, 3579265437, (35, 0, 0), (4, 0, 0), (0, 1), enemy=3)

PLANS = dict(mixed=MIXED, named=NAMED, wolf=WOLF, locked=LOCKED, rat=RAT,
             draw=DRAW, defeat=BOAR, injured=RETURN)


def reference(game):
    cases = {name: dict(asdict(p), paid=p.paid, character=p.character, count=max(p.rows),
                        consumed=p.stock, labels=LABELS) for name, p in PLANS.items()}
    result = subprocess.run(["node", Path(__file__).with_name("hunt-plans.mjs"), "--game", game],
                            input=canonical(cases).encode(), stdout=subprocess.PIPE, check=True, timeout=90)
    return json.loads(result.stdout)


def history(forest=None, world=None):
    flags = int(forest is not None) + 2*int(world is not None)
    rows = " ".join(p.archive() for p in (forest, world) if p)
    return f"PR17 {flags} {rows} ".encode()


def template(plan):
    return library(2, 1, record(1, "Hunt", *plan.slots))


def create(port, rev, plan, player=""):
    path = (f"/c/{player}" if player else "") + LIST
    unlocked = (34,) if plan.masks == FIRE else ()
    page = screen(request(port, path), rev, player, unlocked)
    new = form(page, "new", rev, player, name="", **slot())
    page = edit(port, new, unlocked, name="Hunt", **plan.slots[0])
    for step in plan.slots[1:]:
        rev += 1
        add = form(page, "add", rev, player, id=1, **slot())
        page = edit(port, add, unlocked, **step)
    return rev+1


def fight_form(port, rev, plan, player=""):
    prefix = f"/c/{player}" if player else ""
    response = request(port, prefix+"/hunt")
    page = scoped(response, player, rev) if player else Page(ok(response))
    path = prefix + FIGHT
    bodies = [[(a["name"], a["value"]) for a in fields] for action, fields in page.forms
              if action == path]
    expected = ([("player", player)] if player else []) + [("rev", str(rev)), ("terms", "0-0-0"), ("mob", str(plan.mob))]
    check("one matching hunt form", bodies.count(expected), 1)
    return path, dict(expected)


def report(page, plan):
    log = journal(page)
    check("result", re.findall(r"<h1>(.*?)</h1>", log), [("", "Victory", "Defeat", "Draw")[plan.outcome]])
    check("price", "Spent 50 turns" in log, True)
    rows = re.findall(r"<summary>Round (\d+) · (.*?)\s*<span>(\d+) HP · (\d+) HP</span></summary>"
                      r"(.*?)</details>", log, re.S)
    check("round numbers", [int(r[0]) for r in rows], list(range(1, max(plan.rows)+1)))
    for i, (action, hit, taken, hp, enemy, stamina, mana) in plan.rows.items():
        _, label, left, right, body = rows[i-1]
        check(f"round {i}", (label, int(left), int(right)), (LABELS[action], hp, enemy))
        # Events follow initiative. Check each side independently, including skipped actions.
        events = re.findall(r'<p data-side="([01])" data-damage="(\d+)">(.*?)</p>', body, re.S)
        expected = {"0": hit, "1": taken}
        if "(skipped)" in body:
            check("skipped damage", expected.pop("1"), 0)
        if "Interrupted before acting" in body:
            check("interrupted damage", expected.pop("0"), 0)
        check(f"damage {i}", sorted((side, int(n)) for side, n, _ in events), sorted(expected.items()))
        for side, n, text in events:
            check(f"snapshot {i} side {side}", "<small>You " in text, True)
            check(f"visible hit {i} side {side}", re.findall(r" · (\d+) final", text), [n] if int(n) else [])
        check(f"pools {i}", f"{hp} HP · {stamina} stamina · {mana} mana" in body, True)
    check("paid shares", re.findall(r"\+(\d+) (Melee|Ranged|Magic) XP", log),
          [(str(n), skill) for n, skill in zip(plan.paid, ("Melee", "Ranged", "Magic")) if n])
    if plan.outcome == 1:
        check("character floors", f"+{plan.character} character XP" in log, True)
    drinks = re.findall(r"Consumed 1 × (Minor (?:Health|Stamina) Potion)", log)
    check("consumed", drinks, [f"Minor {kind} Potion" for n, kind in zip(plan.stock, ("Health", "Stamina")) if n])
    if plan.stock == HEALTH:
        check("healing", f"Restored {min(50, 125-plan.pools[0])} HP" in rows[0][-1], True)
    if plan.reset:
        check("locked fallback", "Talent locked" in rows[0][-1] and "Fire Bolt" in rows[0][-1], True)
    return log


def legacy(binary, assets, _refusals):
    # Leave the old fight and its no-template wire format alone, even when
    # an active rotation is created before the first custom submission.
    start, cycles = schedule()
    first = cycles[0]
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            reply = request(port, FIGHT, dict(rev=first.rev, mob=1))
            verify_fight(reply, first)
            compare_bytes(save.read_bytes(), first.fight_save)
            old = journal(ok(reply))
            rev = create(port, first.rev+1, NAMED)
            compare_bytes(save.read_bytes(), template(NAMED) + revised(first.fight_save, rev))
        with resume(binary, assets, save, NOW) as port:
            logs_match(port, save, {"/encounter": old})


def forest_start(p, *, gear=0):
    s = initial()
    s.update(seed=p.seed, hp=p.pools[0], stamina=p.pools[1], mana=p.pools[2])
    s["melee"].update(xp=1000000 if p.levels[0] == 100 else 0,
                      points=p.levels[0]-1, window=p.windows[0])
    s["journey"]["gear"][0] = gear
    s["goods"][2:4] = p.stock[:2]
    if p.enemy:
        s["records"][p.mob].update(hp=p.enemy, maximum=8, damaged_at=NOW, mask=1)
    return s


def forest_end(s, p, rev):
    # Project the PR5 body independently. Every plan with a drink consumes
    # exactly one. The last health potion can be replaced by the loot pass.
    s.update(rev=rev, turns=s["turns"]-50, seed=p.after, last=p.log())
    s["goods"][2:4] = [0, 0]
    target = s["records"][p.mob]
    target["mask"] = 1
    if p.outcome == 3:
        return
    _, _, _, hp, enemy, stamina, mana = p.rows[max(p.rows)]
    s.update(hp=hp, stamina=stamina, mana=mana)
    if p.outcome == 2:
        target.update(hp=enemy, maximum=50, damaged_at=NOW)
        s.update(gold=84, recovery=125, zone=0, previous=2)
        return
    target.update(hp=0, maximum=0, damaged_at=0)
    target["kills"][0] = 1
    s["character_xp"] += p.character
    melee = s["melee"]
    melee["xp"] += p.paid[0]
    melee["window"] += p.paid[0]
    if melee["xp"] == 80:
        melee["points"] += 1


def mixed_saves():
    s = forest_start(MIXED)
    s["melee"]["xp"] = 77
    before = packed(s, stacks=[(9, 3, 1)])
    # Talent purchase, new rotation and three appends.
    selected = template(MIXED) + book(36) + revised(before, 42)
    forest_end(s, MIXED, 43)
    s["extra"][:2] = [1, 1]
    after = (history(MIXED) + template(MIXED) + book(36) + practice(magic=(1, 1, NOW, 0))
             + packed(s, stacks=[(9, 3, 0)]))
    return before, selected, after


def mixed(binary, assets, refusals):
    before, selected, after = mixed_saves()
    with fixture(before) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, BUY, 37, node=36)
            rev = create(port, 38, MIXED)
            page = ok(request(port, "/templates/1"))
            check("spell without a staff", bool(re.search(r"Fire Bolt · \d+ mana · uses Magic", page)), True)
            check("weapon attack", "Light Attack · 10 stamina · uses" in page, False)
            compare_bytes(save.read_bytes(), selected)
            attempt = fight_form(port, rev, MIXED)
            _, page = race(port, [attempt, attempt])
            refusals["STALE_FORM"] += 1
            log = report(page.html, MIXED)
            compare_bytes(save.read_bytes(), after)
            logs_match(port, save, {"/encounter": log})
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, *attempt, 409, "STALE_FORM")
            refusals["STALE_FORM"] += 1
            # Edit the actual plan, switch to another one and delete the
            # original. Reset and equip a staff only after the battle.
            submit(port, POST+"set", 43, id=1, **slot(3))
            submit(port, POST+"new", 44, name="Next", **slot(2))
            submit(port, POST+"activate", 45, id=2)
            submit(port, POST+"delete", 46, id=1)
            submit(port, RESET, 47)
            submit(port, CLAIM, 48, style=2)
            staff = starter(2, equipped=1)
            submit(port, EQUIP, 49, item=staff[0])
            new = library(3, 2, record(2, "Next", slot(2)))
            head = history(MIXED) + new + practice(magic=(1, 1, NOW, 0)) + rack(2, [staff])
            tail = b"PR8 " + after.split(b"PR8 ", 1)[1]
            compare_bytes(save.read_bytes(), head + revised(tail, 50, 13950))
        with resume(binary, assets, save, NOW+20000) as port:
            logs_match(port, save, {"/encounter": log})


def named(binary, assets, refusals):
    with fixture(ROOT) as save, preserved(save):
        target = sibling(save, FIRST)
        with resume(binary, assets, save, NOW) as port:
            for name in (FIRST, SECOND):
                scoped(request(port, CREATE, dict(name=name)), name, 1)
                check_start(sibling(save, name).read_bytes(), name)
            with untouched(save, FIRST):
                rev = create(port, 1, NAMED, FIRST)
                path, body = fight_form(port, rev, NAMED, FIRST)
            with untouched(save):
                reject(port, target, path, body | dict(player=SECOND), 400, "WRONG_CHARACTER")
                refusals["WRONG_CHARACTER"] += 1
            with untouched(save, FIRST):
                unread(port, path, body, target)
                log = report(scoped(request(port, f"/c/{FIRST}/encounter"), FIRST, 4).html, NAMED)
                raw = before_history(target.read_bytes())
                # Vitality zero, no starter claim. Two enemy hits on the
                # creation buckler, preserved with the off-hand replay.
                row = (BUCKLER[0], 3994, 40, 1)
                head = (history(NAMED) + template(NAMED) + f"PR14 {FIRST} {NOW} 0 ".encode()
                        + practice() + rack(2, [row], {1: (0, 136) + (0,)*10}))
                check("named history", raw.startswith(head + b"PR5 "), True)
                x = base_fields(raw)
                check("named charge and pools", x[:12], [4, 64750, 0, NOW, 0, 94, NOW, 45, NOW, 53, NOW, 0])
                check("named RNG and awards", x[20:24], [NAMED.after, 0, 1, 5])
                check("melee and tail", x[63:69], [4, 4, NOW, 0, 1, 0])
                check("named inputs", x[237:249], NAMED.log(gold=0))
        with untouched(save), resume(binary, assets, save, NOW+1) as port:
            reject(port, target, path, body, 409, "STALE_FORM")
            refusals["STALE_FORM"] += 1
            logs_match(port, target, {f"/c/{FIRST}/encounter": log})


def zones(binary, assets, refusals):
    # Enter the Deep Forest with both secondary skills one XP from level
    # two. Ranged resets exactly at twelve hours, Magic stays in its window.
    s = veteran(False, WOLF.seed)
    s["melee"].update(xp=0, points=0)
    s["stamina"] = 103
    s["goods"][2] = 0
    skills = practice((79, 79, NOW-43200000, 0), (79, 79, NOW, 0))
    start = skills + rack(2, [starter(1)]) + prefix(2, 1, 0, 15) + packed(s)
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, EQUIP, 37, item=BOW)
            submit(port, BUY, 38, node=36)
            rev = create(port, 39, WOLF)
            log = report(ok(request(port, *fight_form(port, rev, WOLF))), WOLF)
            s.update(rev=43, turns=63950, hp=76, stamina=19, mana=43, seed=WOLF.after, character_xp=197)
            ranged, magic = (93, 14, NOW, 1), (83, 83, NOW, 1)
            # Five landed hits, no drops. Historical levels both 1, so
            # only the bow needs an explicit non-default history row.
            gear = rack(2, [(BOW, 6985, 70, 1)], {8: worn(42)})
            wolf = [11, 0, 0, 0, 1, 1] + [0]*10
            world = prefix(2, 1, 0, 15, recent=2, entries=[wolf], hunt=[*WOLF.log(), 0])
            head = history(world=WOLF) + template(WOLF) + book(36) + practice(ranged, magic)
            compare_bytes(save.read_bytes(), head + gear + world + packed(s))
            pools = json.loads(ok(request(port, "/api/v1/resources")))
            check("new Magic level", pools["mana"]["max"], 56)
            submit(port, RESET, 43)
            submit(port, REMOVE, 44, slot=101)
        with resume(binary, assets, save, NOW) as port:
            logs_match(port, save, {"/encounter": log})
            reject(port, save, FIGHT, dict(rev=45, mob=1), 400, "INVALID_MOB")
            refusals["INVALID_MOB"] += 1
            submit(port, TRAVEL, 45, destination=1)
            logs_match(port, save, {"/encounter": log})
            # The previous zone is a free return. The locked Fire Bolt
            # now defends. At 19 stamina Heavy Attack also has to defend.
            second = report(ok(request(port, *fight_form(port, 46, LOCKED))), LOCKED)
            raw = before_history(save.read_bytes())
            forms = {1: (2, 2, 0), 16: (2, 2, 0)}
            # The free trip retained an idle template journey. The two
            # hunt records beneath it are still separate PR17 reports.
            head = (b"PR20 4 0 " + history(LOCKED, WOLF) + template(LOCKED)
                    + practice((97, 18, NOW, 1), magic, past=forms)
                    + rack(2, [(BOW, 6985, 70, 0)], {8: worn(42)}))
            check("separate histories", raw.startswith(head + b"PR9 "), True)
            check("earlier wolf", (" ".join(map(str, WOLF.log())) + " 0 ").encode() in raw, True)
            x = base_fields(raw)
            check("two charges and reset", x[:2], [47, 13900])
            check("unarmed pools", x[5:11:2], [66, 4, 56])
            check("new seed and XP", x[20:23], [LOCKED.after, 119, 198])
            check("second hunt inputs", x[237:249], LOCKED.log())
        with resume(binary, assets, save, NOW+1) as port:
            logs_match(port, save, {"/encounter": second})


def supplies(plan, gear):
    s = forest_start(plan, gear=gear)
    stash = [(9, 2, 1)] if plan.stock == HEALTH else []
    if plan == RETURN:
        s["turns"] = 50
    before = template(plan) + packed(s, stacks=stash)
    forest_end(s, plan, 38)
    bag = dict(stacks=[(9, 2, 0)] if stash else [])
    if plan == RAT:
        s["extra"][0] = 2
        if gear == 23:
            # Exactly full at admission. Drinking frees one slot for
            # tails. Pelts and the replacement potion wait in roll order.
            bag.update(next_id=2, sessions=[(1, NOW, [(15, 1), (9, 1)])])
        else:
            s["extra"][1] = 1
            s["goods"][2] = 1
    if plan == RETURN:
        s["extra"][0] = 1
    after = history(plan) + template(plan) + practice() + packed(s, **bag)
    return before, after


def results(binary, assets, refusals):
    for plan, gear in [(RAT, 0), (RAT, 23), (DRAW, 0), (BOAR, 0), (RETURN, 0)]:
        before, after = supplies(plan, gear)
        with fixture(before) as save:
            with resume(binary, assets, save, NOW) as port:
                attempt = fight_form(port, 37, plan)
                log = report(ok(request(port, *attempt)), plan)
                compare_bytes(save.read_bytes(), after)
                if gear:
                    storage(port, save, 24, sessions=[1])
                if plan == BOAR:
                    reject(port, save, FIGHT, dict(rev=38, mob=10), 400, "IS_RECOVERING")
                    refusals["IS_RECOVERING"] += 1
            with resume(binary, assets, save, NOW+1) as port:
                logs_match(port, save, {"/encounter": log})
                reject(port, save, *attempt, 409, "STALE_FORM")
                refusals["STALE_FORM"] += 1


def blocked():
    s = forest_start(RAT, gear=24)
    yield "OVER_ENCUMBERED", template(RAT) + packed(s)
    s = forest_start(RAT)
    s["turns"] = 49
    yield "INSUFFICIENT_TURNS", template(RAT) + packed(s)
    s["turns"] = 50
    # Late rollback after drinking, combat, RNG, and a successful first drop.
    s["extra"][1] = 1_000_000
    yield "STOCK_LIMIT", template(RAT) + packed(s)
    # Each slot fits a normal form. The active library alone fits on
    # disk, but duplicating it for an immutable report would exceed 64 KiB.
    steps = [slot(2, 3, effect="x"*3000, then=1)]*6
    large = library(2, 1, record(1, "Long", *steps))
    check("library size", 32768 < len(large) < 60000, True)
    yield "CAMPAIGN_LIMIT", large + packed(forest_start(RAT))


def boundaries(binary, assets, refusals):
    for code, raw in blocked():
        with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
            reject(port, save, FIGHT, dict(rev=37, mob=2), 400, code)
            refusals[code] += 1
            check("no proposed history", "No encounters yet" in ok(request(port, "/encounter")), True)


def corruptions():
    # Start with a projected victory, then try fake awards on both non-wins.
    # patch indexes the fields *after* PR17, so field 17 counts the slots.
    _, _, valid = mixed_saves()
    for name, changes in [
        ("no records", {0: 0}), ("world without log", {0: 2}), ("unknown flag", {0: 4}),
        ("missing record", {0: 3}), ("bad talent bit", {1: 1 << 18}),
        ("missing prerequisite", {1: 16}), ("unearned talent", {1: 1}),
        ("locked at departure", {3: 0}), ("stock bound", {5: 1000001}),
        ("world potion without world", {7: 1}), ("noncanonical", {5: "01"}),
        ("total mismatch", {14: 2}),
        ("wrong skill", {14: 2, 15: 1}), ("payment overflow", {16: 2**32}),
        ("empty", {17: 0}), ("impossible size", {17: 2**32-1}), ("bad action", {18: 50}),
        ("bad pool", {26: 3}), ("bad threshold", {27: 101}), ("missing action", {29: 50}),
        ("invalid UTF8", {25: 3, 26: 0, 27: 0, 28: "ff"}),
        ("control", {25: 3, 26: 0, 27: 0, 28: "0a"}),
        ("changed spell", {29: 1}),
    ]:
        yield name, patch(valid, changes)
    yield "no library", valid.replace(template(MIXED), b"", 1)
    yield "no practice", valid.replace(practice(magic=(1, 1, NOW, 0)), b"", 1)
    yield "no history for pristine rack", valid.removeprefix(history(MIXED))
    fields = valid.split()
    base = fields.index(b"PR5")
    magic = fields.index(b"PR13")+4
    # Preserve both the sum and character floors, with enough lifetime
    # Magic XP to cover the forgery. Only the raw split rules it out.
    yield "redistributed", patch(valid, {14: 2, 16: 2, magic: 2})
    yield "different initiative seed", patch(valid, {base+245: word(4)})
    yield "combined floor", patch(valid, {base+248: 1})
    yield "skill sum", patch(valid, {base+247: 3})
    yield "unearned magic", patch(valid, {magic: 0})
    yield "fight before creation", patch(valid, {base+237: NOW-1})
    # A well-formed saved record cannot stand in for an absent log.
    yield "absent hunt", patch(valid, {base+i: 0 for i in range(237, 249)})
    for p in (DRAW, BOAR):
        _, lost = supplies(p, 0)
        yield f"award on outcome {p.outcome}", patch(lost, {14: 1})


def invalid(binary, assets):
    count = 0
    for label, raw in corruptions():
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as error:
                raise AssertionError(f"PR17 {label}: {error}") from error
        count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1:3] == ["--reference-only", "--game"]:
        print(canonical(reference(sys.argv[3])))
    elif len(sys.argv) == 3:
        binary, assets = (Path(arg).resolve() for arg in sys.argv[1:])
        checks = (legacy, mixed, named, zones, results, boundaries)
        refusals = Counter()
        for run in checks:
            run(binary, assets, refusals)
        print(canonical(dict(passed=[run.__name__ for run in checks], plans=len(PLANS),
                             refused=refusals, invalid_saves=invalid(binary, assets))))
    else:
        sys.exit("usage: tactics_restart.py BINARY ASSETS | --reference-only --game PATH")
