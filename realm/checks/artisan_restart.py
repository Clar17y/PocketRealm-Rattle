"""Fixed-clock Linux workshop campaigns. Both modes use Node 24 and pinned Git objects.

python3 -B realm/checks/artisan_restart.py BINARY ASSETS
python3 -B realm/checks/artisan_restart.py --reference-only --game ../turns-lab

Only the first day, mouse drops and starter harvest exercise acquisition.
The veteran, split inventories, near-limit saves and named window supplies
are explicit test inputs. No production seed is installed into a live game.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess
from threading import Barrier

import arrival_restart as named
from arrival_compare import encode as starter_save
from build_restart import player
from compare import ROOT, canonical, check, encode, request, server
from field_bench import RECOVERED
from hunt_bench import schedule as mice
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_compare import LIMIT
from lifecycle import HERO, NOW, RECOVER, error, fixture, ok, preserved, refused_start, reject
from pack_restart import millbrook, packed, storage
from site_bench import schedule as rooms
from site_restart import crowded
from tactics_restart import MIXED, mixed_saves, report
from talents_restart import balance
from upgrade import resume
from work_bench import schedule as trips, verify_receipt
from world_compare import BASE, prefix
from world_restart import veteran


CRAFT = "/play/craft"
PIN = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
LEATHER, CLOTH, MANA = BASE + 261, BASE + 263, BASE + 279
TRADES = ("refining", "alchemy", "tanning", "weaving", "weaponsmithing",
          "armorsmithing", "leatherworking", "tailoring", "jewelcrafting")
WINDOW = 43_200_000


def source(game):
    cmd = ["node", str(ROOT / "realm/checks/production-seeds.mjs")]
    if game is None and not (ROOT / "game").is_dir():
        game = ROOT.parent / "turns-lab"
    if game:
        cmd.extend(["--game", str(game)])
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=60))
    check("pin", data["revision"], PIN)
    rows = data["rows"]
    counts = Counter(r["trade"] for r in rows)
    check("partition", [counts[t] for t in TRADES], [30, 14, 9, 6, 27, 27, 28, 30, 25])
    check("advanced", sum(bool(r["family"]) for r in rows), 36)
    check("fixture outputs", [rows[i]["key"] for i in (20, 22, 42, 44, 155)],
          ["leather.ratLeather", "leather.silkCloth", "pots.minorManaPotion",
           "pots.manaPotion3", "adv.ratHideGloves"])
    return rows


def ledger(skills=(), stock=(), orders=()):
    """Explicit wire rows in ascending trade/cargo order. Omit empty PR18."""
    if not (skills or stock or orders):
        return b""
    for rows, width in ((skills, 5), (stock, 4), (orders, 2)):
        keys = [row[0] for row in rows]
        check("ascending", keys, sorted(set(keys)))
        for row in rows:
            check("wire width", len(row), width)
    fields = [sum(1 << (trade - 2) for trade, *_ in skills)]
    for _, *skill in skills:
        fields.extend(skill)
    for table in (stock, orders):
        fields.append(len(table))
        for row in table:
            fields.extend(row)
    return b"PR18 " + " ".join(map(str, fields)).encode("ascii") + b" "


def town(pelts=0, gear=0):
    s = millbrook(veteran(False))
    s["journey"]["gear"] = [gear] + [0]*19
    s["goods"][2] = 0
    s["extra"][1] = pelts
    return s


def world(s, goods, zone=0, **bag):
    pos = (7, 6, 7, 2047) if zone == 7 else (0, 1, 0, 2047)
    return prefix(*pos, goods=goods) + packed(s, **bag)


def trained(level):
    return dict(xp=min(10*level, 100)*level**2, window=0, reset_at=NOW, points=level-1)


def stocked():
    # All 141 stacks in the stash only. No claimed unlocks or free carried merges.
    s = town()
    s["work"] = [trained(45), trained(45)]
    return ledger([(i, 202500, 0, NOW, 44) for i in range(2, 9)],
                  [(BASE+i, 0, 20, 0) for i in range(248, 283)]) + world(
        s, [(i, 0, 20) for i in range(88)], 7, stacks=[(i, 20, 0) for i in range(1, 19)])


def form(rev, recipe, quantity=1):
    return dict(rev=rev, recipe=recipe, quantity=quantity)


def denied(port, save, rev, recipe, code, quantity=1):
    status = {"NOT_FOUND": 404, "RECIPE_NOT_UNLOCKED": 403, "STALE_FORM": 409}.get(code, 400)
    reject(port, save, CRAFT, form(rev, recipe, quantity), status, code)


def commit(port, save, path, body, expected):
    page = ok(request(port, path, body))
    compare_bytes(save.read_bytes(), expected)
    check(path, f'<span>Save {body["rev"]+1}</span>' in page, True)
    return page


def cards(html):
    return [(int(i), unescape(body)) for i, body in
            re.findall(r'<article [^>]*id="recipe-(\d+)"[^>]*>(.*?)</article>', html, re.S)]


def offers(html, rev):
    maxima = {}
    for action, fields in named.Page(html).forms:
        if action != CRAFT:
            continue
        check("craft controls", [a["name"] for a in fields], ["rev", "recipe", "quantity"])
        r, item, batch = fields
        check("hidden controls", (r["type"], item["type"]), ("hidden", "hidden"))
        check("form revision", r["value"], str(rev))
        check("batch", (batch["min"], batch["value"], batch["type"]), ("1", "1", "number"))
        key = int(item["value"])
        check("unique form", key in maxima, False)
        maxima[key] = int(batch["max"])
    return maxima


def quote(port, save, rev, recipe, expected):
    with preserved(save):
        html = ok(request(port, "/recipes"))
        card = dict(cards(html))[recipe]
        if isinstance(expected, int):
            check("batch limit", offers(card, rev), {recipe: expected})
        else:
            check("refusal", re.findall(r'<p class="refusal">(.*?)</p>', card), [expected])
            check("blocked", offers(card, rev), {})


def catalogue(binary, assets, rows, raw):
    with fixture(raw) as save, preserved(save), resume(binary, assets, save, NOW) as port:
        all_recipes = ok(request(port, "/recipes"))
        check("Thornwall", "Thornwall forge" in all_recipes, True)
        entries = cards(all_recipes)
        check("catalogue", [i for i, _ in entries], list(range(196)))
        expected = {}
        for i, body in entries:
            r = rows[i]
            trade = r["trade"].capitalize()
            station = "Millbrook or Thornwall" if r["level"] <= 20 else "Thornwall"
            for label in (f'<h3>{r["name"]}</h3>', f'{trade} level {r["level"]} · Yours 45',
                          f'Forge · {station}</p>', f'{r["turns"]} turns · {r["xp"]} base XP each',
                          "Stackable</small>" if i < 59 else "Equipment preview</small>"):
                check(f"recipe {i} {label}", label in body, True)
            ingredients = re.findall(r'<div>(\d+) × ([^<]+)<p>0 in pack · 20 in stash</p>', body)
            check(f"materials {i}", [[int(n), name] for n, name in ingredients], r["inputs"])
            if i < 59:
                expected[i] = min(20 // n for n, _ in r["inputs"])
                check(f"form {i}", offers(body, 37), {i: expected[i]})
                check(f"button {i}", f'<button aria-label="Craft {r["name"]}">Craft</button>' in body, True)
            else:
                check(f"no gear button {i}", "<button" in body, False)
                reason = "Equipment crafting is unavailable"
                if r["family"]:
                    check("family", f'Advanced · Not learned · {r["family"]}' in body, True)
                    reason = "Recipe not learned"
                check(f"preview {i}", reason in body, True)
        check("all buttons", offers(all_recipes, 37), expected)
        workshop = ok(request(port, "/workshop"))
        check("index", 'href="/recipes"' in workshop, True)
        check("original seven", offers(workshop, 37), {i: expected[i] for i in range(7)})
        skills = ok(request(port, "/skills"))
        for index, trade in enumerate(TRADES):
            path = f"/recipes/{index}"
            check(path, f'href="{path}"' in skills, True)
            html = ok(request(port, path))
            check(path, cards(html), [(i, body) for i, body in entries if rows[i]["trade"] == trade])
            check(path, offers(html, 37), {i: n for i, n in expected.items() if rows[i]["trade"] == trade})
        for path in ("/recipes/9", "/recipes/00", "/recipes/1/more"):
            check(path, request(port, path)[0], 404)
        denied(port, save, 37, 59, "EQUIPMENT_RECIPE")
        denied(port, save, 37, 155, "RECIPE_NOT_UNLOCKED")
        denied(port, save, 37, 44, "INSUFFICIENT_ITEMS", expected[44]+1)


def first_day(binary, assets):
    with fixture() as save:
        with server(binary, assets, save.parent, NOW) as port:
            compare_bytes(save.read_bytes(), encode(0, dict(HERO, turns=86400, hp=0, recovery=125), epoch=NOW))
            denied(port, save, 0, 20, "IS_RECOVERING")
            denied(port, save, 0, 20, "INVALID_QUANTITY", 0)
            commit(port, save, RECOVER, dict(rev=0), encode(1, RECOVERED, epoch=NOW))
            for phase, path, body, message, raw in next(trips())[1]:
                if phase == "return":
                    quote(port, save, 3, 0, "No forge here · Return to town")
                    denied(port, save, 3, 0, "NO_CRAFTING_FACILITY")
                if phase == "craft":
                    quote(port, save, 4, 0, 1)
                verify_receipt(request(port, path, body), body["rev"]+1, message)
                compare_bytes(save.read_bytes(), raw)
        with preserved(save), resume(binary, assets, save, NOW, (CRAFT, form(4, 0))) as port:
            quote(port, save, 6, 0, "Missing ingredients")


def mouse_path():
    start, (one, two, *_) = mice()
    check("pelts after two fights", two.fight_save.split()[69], b"2")
    back = patch(two.fight_save, {0: 5, 17: 0, 18: 1})
    # First credit in an unnamed campaign starts at award time. One full
    # regenerated turn, 5 spent, and the earlier pool and skill clocks survive.
    at = NOW + 1400
    made = ledger([(2, 8, 8, at, 0)], [(LEATHER, 1, 0, 0)]) + patch(
        back, {0: 6, 1: 63880, 3: at, 22: 4, 68: 0})
    return start, one, two, back, made


def hunt(binary, assets, path):
    start, one, two, back, made = path
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            commit(port, save, "/play/fight", dict(rev=1, mob=1), one.fight_save)
            commit(port, save, "/play/rest", dict(rev=2, pool=0, turns=50), one.rest_save)
            commit(port, save, "/play/fight", dict(rev=3, mob=1), two.fight_save)
            commit(port, save, "/play/travel", dict(rev=4, destination=0), back)
        with resume(binary, assets, save, NOW+1400) as port:
            quote(port, save, 5, 20, 1)
            page = commit(port, save, CRAFT, form(5, 20), made)
            check("first tanning", "Crafted 1 × Rat Leather · +8 Tanning XP · +2 character XP" in page, True)
        with preserved(save), resume(binary, assets, save, NOW+1400, (CRAFT, form(5, 20))) as port:
            check("hunt retained", "Field Mouse" in ok(request(port, "/encounter")), True)
            check("sale without PR9", "Sell Rat Leather" in ok(request(port, "/inventory")), True)
            denied(port, save, 6, 20, "INSUFFICIENT_ITEMS")


def splits():
    """Snapshots after every transition, including every sparse row deletion."""
    s = town(14)
    yield packed(s, stacks=[(15, 5, 3)]), None, None
    # Three older pelts, then five stashed, then eleven newer. Stop inside
    # each group on successive transactions. Only PR8 owns this input age.
    for qty, held, stash, older, made, xp in [(1, 12, 5, 1, 1, 194), (2, 11, 2, 0, 3, 198),
                                            (6, 1, 0, 0, 9, 212)]:
        body = form(s["rev"], 20, qty)
        s.update(rev=s["rev"]+1, turns=64000-5*made, character_xp=xp)
        s["extra"][1] = held
        stacks = [(15, stash, older)] if stash else []
        skill = [(2, 8*made, 8*made, NOW, 0)]
        yield ledger(skill, [(LEATHER, made, 0, 0)]) + packed(s, stacks=stacks), CRAFT, body
    for action, qty, held, stash, extra in [
        ("deposit", 5, 4, 5, {}), ("withdraw", 1, 5, 4, {}),
        ("discard", 2, 5, 2, {"stash": 1}), ("sell-world", 3, 2, 2, {}),
        ("discard", 2, 0, 2, {"stash": 0}), ("withdraw", 2, 2, 0, {}),
        ("sell-world", 2, 0, 0, {}),
    ]:
        body = dict(rev=s["rev"], item=LEATHER, quantity=qty, **extra)
        s["rev"] += 1
        if action == "sell-world":
            s["gold"] += qty
        stock = [(LEATHER, held, stash, held if stash else 0)] if held or stash else []
        yield ledger(skill, stock) + packed(s), "/play/"+action, body


def potions():
    s = town()
    s["work"][1] = trained(15)
    # This pre-PR18 split has no age information. The first two moss
    # come from storage. The subsequent mushroom deposit creates an order.
    yield world(s, [(14, 6, 3), (16, 7, 0)]), None, None
    s.update(rev=38, turns=63995, character_xp=193)
    s["work"][1].update(xp=22506, window=6)
    stock = [(MANA, 1, 0, 0)]
    yield ledger(stock=stock) + world(s, [(14, 6, 1), (16, 7, 0)]), CRAFT, form(37, 42)
    s["rev"] = 39
    raw = ledger(stock=stock, orders=[(BASE+16, 4)]) + world(s, [(14, 6, 1), (16, 4, 3)])
    yield raw, "/play/deposit", dict(rev=38, item=BASE+16, quantity=3)
    for n in (1, 2):
        s.update(rev=39+n, turns=63995-14*n, character_xp=193+6*n)
        s["work"][1].update(xp=22506+22*n, window=6+22*n)
        remaining = 4-2*n
        orders = [(BASE+16, remaining)] if remaining else []
        goods = [(14, 7-n, 0), (16, remaining, 3), (62, n, 0)]
        yield ledger(stock=stock, orders=orders) + world(s, goods), CRAFT, form(38+n, 44)
    s.update(rev=42, gold=121)
    yield world(s, goods), "/play/sell-world", dict(rev=41, item=MANA, quantity=1)


def replay(binary, assets, rows, steps):
    with fixture(steps[0][0]) as save:
        retry = None
        for raw, path, body in steps[1:]:
            with resume(binary, assets, save, NOW, retry) as port:
                rev = body["rev"]
                if path == CRAFT:
                    recipe = body["recipe"]
                    if recipe == 44:
                        quote(port, save, rev, 44, 42-rev)
                        denied(port, save, rev, 44, "INSUFFICIENT_ITEMS", 43-rev)
                    if recipe == 20 and rev == 37:
                        denied(port, save, rev, 20, "INSUFFICIENT_ITEMS", 10)
                if path == "/play/sell-world":
                    item = body["item"]
                    row = rows[42 if item == MANA else 20]
                    with preserved(save):
                        page = ok(request(port, "/inventory"))
                        check("sale label", "Sell "+row["name"] in page, True)
                        check("sale price", f'{row["price"]} gold each' in page, True)
                        check("sale key", f'name="item" value="{item}"' in page, True)
                        if item == MANA:
                            check("mana", "1 in pack · 2 gold each · Combat only" in page, True)
                    reject(port, save, path, dict(body, quantity=99), 400, "INVALID_QUANTITY")
                page = commit(port, save, path, body, raw)
                if path == "/play/sell-world":
                    n = body["quantity"]
                    check("sold", f'Sold {n} × {row["name"]} · +{n*row["price"]} gold' in page, True)
                retry = path, body
        with preserved(save), resume(binary, assets, save, NOW, retry) as port:
            ok(request(port, "/storage"))
            compare_bytes(save.read_bytes(), steps[-1][0])


def barriers():
    # Each row names the quantity-one offer, the submitted quantity and the
    # actual refusal. A larger batch need not have the single item's status.
    s = town(2)
    s["turns"] = 4
    yield packed(s), 20, "Not enough turns", 1, "INSUFFICIENT_TURNS"
    s.update(turns=5)
    s["extra"][1] = 199998
    for n in (0, 100000, 2**32-1):
        yield packed(s), 20, 1, n, "INVALID_QUANTITY"
    yield packed(s), 20, 1, 99999, "INSUFFICIENT_TURNS"
    s = town(4)
    for count, offer, qty in [(999999, 1, 2), (1000000, "Output stack full", 1)]:
        yield ledger(stock=[(LEATHER, count, 0, 0)]) + packed(s), 20, offer, qty, "STOCK_LIMIT"
    yield ledger([(2, 10**9, 0, NOW, 99)]) + packed(s), 20, "Progress limit reached", 1, "PROGRESS_LIMIT"
    yield packed(town(2, 24)), 20, "Backpack over capacity", 1, "OVER_ENCUMBERED"
    full = ledger(stock=[(LEATHER, 0, 1, 0)]) + packed(town(2, 23))
    yield full, 20, "Needs a free backpack slot", 1, "BACKPACK_FULL"
    s = town(gear=23)
    s["stock"][0] = 2
    yield packed(s), 0, "Needs a free backpack slot", 1, "INVENTORY_FULL"
    s = town()
    goods = [(5, 2, 0)]
    yield world(s, goods), 12, "Skill level too low", 1, "INSUFFICIENT_LEVEL"
    s["work"][0] = trained(30)
    yield world(s, goods), 12, "Forge level too low · Visit Thornwall", 1, "FORGE_LEVEL_TOO_LOW"
    s["work"][1] = trained(15)
    # Missing second ingredient must leave the first one entirely intact.
    yield world(s, [(16, 2, 0)]), 44, "Missing ingredients", 1, "INSUFFICIENT_ITEMS"
    learned = rooms()[1][11].save
    check("room unlock", learned.split()[250], b"1")
    # Keep the real room history and supply only the missing inputs.
    unlocked = patch(learned, {17: 0, 18: 1, 48: 3})
    yield unlocked, 155, "Missing ingredients", 1, "INSUFFICIENT_ITEMS"
    ready = ledger(stock=[(LEATHER, 4, 0, 0)]) + unlocked
    yield ready, 155, "Equipment crafting is unavailable", 1, "EQUIPMENT_RECIPE"
    raw = patch(crowded()[0], {17: 0, 18: 1, 68: 2})
    check("PR18 exceeds file limit", 0 <= LIMIT-len(raw) < 40, True)
    yield raw, 20, 1, 1, "CAMPAIGN_LIMIT"


def boundaries(binary, assets, cases):
    for raw, recipe, offer, qty, code in cases:
        with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
            # The learned recipe follows twelve successful rooms. The other
            # fixtures start at the earlier revision, before those fights.
            revision, = re.findall(rb"\bPR[56] (\d+) ", raw)
            quote(port, save, int(revision), recipe, offer)
            denied(port, save, int(revision), recipe, code, qty)
            if recipe == 155:
                card = dict(cards(ok(request(port, "/recipes/6"))))[155]
                check("prior recipe", "Advanced · Learned · Vermin" in card, True)
    with fixture(packed(town(2))) as save, resume(binary, assets, save, NOW) as port:
        body = form(37, 20)
        for bad in (dict(rev=37, recipe=20), dict(body, quantity=""), dict(body, recipe="020"),
                    dict(body, quantity=-1), dict(body, quantity=2**32), dict(body, name=0),
                    [*body.items(), ("quantity", 1)]):
            reject(port, save, CRAFT, bad, 400, "INVALID_FORM")
        denied(port, save, 37, 196, "NOT_FOUND")
        denied(port, save, 36, 20, "STALE_FORM")
        quote(port, save, 37, 20, 1)


def stations():
    for zone, recipe, level, material, output, cost, gain in [
        (0, 10, 20, 3, 251, 18, 32), (7, 12, 30, 5, 253, 25, 45),
    ]:
        s = town()
        s["turns"] = cost
        s["work"][0] = trained(level)
        before = world(s, [(material, 4, 0)], zone)
        s["work"][0]["xp"] += gain
        s["work"][0]["window"] = gain
        s.update(rev=38, turns=0, character_xp=192+gain*3//10)
        after = ledger(stock=[(BASE+output, 1, 0, 0)]) + world(s, [(material, 2, 0)], zone)
        yield before, recipe, after


def exact(binary, assets, cases):
    for before, recipe, after in cases:
        with fixture(before) as save:
            with resume(binary, assets, save, NOW) as port:
                quote(port, save, 37, recipe, 1)
                denied(port, save, 37, recipe, "INSUFFICIENT_TURNS", 2)
                commit(port, save, CRAFT, form(37, recipe), after)
            with preserved(save), resume(binary, assets, save, NOW) as port:
                quote(port, save, 38, recipe, "Not enough turns")
                denied(port, save, 38, recipe, "INSUFFICIENT_TURNS")
                check("spent last turn", json.loads(ok(request(port, "/api/v1/turns")))["currentTurns"], 0)


def last_pair():
    # One available craft in a full backpack. The existing stack can merge.
    # Unclaimed pelts are neither spendable inputs nor additional occupied slots.
    s = town(2, 22)
    pending = dict(next_id=2, sessions=[(1, NOW, [(15, 2)])])
    start = ledger(stock=[(LEATHER, 999999, 1, 999999)]) + packed(s, **pending)
    s.update(rev=38, turns=63995, character_xp=194)
    s["extra"][1] = 0
    head = ledger([(2, 8, 8, NOW, 0)], [(LEATHER, 1000000, 1, 1000000)])
    made = head + packed(s, **pending)
    s.update(rev=39)
    s["extra"][1] = 2
    return start, made, head + packed(s, next_id=2)


def retries(binary, assets, saves):
    start, made, claimed = saves
    body = form(37, 20)
    for lost in (False, True):
        with fixture(start) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, 24, sessions=[1])
                quote(port, save, 37, 20, 1)
                denied(port, save, 37, 20, "INSUFFICIENT_ITEMS", 2)
                if lost:
                    named.unread(port, CRAFT, body, save)
                else:
                    barrier = Barrier(2, timeout=5)

                    def submit(_):
                        barrier.wait()
                        return request(port, CRAFT, body)

                    with ThreadPoolExecutor(2) as clients:
                        winner, loser = sorted(clients.map(submit, range(2)))
                    ok(winner)
                    error(loser, 409, "STALE_FORM")
                compare_bytes(save.read_bytes(), made)
            with resume(binary, assets, save, NOW, (CRAFT, body)) as port:
                storage(port, save, 23, sessions=[1])
                denied(port, save, 38, 20, "INSUFFICIENT_ITEMS")
                commit(port, save, "/play/claim", dict(rev=38, session=1, pick=0), claimed)
                storage(port, save, 24)
                denied(port, save, 39, 20, "STOCK_LIMIT")


def windows(starter):
    """Branch a starter save with synthetic pelts and silk, no skill history."""
    head, base = player(starter)
    yield NOW, None, head + patch(base, {68: 2506, 69: 3})
    # First new skill starts at birth despite a later first award. The
    # uncapped batch takes it through level ten and the character to six.
    at = NOW+1000
    base = patch(base, {0: 5, 1: 58481, 3: at, 22: 3007, 23: 10, 68: 4, 69: 3})
    tanning = (2, 10008, 10008, NOW, 9)
    yield at, form(4, 20, 1251), ledger([tanning], [(LEATHER, 1251, 0, 0)]) + head + base
    at = NOW+WINDOW-1
    base = patch(base, {0: 6, 1: 64795, 3: at, 68: 2})
    yield at, form(5, 20), ledger([tanning], [(LEATHER, 1252, 0, 0)]) + head + base
    weaving = (3, 8, 8, NOW, 0)
    base = patch(base, {0: 7, 1: 64790, 22: 3009, 69: 0})
    stock = [(LEATHER, 1252, 0, 0), (CLOTH, 1, 0, 0)]
    yield at, form(6, 22), ledger([tanning, weaving], stock) + head + base
    at += 1
    base = patch(base, {0: 8, 1: 64785, 3: at, 22: 3011, 68: 0})
    stock[0] = (LEATHER, 1253, 0, 0)
    yield at, form(7, 20), ledger([(2, 10016, 8, at, 9), weaving], stock) + head + base


def starter_path(raw):
    head, base = player(raw)
    mined = patch(base, {0: 2, 1: 64740, 20: 71072467, 22: 3, 24: 4,
                         30: 10, 31: 10, 42: 2, 45: 2})
    back = patch(mined, {0: 3, 17: 0, 18: 1})
    made = patch(back, {0: 4, 1: 64735, 22: 5, 42: 0, 48: 1, 55: 8, 56: 8})
    return head + mined, head + back, head + made


def birth():
    s = town()
    s.update(name=named.FIRST, rev=1, turns=86400, carry=0, hp=100, stamina=100, mana=50,
             seed=12345, zone=1, previous=0, discovered_at=NOW, character_xp=0, gold=0,
             attributes=5, tutorial=0, stats=dict.fromkeys(named.NAMES, 0), site=named.SITE,
             rack=[named.BUCKLER], practice=[0, 0, NOW, 0]*2)
    s["skills"] = [dict(s["work"][0]) for _ in range(3)]
    s["melee"] = dict(s["work"][0])
    for i, node in enumerate(s["nodes"]):
        node["remaining"] = 6 if i < 2 else 0
    raw = starter_save(s)
    named.initial(raw, named.FIRST)
    return raw


def characters(binary, assets, start, timeline):
    name, other = named.FIRST, named.SECOND
    with fixture(named.ROOT) as save, preserved(save):
        target = named.sibling(save, name)
        with resume(binary, assets, save, NOW) as port:
            for who in (name, other):
                with named.untouched(save, who):
                    named.scoped(request(port, named.CREATE, dict(name=who)), who, 1)
                    named.initial(named.sibling(save, who).read_bytes(), who)
            compare_bytes(target.read_bytes(), start)
            mined, back, made = starter_path(start)
            with named.untouched(save, name):
                named.view(port, name, 1, "/play/gather", node=0, turns=60)
                compare_bytes(target.read_bytes(), mined)
                named.view(port, name, 2, "/play/travel", destination=0)
                compare_bytes(target.read_bytes(), back)
                path = f"/c/{name}"+CRAFT
                page = named.view(port, name, 3, "/recipes/0")
                check("starter recipes", page.values(path, "recipe"), ["0", "4"])
                copied = next({field["name"]: field["value"] for field in controls}
                              for action, controls in page.forms if action == path)
                check("starter submission", copied, dict(player=name, rev="3", recipe="0", quantity="1"))
                with named.untouched(save):
                    error(request(port, f"/c/{other}"+CRAFT, copied), 400, "WRONG_CHARACTER")
                    error(request(port, CRAFT, copied), 400, "INVALID_FORM")
                named.scoped(request(port, path, copied), name, 4)
                compare_bytes(target.read_bytes(), made)
        with named.untouched(save), resume(binary, assets, save, NOW) as port:
            error(request(port, path, copied), 409, "STALE_FORM")
            balance(named.view(port, name, 4, "/talents"), 5, 0)
        # Test-only inventory injection while the server is stopped.
        (_, _, supplied), *steps = timeline
        target.write_bytes(supplied)
        with preserved(named.sibling(save, other)):
            for at, body, expected in steps:
                with resume(binary, assets, save, at) as port:
                    page = named.scoped(request(port, path, dict(player=name, **body)), name, body["rev"]+1)
                    compare_bytes(target.read_bytes(), expected)
                    if body["rev"] == 5:
                        check("capped award", "+0 Tanning XP · +0 character XP" in page.html, True)
                    balance(named.view(port, name, body["rev"]+1, "/talents"), 14, 0)
            with named.untouched(save), resume(binary, assets, save, NOW+WINDOW) as port:
                skills = named.view(port, name, 8, "/skills").html
                for label in ("Tanning · Level 10", "10,016 XP · 9 skill points",
                              "Weaving · Level 1", "Refining · Level 1"):
                    check(label, label in skills, True)
                check("second campaign", named.api(port, other, "turns")["currentTurns"], 64800)


def corruptions():
    s = town()
    inner = world(s, [(0, 2, 1), (1, 2, 0)])
    valid = ledger([(2, 8, 8, NOW, 0)], [(LEATHER, 2, 1, 2)], [(BASE, 1)]) + inner
    broken = [valid[:-1], valid+b"0", valid.replace(b"PR18 ", b"PR18  ", 1),
              valid.replace(b"PR18 1 ", b"PR18 01 ", 1), valid.replace(inner, valid)]
    for fields in [
        "128", "0 0 0", "0 36", "0 0 89", "0 1 100000247 1 0 0 0", "0 1 100000283 1 0 0 0",
        "0 1 100000261 0 0 0 0", "0 1 100000261 1000001 1 0 0", "0 1 100000261 1 1000001 0 0",
        "0 1 100000261 1 0 1 0", "0 1 100000261 1 1 2 0", "0 2 100000261 1 0 0 100000261 1 0 0 0",
        "0 2 100000262 1 0 0 100000261 1 0 0 0", "0 0 1 100000088 1", "0 0 1 100000000 0",
        "0 0 1 100000000 3", "0 0 1 100000001 1", "0 0 2 100000000 1 100000000 1",
        f"1 0 0 {NOW} 0 0 0", f"1 8 9 {NOW} 0 0 0", f"1 8 8 {NOW} 1 0 0",
    ]:
        broken.append(f"PR18 {fields} ".encode()+inner)
    broken.append(ledger(orders=[(BASE, 1)]) + packed(s))
    broken.append(ledger(stock=[(MANA, 1, 0, 0)]) + encode(1, HERO, epoch=NOW))
    return valid, broken


def invalid(binary, assets, valid, broken):
    with fixture(valid) as save, preserved(save), resume(binary, assets, save, NOW) as port:
        ok(request(port, "/storage"))
    for i, raw in enumerate(broken):
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except (AssertionError, subprocess.TimeoutExpired) as exc:
                raise AssertionError(f"malformed PR18 #{i}") from exc
    future = patch(valid, {3: NOW+1})
    with fixture(future) as save:
        refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
        refused_start(binary, assets, save, NOW+1, "INVALID_SAVE")


def archived():
    # Supply three silk beside a real, narrow PR17 forest report and PR8 stash.
    head, base = player(mixed_saves()[2])
    start = head + patch(base, {17: 0, 18: 1, 69: 3})
    after = ledger([(3, 8, 8, NOW, 0)], [(CLOTH, 1, 0, 0)]) + head + patch(
        base, {0: 44, 1: 63945, 17: 0, 18: 1, 22: 194})
    return start, after


def history(binary, assets, saves):
    start, after = saves
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            log = report(ok(request(port, "/encounter")), MIXED)
            commit(port, save, CRAFT, form(43, 22), after)
        with preserved(save), resume(binary, assets, save, NOW) as port:
            check("PR17 replay", report(ok(request(port, "/encounter")), MIXED), log)


def run(game, binary=None, assets=None):
    rows = source(game)
    full, route = stocked(), mouse_path()
    fifo, drinks = list(splits()), list(potions())
    blocked, limits = list(barriers()), list(stations())
    start, race, archive = birth(), last_pair(), archived()
    starter = starter_path(start)
    timeline = list(windows(starter[-1]))
    valid, broken = corruptions()
    # Verify the sparse format against literal examples independently of
    # the formatter. Freeze projections before the first HTTP observation.
    check("trailing PR9", drinks[-1][0].startswith(b"PR9 "), True)
    check("last pair", race[1].split(b"PR8")[0],
          b"PR18 1 8 8 1700000000000 0 1 100000261 1000000 1 1000000 0 ")
    check("two clocks", timeline[-1][2].split(b"PR14")[0],
          b"PR18 3 10016 8 1700043200000 9 8 8 1700000000000 0 2 100000261 1253 0 0 100000263 1 0 0 0 ")
    check("old report", b" PR17 1 " in archive[1], True)
    check("malformed cases", len(set(broken)), len(broken))
    fixtures = [full, route[0], route[1].fight_save, route[1].rest_save, route[2].fight_save,
                *route[3:], *(step[-1] for step in next(trips())[1]), start, *starter, *race, *archive,
                *(raw for raw, *_ in fifo + drinks + blocked), *(raw for _, _, raw in timeline),
                *(raw for before, _, after in limits for raw in (before, after)), valid]
    for raw in fixtures:
        check("fixture bounds", raw.endswith(b"\n") and len(raw) <= LIMIT, True)
    result = dict(referenceOnly=binary is None, revision=PIN,
                  recipes=len(rows), projections=len(fixtures), malformed=len(broken)+2,
                  seed_sha256=sha256(canonical(rows).encode()).hexdigest(),
                  saves_sha256=sha256(b"".join(fixtures)).hexdigest())
    if binary is not None:
        for case, args in [
            (first_day, ()), (hunt, (route,)), (characters, (start, timeline)),
            (catalogue, (rows, full)), (boundaries, (blocked,)), (exact, (limits,)),
            (replay, (rows, fifo)), (replay, (rows, drinks)), (history, (archive,)),
            (retries, (race,)), (invalid, (valid, broken)),
        ]:
            case(binary, assets, *args)
        result.update(passed=["first_day", "mouse_drops", "named", "windows", "catalogue",
                              "boundaries", "stations", "fifo", "potions", "PR17", "race",
                              "lost_reply", "pending", "malformed"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--game", type=Path)
    parser.add_argument("binary", type=Path, nargs="?")
    parser.add_argument("assets", type=Path, nargs="?")
    args = parser.parse_args()
    if args.reference_only:
        if args.binary or args.assets:
            parser.error("--reference-only takes no binary or assets")
        print(canonical(run(args.game)))
    else:
        if not args.binary or not args.assets:
            parser.error("supply BINARY ASSETS or --reference-only")
        print(canonical(run(args.game, args.binary.resolve(), args.assets.resolve())))
