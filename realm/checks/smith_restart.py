"""Individual equipment in private, fixed-clock games. Node 24 reads pinned Git blobs.

python3 -B realm/checks/smith_restart.py --reference-only --game ../turns-lab
python3 -B realm/checks/smith_restart.py BINARY ASSETS

The named miner starts at creation. All root games have synthetic supplies
or progress. Project the entire transcript before observing any HTTP result.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from threading import Barrier

import arrival_restart as named
from artisan_restart import CLOTH, CRAFT, LEATHER, PIN, birth, denied, form, ledger, quote, town, world
from build_restart import journal, player
from compare import ROOT, canonical, check, request
from gear_restart import EQUIP, REMOVE, REPAIR, ROOM
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import word
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture, ok, preserved, refused_start, reject
from outfit_restart import SELL, rack, tracked, worn
from pack_restart import packed, storage
from site_bench import mice, schedule as rooms
from site_restart import crowded
from styles_restart import practice
from upgrade import resume
from world_restart import TRAVEL


def reference(game):
    if game is None:
        game = ROOT / "game" if (ROOT / "game").is_dir() else ROOT.parent / "turns-lab"
    cmd = ["node", str(Path(__file__).with_name("smith-campaigns.mjs")), "--game", str(game)]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("pin", data["revision"], PIN)
    return data


def tag(first=1):
    return f"PR19 {first} ".encode("ascii")


def root_head(skills, first=1):
    # The first individual order opens PR13 for campaigns without practice.
    return tag(first) + ledger(skills) + practice()


def item(serial, roll, equipped=False, maximum=None, current=None):
    identity = tracked(serial, roll["kind"], roll["rarity"])
    if maximum is None:
        maximum = roll["maximum"]
    return identity, maximum * 100 if current is None else current, maximum, 2 + equipped, roll["code"]


@dataclass(frozen=True)
class Step:
    raw: bytes
    path: str = ""
    body: dict | None = None
    # Optional observations after the action, including after a restart.
    slots: tuple = ()
    stat: str = ""
    refusal: tuple = ()


def miner(o):
    start = birth()
    yield Step(start, named.CREATE, dict(name=named.FIRST))
    head, base = player(start)
    seed, gems = 12345, 0
    for _ in range(6):
        seed = word(seed)
        gems += seed / 2**32 < .03
    helm = o["helm"]
    check("starter draws", (seed, gems), (helm["seed"], 2))
    base = patch(base, {0: 2, 1: 64620, 20: seed, 22: 9, 24: 0, 30: 30, 31: 30, 42: 6, 45: gems})
    yield Step(head + base, "/play/gather", dict(rev=1, node=0, turns=180))
    base = patch(base, {0: 3, 17: 0, 18: 1})
    yield Step(head + base, TRAVEL, dict(rev=2, destination=0))
    base = patch(base, {0: 4, 1: 64605, 22: 16, 42: 0, 48: 3, 55: 24, 56: 24})
    yield Step(head + base, CRAFT, form(3, 0, 3))
    # One regenerated turn. First armorsmithing award retains the birth clock.
    base = patch(base, {0: 5, 1: 64596, 3: NOW+1000, 20: helm["next"], 22: 20, 48: 0})
    outer = tag(2) + ledger([(5, 15, 15, NOW, 0)]) + head.split(b"PR12 ")[0]
    row = item(2, helm)
    yield Step(outer + rack(3, [named.BUCKLER, row]) + base, CRAFT, form(4, 74))
    yield Step(outer + rack(3, [named.BUCKLER, item(2, helm, True)]) + patch(base, {0: 6}),
               EQUIP, dict(rev=5, item=row[0]))


def blades(o):
    """Stashed weapon, combat, paid repair, sale and retirement, then another order."""
    s = town()
    sword = o["sword"]
    s["seed"], s["goods"][1] = sword["seed"], 6
    yield Step(packed(s))
    history = {}
    head = root_head([(4, 15, 15, NOW, 0)])
    row = item(1, sword)
    identity = row[0]
    cargo = dict(item=identity+18, quantity=1)

    def save(stored=False):
        return (head + rack(2, [row] if row else [], history)
                + packed(s, gear=[identity] if stored else []))

    s.update(rev=38, seed=sword["next"], turns=63990, character_xp=196)
    s["goods"][1] = 3
    yield Step(save(), CRAFT, form(37, 59), (2, 24))
    s["rev"] = 39
    yield Step(save(True), "/play/deposit", dict(rev=38, **cargo), (1, 24),
               refusal=(SELL, dict(rev=39, item=identity), 400, "ITEM_IN_STASH"))
    s["rev"] = 40
    row = item(1, sword, True)
    attack = f'Attack combines Melee 100 + Strength 0 + gear {o["attack"]}.'
    yield Step(save(True), EQUIP, dict(rev=39, item=identity), (1, 24), attack,
               ("/play/discard", dict(rev=40, stash=1, **cargo), 400, "ITEM_EQUIPPED"))
    s.update(rev=41, zone=1, previous=0)
    yield Step(save(True), TRAVEL, dict(rev=40, destination=1))

    # At melee 100 the extra three attack points preserve the benchmark's
    # two guaranteed one-hit kills. No changes to accuracy, dodge or loot.
    end, damage, stack, qty, learned, gear = mice(s["seed"], 0)
    check("two mice", (end, damage, stack, qty, learned, gear), (o["roomEnd"], 1, 1, 3, 0, 0))
    site = s["journey"]["sites"].pop()["id"]
    log = [NOW, site, 1, 1, 125, 202, 53, 100, s["seed"], 119, 2,
           *([1, 0, 0]*2), *([0]*9), 1, 1, 0, 0, 8, 2]
    s.update(rev=42, hp=124, turns=63890, seed=end, recipes=0, roomLog=log, character_xp=198)
    s["melee"].update(xp=1_000_008, window=8)
    s["extra"][stack] = qty
    history = {2: worn(weapon=sword["code"])}
    row = item(1, sword, True, current=o["remaining"])
    yield Step(save(True), ROOM, dict(rev=41, site=site), stat=attack)
    s.update(rev=43, turns=63890-o["spent"], seed=word(end))
    row = item(1, sword, True, o["repaired"])
    yield Step(save(True), REPAIR, dict(rev=42, item=identity), stat=attack)
    s["rev"] = 44
    row = item(1, sword, False, o["repaired"])
    yield Step(save(True), REMOVE, dict(rev=43, slot=101))
    s.update(rev=45, zone=0, previous=1)
    yield Step(save(True), TRAVEL, dict(rev=44, destination=0))
    s["rev"] = 46
    yield Step(save(), "/play/withdraw", dict(rev=45, **cargo), (3, 24))
    s.update(rev=47, gold=119+o["gold"])
    row = None
    yield Step(save(), SELL, dict(rev=46, item=identity),
               (2, 24), refusal=(EQUIP, dict(rev=47, item=identity), 404, "NOT_FOUND"))
    replacement = o["replacement"]
    check("after repair", replacement["seed"], s["seed"])
    s.update(rev=48, turns=s["turns"]-10, seed=replacement["next"], character_xp=202)
    s["goods"][1] = 0
    yield Step(root_head([(4, 30, 30, NOW, 0)]) + rack(3, [item(2, replacement)], history) + packed(s),
               CRAFT, form(47, 59), (2, 24))


def lucky(o):
    # One older plank, then three stored, then five newer. Even one sword
    # would cross 12,100 XP. Only the next order gets the durability bonus.
    s = town()
    ring, pair, later = o["ring"], o["pair"], o["later"]
    s.update(seed=ring["seed"])
    s["goods"][0], s["goods"][1], s["goods"][4] = 3, 6, 1
    stash = [(8, 3, 1)]
    smith = (4, 12090, 0, NOW, 9)
    yield Step(ledger([smith]) + packed(s, stacks=stash))
    s.update(rev=38, seed=ring["next"], turns=63990, character_xp=196)
    s["goods"][0] = s["goods"][4] = 0
    jewel = (8, 15, 15, NOW, 0)
    head = root_head([smith, jewel])
    yield Step(head + rack(2, [item(1, ring)]) + packed(s, stacks=stash), CRAFT, form(37, 140))
    s["rev"] = 39
    active = item(1, ring, True)
    yield Step(head + rack(2, [active]) + packed(s, stacks=stash), EQUIP, dict(rev=38, item=active[0]),
               stat=f'Gear luck <b>+{o["luck"]}</b>')
    s.update(rev=40, seed=pair[-1]["next"], turns=63970, character_xp=205)
    s["goods"][1] = 3
    rows = [active, item(2, pair[0]), item(3, pair[1])]
    head = root_head([(4, 12120, 30, NOW, 10), jewel])
    yield Step(head + rack(4, rows) + packed(s), CRAFT, form(39, 59, 2), (3, 24))
    s.update(rev=41, seed=later["next"], turns=63960, character_xp=209)
    s["goods"][1] = 0
    head = root_head([(4, 12135, 45, NOW, 10), jewel])
    yield Step(head + rack(5, rows + [item(4, later)]) + packed(s), CRAFT, form(40, 59), (3, 24))


def packs(o):
    s = town(gear=20)
    epic, common = o["bags"]
    large, small = o["capacity"]
    s.update(seed=epic["seed"], character_xp=1_000_000, attributes=99)
    tail = (7, 1250, 0, NOW, 4)
    stock = [(LEATHER, 6, 0, 0), (CLOTH, 12, 0, 0)]
    stash = [(8, 39, 0)]
    yield Step(ledger([tail], stock) + packed(s, stacks=stash))
    s.update(rev=38, seed=common["next"], character_xp=1_000_015, turns=63960)
    tail = (7, 1300, 50, NOW, 4)
    head = root_head([tail])
    a, b = item(1, epic), item(2, common)
    rows = [a, b]
    yield Step(head + rack(3, rows) + packed(s, stacks=stash), CRAFT, form(37, 191, 2), (22, 24))
    s["rev"] = 39
    rows[0] = item(1, epic, True)
    yield Step(head + rack(3, rows) + packed(s, stacks=stash), EQUIP, dict(rev=38, item=a[0]), (21, large))
    rows.extend(item(i, r) for i, r in enumerate(o["load"], 3))
    s.update(rev=40, seed=o["load"][-1]["next"], character_xp=1_000_069, turns=63840)
    head = root_head([(4, 180, 180, NOW, 1), tail])
    stash = [(8, 3, 0)]
    yield Step(head + rack(15, rows) + packed(s, stacks=stash), CRAFT, form(39, 59, 12), (33, large))
    s["rev"] = 41
    rows[:2] = [a, item(2, common, True)]
    yield Step(head + rack(15, rows) + packed(s, stacks=stash), EQUIP, dict(rev=40, item=b[0]), (33, small),
               refusal=(CRAFT, form(41, 59), 400, "OVER_ENCUMBERED"))
    s["rev"] = 42
    rows[:2] = [item(1, epic, True), b]
    yield Step(head + rack(15, rows) + packed(s, stacks=stash), EQUIP, dict(rev=41, item=a[0]), (33, large))


def learned(o):
    # Keep the actual PR6 unlock, loot and prior room report. Supply leather
    # and ingots while stopped and place the character back in town.
    base = patch(rooms()[1][11].save, {17: 0, 18: 1, 48: 3})
    gloves = o["gloves"]
    check("learned", [int(base.split()[i+1]) for i in (0, 20, 67, 249)], [49, gloves["seed"], 23, 1])
    yield Step(ledger(stock=[(LEATHER, 4, 0, 0)]) + base)
    base = patch(base, {0: 50, 1: 62785, 20: gloves["next"], 22: 222, 48: 0, 67: 15})
    head = root_head([(6, 20, 20, NOW, 0)])
    row = item(1, gloves)
    yield Step(head + rack(2, [row]) + base, CRAFT, form(49, 155),
               refusal=(SELL, dict(rev=50, item=row[0]), 400, "NOT_SELLABLE"))
    yield Step(head + rack(2, [item(1, gloves, True)]) + patch(base, {0: 51}), EQUIP,
               dict(rev=50, item=row[0]))


def last(o, champion=False, serial=1):
    """Admit exactly one order, by balance, entitlement or remaining serials."""
    s = town()
    r = o["paid" if champion else "ordinary"]
    s.update(turns=10 if serial == 1 else 64000, champion_until=NOW+int(champion), seed=r["seed"])
    s["goods"][1] = 6
    start = packed(s) if serial == 1 else rack(serial) + world(s, [])
    code = "INSUFFICIENT_TURNS" if serial == 1 else "CAMPAIGN_LIMIT"
    yield Step(start, refusal=(CRAFT, form(37, 59, 2), 400, code))
    s.update(rev=38, seed=r["next"], turns=s["turns"]-10, character_xp=196)
    s["goods"][1] = 3
    inner = packed(s) if serial == 1 else world(s, [])
    raw = root_head([(4, 15, 15, NOW, 0)], serial) + rack(serial+1, [item(serial, r)]) + inner
    yield Step(raw, CRAFT, form(37, 59), (2, 32 if champion else 24),
               refusal=(CRAFT, form(38, 59), 400, code))


def final_unit(o):
    # A pending pelt remains unclaimed throughout, even on stale retries.
    s = town(gear=22)
    r = o["ordinary"]
    s["seed"], s["goods"][1] = r["seed"], 3
    pending = dict(next_id=2, sessions=[(1, NOW, [(15, 2)])])
    start = packed(s, **pending)
    s.update(rev=38, turns=63990, seed=r["next"], character_xp=196)
    s["goods"][1] = 0
    made = root_head([(4, 15, 15, NOW, 0)]) + rack(2, [item(1, r)]) + packed(s, **pending)
    return start, made


def barriers():
    for gear, qty, code in [(23, 1, "BACKPACK_FULL"), (22, 2, "BACKPACK_FULL"),
                            (24, 1, "OVER_ENCUMBERED")]:
        s = town(gear=gear)
        s["goods"][1] = qty*3
        yield packed(s), 59, qty, code
    s = town()
    s["goods"][0] = 3
    yield packed(s), 140, 1, "INSUFFICIENT_ITEMS"
    yield packed(s), 155, 1, "RECIPE_NOT_UNLOCKED"
    yield packed(s), 191, 1, "INSUFFICIENT_LEVEL"
    s["goods"][1] = 3
    yield packed(s), 59, 0, "INVALID_QUANTITY"
    yield ledger([(4, 10**9, 0, NOW, 99)]) + packed(s), 59, 1, "PROGRESS_LIMIT"
    full = patch(crowded()[0], {17: 0, 18: 1, 49: 3})
    check("PR19 and rack cannot fit", 0 <= LIMIT-len(full) < 30, True)
    yield full, 59, 1, "CAMPAIGN_LIMIT"


def malformed(o, games):
    # Start from independently projected successes, also opened by replay.
    valid = games["weapon"][1].raw
    row = item(1, o["sword"])
    old = rack(2, [row])
    head, marker, inner = valid.partition(old)
    check("canonical item", marker, old)

    def broken(*rows):
        return head + rack(1+len(rows), rows) + inner

    for prefix in [b"", b"PR19 0 ", b"PR19 01 ", b"PR19 2 ", b"PR19 1 PR19 1 "]:
        yield prefix + valid.removeprefix(tag())
    yield root_head([(4, 14, 14, NOW, 0)]) + old + inner  # below minimum award
    identity, current, maximum, flag, code = row
    for i, value in [(0, identity-1), (0, identity+1), (0, identity+1000),
                     (1, current+1), (2, maximum+1), (3, 4),
                     (4, 0), (4, 2**32), (4, code+1), (4, code-256),
                     (4, code & 0xff00ffff), (4, o["ordinary"]["code"])]:
        yield broken((*row[:i], value, *row[i+1:]))
    yield broken((identity, 0, 0, flag, code))
    yield broken(row, row)
    yield broken(item(1, o["sword"], True), item(2, o["sword"], True))
    yield broken(item(2, o["sword"]), row)
    pack = games["capacity"][1].raw
    yield pack.replace(rack(3, [item(1, o["bags"][0]), item(2, o["bags"][1])]),
                       rack(3, [item(1, o["bags"][0], maximum=1), item(2, o["bags"][1])]))
    # The live sword is gone. Attack code in the wrong slot or with a
    # missing middle roll is still invalid in a retained room record.
    retired = games["weapon"][-2].raw
    for past in (worn(chest=code), worn(weapon=code & 0xff00ffff)):
        yield retired.replace(rack(2, past={2: worn(weapon=code)}), rack(2, past={2: past}))


def created_ids(step, named_game):
    fields = step.raw.split(b"PR12 ")[1].split()
    # All rows in these projections are crafted except the starter buckler.
    offset = 2 + 4*named_game
    count = int(fields[1]) - named_game
    rows = [list(map(int, fields[offset+5*i:offset+5*i+5])) for i in range(count)]
    new = rows[-step.body["quantity"]:]
    check("output count", len(new), step.body["quantity"])
    check("new and unworn", all(hp == maximum*100 and flag == 2 for _, hp, maximum, flag, _ in new), True)
    return [row[0] for row in new]


def receipt(page, step, prefix=""):
    ids = created_ids(step, bool(prefix))
    check("craft receipt", f"Crafted {len(ids)} × " in page.html, True)
    expected = [f"{prefix}/equipment#gear-{i}" for i in ids]
    check("created links in order", [link for link in page.links if link in expected], expected)


def character(binary, assets, steps):
    name = named.FIRST
    prefix = f"/c/{name}"
    with fixture(named.ROOT) as save, preserved(save):
        target = named.sibling(save, name)
        with resume(binary, assets, save, NOW) as port:
            named.scoped(request(port, named.CREATE, steps[0].body), name, 1)
            compare_bytes(target.read_bytes(), steps[0].raw)
            for step in steps[1:4]:
                named.view(port, name, path=step.path, **step.body)
                compare_bytes(target.read_bytes(), step.raw)
        at = NOW+1000
        craft, equip = steps[-2:]
        with resume(binary, assets, save, at) as port:
            page = named.view(port, name, 4, "/recipes/5")
            path = prefix + CRAFT
            fields, = [{f["name"]: f["value"] for f in controls}
                       for action, controls in page.forms if action == path]
            check("named order", fields, named.priced(dict(player=name, rev=4, recipe=74, quantity=1)))
            with named.untouched(save):
                error(request(port, path, dict(fields, player=named.SECOND)), 400, "WRONG_CHARACTER")
            receipt(named.scoped(request(port, path, fields), name, 5), craft, prefix)
            compare_bytes(target.read_bytes(), craft.raw)
        with resume(binary, assets, save, at) as port:
            reject(port, target, path, fields, 409, "STALE_FORM")
            page = named.view(port, name, 5, "/equipment")
            check("helm available", str(equip.body["item"]) in page.values(prefix+EQUIP, "item"), True)
            named.view(port, name, path=EQUIP, **equip.body)
            compare_bytes(target.read_bytes(), equip.raw)
        with named.untouched(save), resume(binary, assets, save, at) as port:
            page = named.view(port, name, 6, "/equipment")
            check("helm worn", "103" in page.values(prefix+REMOVE, "slot"), True)
            compare_bytes(target.read_bytes(), equip.raw)


def replay(binary, assets, steps):
    retry = log = None
    with fixture(steps[0].raw) as save:
        for i, step in enumerate(steps):
            with resume(binary, assets, save, NOW, retry) as port:
                compare_bytes(save.read_bytes(), step.raw)
                if step.slots:
                    storage(port, save, *step.slots)
                if step.stat:
                    with preserved(save):
                        check("working stats", step.stat in ok(request(port, "/equipment")), True)
                if step.refusal:
                    reject(port, save, *step.refusal)
                if log:
                    with preserved(save):
                        check("retained fight", journal(ok(request(port, "/room-log"))), log)
                if i+1 == len(steps):
                    break
                action = steps[i+1]
                retry = action.path, action.body
                html = ok(request(port, *retry))
                compare_bytes(save.read_bytes(), action.raw)
                if action.path == ROOM:
                    log = journal(html)
                    check("actual combat", "Hits dealt 2 · Hits taken 1" in log, True)
                elif action.path == CRAFT:
                    receipt(named.Page(html), action)


def retries(binary, assets, saves):
    start, made = saves
    body = form(37, 59)
    for lost in (False, True):
        with fixture(start) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, 23, sessions=[1])
                quote(port, save, 37, 59, 1)
                denied(port, save, 36, 59, "STALE_FORM")
                if lost:
                    named.unread(port, CRAFT, body, save)
                else:
                    gate = Barrier(2, timeout=5)

                    def submit(_):
                        gate.wait()
                        return request(port, CRAFT, body)

                    with ThreadPoolExecutor(2) as clients:
                        winner, loser = sorted(clients.map(submit, range(2)))
                    ok(winner)
                    error(loser, 409, "STALE_FORM")
                compare_bytes(save.read_bytes(), made)
            with resume(binary, assets, save, NOW, (CRAFT, body)) as port:
                storage(port, save, 23, sessions=[1])
                denied(port, save, 38, 59, "INSUFFICIENT_ITEMS")
                compare_bytes(save.read_bytes(), made)


def run(game, binary=None, assets=None):
    o = reference(game)
    games = {name: list(route(o)) for name, route in [
        ("miner", miner), ("weapon", blades), ("luck", lucky), ("capacity", packs),
        ("learned", learned), ("expired", last),
    ]}
    games["champion"] = list(last(o, champion=True))
    games["serial"] = list(last(o, serial=3_000_000))
    race = final_unit(o)
    blocked = list(barriers())
    broken = list(malformed(o, games))
    valid = games["weapon"][1].raw
    future = valid.replace(ledger([(4, 15, 15, NOW, 0)]), ledger([(4, 15, 15, NOW+1, 0)]))
    check("literal first roll", valid.startswith(
        b"PR19 1 PR18 4 15 15 1700000000000 0 0 0 PR13 0 0 1700000000000 0 0 0 1700000000000 0 0 0 "
        b"PR12 2 1 1000000184 7000 70 2 286331173 0 PR5 "), True)
    check("distinct corruptions", len(set(broken + [future])), len(broken)+1)
    saves = [step.raw for steps in games.values() for step in steps] + list(race) + [b[0] for b in blocked]
    check("no positive corrupted", set(saves).isdisjoint(broken + [future]), True)
    for raw in saves:
        check("canonical envelope", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
    actions = orders = pieces = 0
    for name, steps in games.items():
        for step in steps:
            if not step.path:
                continue
            actions += 1
            rev = int(player(step.raw)[1].split()[1])
            check("single revision", rev, step.body.get("rev", 0)+1)
            if step.path == CRAFT and step.body["recipe"] >= 59:
                orders += 1
                pieces += len(created_ids(step, name == "miner"))
    summary = dict(referenceOnly=binary is None, revision=PIN, campaigns=list(games),
                   planned=dict(actions=actions, orders=orders, pieces=pieces, barriers=len(blocked),
                                malformed=len(broken)+2, race=1, lostReply=1),
                   projections=len(saves), limitBytes=LIMIT, playerReachable=["miner"],
                   synthetic="Root campaigns use supplied stock, progress, seeds or prior reports.",
                   limits="Selected recipes and fixed clocks. No browser, live game or disk fault injection.",
                   reference_sha256=sha256(canonical(o).encode()).hexdigest(),
                   saves_sha256=sha256(b"".join(saves)).hexdigest())
    if binary is not None:
        character(binary, assets, games["miner"])
        for name, steps in games.items():
            if name != "miner":
                replay(binary, assets, steps)
        retries(binary, assets, race)
        for raw, recipe, qty, code in blocked:
            with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
                denied(port, save, 37, recipe, code, qty)
        for i, raw in enumerate(broken):
            with fixture(raw) as save:
                try:
                    refused_start(binary, assets, save, NOW, "INVALID_SAVE")
                except (AssertionError, subprocess.TimeoutExpired) as exc:
                    raise AssertionError(f"malformed PR19 #{i}") from exc
        with fixture(future) as save:
            refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
            refused_start(binary, assets, save, NOW+1, "INVALID_SAVE")
        summary["passed"] = [*games, "race", "lost_reply", "barriers", "malformed"]
    return summary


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
