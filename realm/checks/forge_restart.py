"""Forge projections and fixed-clock Linux loopback replays in disposable games.

python3 -B realm/checks/forge_restart.py --reference-only --game ../turns-lab
python3 -B realm/checks/forge_restart.py BINARY ASSETS [--game PATH]

Only the named miner starts at creation. All other inventories, skill levels,
clocks and seeds are supplied. Project every byte before starting any server.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import subprocess
from threading import Barrier

import arrival_restart as named
from artisan_restart import PIN, town, world
from build_compare import prefix as profile
from build_restart import journal, player
from compare import ROOT, canonical, check, request
from gear_restart import EQUIP, REMOVE, REPAIR, ROOM
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import word
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture, ok, preserved, refused_start, reject
from outfit_restart import SELL, key, rack, tracked, worn
from pack_restart import packed, storage
from site_bench import mice
from site_restart import crowded
from smith_restart import Step, item, miner, root_head
from upgrade import resume
from world_compare import BASE
from world_restart import TRAVEL

UP = "/play/forge-upgrade"
ROLL = "/play/forge-reroll"


def reference(game):
    if game is None:
        game = ROOT / "game" if (ROOT / "game" / ".git").exists() else ROOT.parent / "turns-lab"
    cmd = ["node", Path(__file__).with_name("forge-plans.mjs"), "--game", game]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("original revision", data["revision"], PIN)
    return data


def overlay(changed, *pairs):
    fields = [changed, len(pairs)]
    for identity, effect in pairs:
        fields.extend((identity, effect["code"]))
    return b"PR21 " + " ".join(map(str, fields)).encode("ascii") + b" "


def proposal(rev, target, other):
    return dict(rev=rev, item=target, sacrifice=other)


@dataclass(frozen=True)
class Order(Step):
    result: dict | None = None
    survivor: int = 0


def settle(s, result, target, other, *, serial=None):
    body = proposal(s["rev"], target, other)
    s.update(rev=s["rev"]+1, turns=s["turns"]-result["cost"], seed=result["next"])
    path = ROLL if result["wire"][0] else UP
    return dict(path=path, body=body, result=result,
                survivor=(serial or target) if result["status"] != 3 else 0)


def newcomer(o):
    # Play through the first craft. Unequip the original offhand, leaving
    # the helmet in the backpack. No purchases, seeded stock or edited clock.
    steps = list(islice(miner(o), 5))
    yield from steps
    head, base = player(steps[-1].raw)
    helm = item(2, o["helm"])
    before = rack(3, [named.BUCKLER, helm])
    check("birth grant and craft", head.endswith(before), True)
    head = head.removesuffix(before)
    loose = (*named.BUCKLER[:3], 0)
    yield Step(head + rack(3, [loose, helm]) + patch(base, {0: 6}), REMOVE, dict(rev=5, slot=102))
    result = o["named"]
    raw = overlay(1, (helm[0], result)) + head + rack(3, [helm])
    raw += patch(base, {0: 7, 1: 64596-result["cost"], 20: result["next"]})
    yield Order(raw, UP, proposal(6, helm[0], loose[0]), result=result, survivor=helm[0])


def blades(o):
    # Two uncommon and two rare swords. Keep the target stashed through
    # upgrade, combat, repair and rerolls. The report predates both rerolls.
    s = town()
    s.update(seed=90553031)
    sword, rare = o["sword"], o["rare"]
    rows = [item(i, sword if i <= 2 else rare) for i in range(1, 5)]
    target = rows[0][0]
    history = {}
    head = root_head([(4, 60, 60, NOW, 0)])

    def save(prefix, stored=True):
        return (prefix + head + rack(5, rows, history)
                + packed(s, gear=[target] if stored else []))

    yield Step(save(b""), slots=(3, 24))
    blade = o["blade"]
    order = settle(s, blade, target, rows.pop(1)[0])
    prefix = overlay(1, (target, blade))
    yield Order(save(prefix), slots=(2, 24), **order)
    s["rev"] = 39
    rows[0] = item(1, sword, True)
    stat = f'Attack combines Melee 100 + Strength 0 + gear {o["attack"]}.'
    yield Step(save(prefix), EQUIP, dict(rev=38, item=target), stat=stat,
               refusal=(ROLL, proposal(39, target, rows[1][0]), 400, o["refusals"]["target"]))
    s.update(rev=40, zone=1, previous=0)
    yield Step(save(prefix), TRAVEL, dict(rev=39, destination=1))

    # Same guaranteed kills and chest as the smith campaign. The additional
    # attack changes neither the hit cap nor the number of combat draws.
    end, damage, stack, qty, learned, gear = mice(s["seed"], 0)
    check("two mice", (end, damage, stack, qty, learned, gear), (o["roomEnd"], 1, 1, 3, 0, 0))
    site = s["journey"]["sites"].pop()["id"]
    log = [NOW, site, 1, 1, 125, 202, 53, 100, s["seed"], 119, 2,
           *([1, 0, 0]*2), *([0]*9), 1, 1, 0, 0, 8, 2]
    s.update(rev=41, hp=124, turns=s["turns"]-100, seed=end, recipes=0, roomLog=log, character_xp=194)
    s["melee"].update(xp=1_000_008, window=8)
    s["extra"][stack] = qty
    history[2] = worn(weapon=blade["code"])
    rows[0] = item(1, sword, True, current=o["remaining"])
    yield Step(save(prefix), ROOM, dict(rev=40, site=site), stat=stat)
    s.update(rev=42, turns=s["turns"]-o["spent"], seed=word(end))
    rows[0] = item(1, sword, True, o["repaired"])
    yield Step(save(prefix), REPAIR, dict(rev=41, item=target))
    s["rev"] = 43
    rows[0] = item(1, sword, False, o["repaired"])
    yield Step(save(prefix), REMOVE, dict(rev=42, slot=101))
    s.update(rev=44, zone=0, previous=1)
    yield Step(save(prefix), TRAVEL, dict(rev=43, destination=0))
    for changed, result in enumerate((o["first"], o["second"]), 2):
        order = settle(s, result, target, rows.pop(1)[0])
        prefix = overlay(changed, (target, result))
        yield Order(save(prefix), **order)
    s["rev"] = 47
    yield Step(save(prefix, False), "/play/withdraw", dict(rev=46, item=target+18, quantity=1))
    rows.clear()
    s.update(rev=48, gold=119+o["gold"])
    yield Step(save(overlay(3), False), SELL, dict(rev=47, item=target),
               refusal=(UP, proposal(48, target, target), 404, "NOT_FOUND"))


def bags(o, free):
    s = town(gear=22)
    result = o["free" if free else "partial"]
    s.update(seed=0, turns=result["cost"], character_xp=1_000_000, attributes=99)
    level = 10 if free else 9
    head = root_head([(7, 10*level**3, 0, NOW, level-1)])
    a, b = (item(i, o["pack"]) for i in (1, 2))
    yield Step(head + rack(3, [a, b]) + packed(s), slots=(24, 24))
    order = settle(s, result, a[0], b[0])
    head = overlay(1, (a[0], result)) + head
    yield Order(head + rack(3, [a]) + packed(s), slots=(23, 24), **order)
    s["rev"] = 39
    yield Step(head + rack(3, [item(1, o["pack"], True)]) + packed(s),
               EQUIP, dict(rev=38, item=a[0]), (22, o["capacity"]))


def kit(s, edits=(), slots=(0, 0, 0, 0)):
    s.update(recipes=0, roomLog=[0]*32, gear=dict(slots=slots, masks=[0]*3, edits=edits))
    return s


def luck(o, working):
    # Two broken gloves, one stashed. Only the ring's condition varies.
    s = kit(town(gear=2), [(1, 0, 60), (21, 0, 60)])
    s.update(seed=4106820799, attributes=0, turns=100)
    ring = item(1, o["ring"], True, current=None if working else 0)
    head = (root_head([(6, 10000, 0, NOW, 9), (8, 15, 15, NOW, 0)])
            + rack(2, [ring]) + profile((5, 0, 0, 0, 1, 0)))
    yield Step(head + packed(s, gear=[21]))
    result = o["lucky" if working else "broken"]
    order = settle(s, result, 1, 21)
    kit(s, [(1, 0, 60 if working else 0), (21, 0, 0)])
    yield Order((overlay(1, (1, result)) if working else b"") + head + packed(s), **order)


def retirement(o):
    # Two active effects inserted out of ID order. Lose both to one roll.
    s = kit(town(gear=4), [(41, 5999, 60), (61, 5998, 60)])
    s.update(seed=310, turns=450)
    yield Step(packed(s))
    high, low = (41, o["high"]), (1, o["low"])
    order = settle(s, high[1], 41, 61)
    kit(s, [(41, 5999, 60), (61, 0, 0)])
    yield Order(overlay(1, high) + packed(s), **order)
    order = settle(s, low[1], 1, 21)
    kit(s, [(21, 0, 0), (41, 5999, 60), (61, 0, 0)])
    yield Order(overlay(2, low, high) + packed(s), **order)
    order = settle(s, o["failure"], 1, 41)
    kit(s, [(i, 0, 0) for i in (1, 21, 41, 61)])
    yield Order(overlay(2) + packed(s), slots=(0, 24), **order)


def identical(o):
    s = town()
    s["journey"]["gear"][1] = 3
    s.update(seed=5, turns=150)
    yield Step(packed(s, gear=[42]))
    for n, name in enumerate(("same", "again"), 1):
        order = settle(s, o[name], 2, 2+20*n)
        kit(s, [(2+20*i, 0, 0) for i in range(1, n+1)])
        yield Order(overlay(n, (2, o[name])) + packed(s, gear=[42] if n == 1 else []), **order)


def drops(o):
    # Second town. Transform the first stored epic and the first carried
    # legendary, then consume the newly numbered legendary from the pack.
    s = town(gear=22)
    s.update(seed=1408515922, character_xp=1_000_000, attributes=99, turns=2200)
    epic, top = key(20, 4), key(20, 5)
    stock = [(epic-BASE, 0, 2), (top-BASE, 2, 0)]
    yield Step(world(s, stock, 7), slots=(24, 24))
    maximum = o["maximumDrop"]
    a, b = tracked(1, 20, 4), tracked(2, 20, 5)
    stored, held = (a, maximum*100, maximum, 0), (b, maximum*100, maximum, 0)
    order = settle(s, o["epic"], epic+2000, epic+3000, serial=a)
    head = overlay(1, (a, o["epic"])) + rack(2, [stored])
    yield Order(head + world(s, stock[1:], 7, gear=[a]), slots=(24, 24), **order)
    order = settle(s, o["legendary"], top, top+1000, serial=b)
    head = overlay(2, (a, o["epic"]), (b, o["legendary"])) + rack(3, [stored, held])
    yield Order(head + world(s, [], 7, gear=[a]), slots=(23, 24), **order)
    order = settle(s, o["replaced"], a, b)
    head = overlay(3, (a, o["replaced"])) + rack(3, [stored])
    yield Order(head + world(s, [], 7, gear=[a]), slots=(22, 24), **order)
    s["rev"] = 41
    yield Step(head + world(s, [], 7), "/play/withdraw", dict(rev=40, item=a+18, quantity=1),
               (23, 24), refusal=(ROLL, proposal(41, a, b), 404, "NOT_FOUND"))


def barriers(o, games):
    # No balance. All earlier gates must still win over the turn check.
    s = kit(town(gear=3), slots=(41, 0, 0, 0))
    for i in (2, 5, 7, 16):
        s["journey"]["gear"][i-1] = 1
    s.update(turns=0)
    start = packed(s)
    for path, a, b, reason in [
        (UP, 41, 999, "target"), (UP, 1, 41, "sacrifice"), (UP, 1, 1, "same"),
        (UP, 1, 16, "type"), (UP, 1, 2, "rarity"), (ROLL, 2, 7, "template"),
        (UP, 5, 999, "maximum"), (ROLL, 1, 999, "minimum"),
        (UP, 999, 41, "missing"), (UP, 1, 999, "missing"),
    ]:
        yield start, path, proposal(37, a, b), 404 if reason == "missing" else 400, o["refusals"][reason]
    body = proposal(37, 1, 21)
    for malformed in [dict(rev=37, item=1), dict(body, sacrifice=-1), dict(body, item="01"),
                      dict(body, sacrifice=2**32), dict(body, cost=0), [*body.items(), ("item", 1)]]:
        yield start, UP, malformed, 400, "INVALID_FORM"
    yield patch(start, {17: 1, 18: 0}), UP, proposal(37, 999, 41), 400, "NO_CRAFTING_FACILITY"
    yield patch(start, {5: 0, 11: 125}), UP, proposal(37, 999, 41), 400, o["refusals"]["recovering"]
    yield patch(start, {1: 99}), UP, body, 400, "INSUFFICIENT_TURNS"
    yield patch(start, {0: 2**32-1, 1: 100}), UP, dict(body, rev=2**32-1), 409, "REVISION_LIMIT"
    for name in ("identical", "partial"):
        initial, action = games[name][:2]
        head, base = player(initial.raw)
        short = head + patch(base, {1: action.result["cost"]-1})
        yield short, action.path, action.body, 400, "INSUFFICIENT_TURNS"
    dropped, order = games["drops"][:2]
    yield dropped.raw, UP, dict(order.body, sacrifice=key(20, 4)+1000), 404, "NOT_FOUND"
    yield rack(3_000_001) + dropped.raw, UP, order.body, 400, "CAMPAIGN_LIMIT"
    # First legacy discard opens PR7. The successful roll would exceed 64 KiB.
    full = patch(crowded()[0], {17: 0, 18: 1, 20: 310, 252: 2})
    check("near limit", 0 <= LIMIT-len(full) < 24, True)
    yield full, UP, body, 400, "CAMPAIGN_LIMIT"


def malformed(o, games):
    # Each base below is also opened successfully during the normal replay.
    _, one, two, gone = games["retirement"]
    high, low = (41, o["high"]), (1, o["low"])
    tail = one.raw.removeprefix(overlay(1, high))
    for prefix in [b"PR21 0 0 ", b"PR21 01 0 ", b"PR21 1 2 ", b"PR21 1 4294967295 ",
                   b"PR21 4294967296 0 ", b"PR21 1 0 PR21 1 0 ", overlay(39, high),
                   overlay(1, (61, high[1])), overlay(1, (81, high[1])),
                   overlay(1, (41, o["blade"])), overlay(1, (key(5), high[1]))]:
        yield prefix + tail
    for code in (0, 2**32, 65281, 53249, high[1]["code"]+1):
        yield overlay(1, (41, dict(code=code))) + tail
    tail = two.raw.removeprefix(overlay(2, low, high))
    for prefix in (overlay(1, low, high), overlay(2, high, low), overlay(2, low, low)):
        yield prefix + tail
    yield gone.raw.replace(overlay(2), overlay(2, high))
    blade = games["blades"][1].raw
    identity = item(1, o["sword"])[0]
    head = overlay(1, (identity, o["blade"]))
    # PR19 rolls cannot stand in for PR21. A changed prefix at rare would
    # need an additional reroll. The second sword is already consumed.
    for i, effect in [(identity, o["sword"]), (identity, o["first"]),
                      (identity+1000, o["blade"]), (identity+1, o["blade"])]:
        yield blade.replace(head, overlay(1, (i, effect)))
    retired = games["blades"][-1].raw
    yield retired.removeprefix(overlay(3))
    history = rack(5, past={2: worn(weapon=o["blade"]["code"])})
    for bad in (worn(chest=o["blade"]["code"]), worn(weapon=53285),
                worn(weapon=o["legendary"]["code"])):
        yield retired.replace(history, rack(5, past={2: bad}))
    stored = games["drops"][1].raw
    a = tracked(1, 20, 4)
    yield stored.replace(overlay(1, (a, o["epic"])), overlay(1, (a+1, o["epic"])))
    yield stored.replace(f"PR8 1 0 1 {a} ".encode(), f"PR8 1 0 1 {a+1000} ".encode())


def fields(step):
    return list(map(int, player(step.raw)[1].split()[1:]))


def effects(step):
    if not step.raw.startswith(b"PR21 "):
        return 0, {}
    header = step.raw.split(b" PR", 1)[0]
    changed, count, *pairs = map(int, header.split()[1:])
    check("overlay length", len(pairs), 2*count)
    check("unique sorted identities", pairs[::2], sorted(set(pairs[::2])))
    return changed, dict(zip(pairs[::2], pairs[1::2]))


def audit(steps):
    for before, action in zip(steps, steps[1:]):
        old, new = fields(before), fields(action)
        check("one revision", (old[0], new[0]), (action.body["rev"], action.body["rev"]+1))
        if not isinstance(action, Order):
            continue
        r = action.result
        check("cursor in", old[20], r["wire"][-1])
        seed = old[20]
        for _ in range(r["draws"]):
            seed = word(seed)
        check("draws", new[20], seed)
        check("paid once", new[1], old[1]-r["cost"])
        check("valid balance", new[1] >= 0, True)
        check("carry and time", new[2:4], old[2:4])
        check("unrelated fields", new[4:20]+new[21:249], old[4:20]+old[21:249])
        target, other = action.body["item"], action.body["sacrifice"]
        check("distinct selections", target != other, True)
        changed, active = effects(before)
        if target in active:
            check("prior roll", r["wire"][3], active[target])
        active.pop(other, None)
        active.pop(target, None)
        if action.survivor:
            active[action.survivor] = r["code"]
        check("one settlement", effects(action), (changed + int(r["status"] != 3), active))


def review_form(port, order, name=None):
    prefix = f"/c/{name}" if name else ""
    body = dict(player=name, **order.body) if name else order.body

    def read(path):
        response = request(port, prefix+path)
        return named.scoped(response, name, body["rev"]) if name else named.Page(ok(response))

    selected = f'/forge/{body["item"]}'
    check("listed identity", prefix+selected in read("/forge").links, True)
    page = read(selected)
    path = prefix+order.path
    expected = {k: str(v) for k, v in body.items()}
    forms = [[(a["name"], a["value"]) for a in controls] for action, controls in page.forms if action == path]
    check("one matching confirmation", forms.count(list(expected.items())), 1)
    check("price", f'<b>{order.result["cost"]:,} turns</b>' in page.html, True)
    if order.path == UP:
        percent = 100*order.result["chance"]
        check("upgrade odds", f"{percent:.1f}% success" in page.html, True)
        check("destruction odds", f"{100-percent:.1f}% chance" in page.html, True)
    return path, expected


def receipt(page, order, prefix=""):
    result = order.result
    label = {1: "Upgrade succeeded", 3: "Target destroyed", 4: "Bonuses rerolled"}[result["status"]]
    check("outcome", label in page.html, True)
    check("debit", f'Spent {result["cost"]:,} turns' in page.html, True)
    if order.survivor:
        for link in (f"/equipment#gear-{order.survivor}", f"/forge/{order.survivor}"):
            check("result link", prefix+link in page.links, True)


def character(binary, assets, steps):
    name = named.FIRST
    with fixture(named.ROOT) as save, preserved(save):
        target = named.sibling(save, name)
        with resume(binary, assets, save, NOW) as port:
            for who in (name, named.SECOND):
                named.scoped(request(port, named.CREATE, dict(name=who)), who, 1)
            compare_bytes(target.read_bytes(), steps[0].raw)
            with named.untouched(save, name):
                for step in steps[1:4]:
                    named.view(port, name, path=step.path, **step.body)
                    compare_bytes(target.read_bytes(), step.raw)
        at = NOW+1000
        craft, remove, order = steps[4:]
        with resume(binary, assets, save, at) as port, named.untouched(save, name):
            named.view(port, name, path=craft.path, **craft.body)
            compare_bytes(target.read_bytes(), craft.raw)
            with named.untouched(save):
                worn_form = dict(player=name, **order.body)
                worn_form["rev"] = 5
                error(request(port, f"/c/{name}"+UP, worn_form), 400, "ITEM_EQUIPPED")
            named.view(port, name, path=remove.path, **remove.body)
            compare_bytes(target.read_bytes(), remove.raw)
            with named.untouched(save):
                path, body = review_form(port, order, name)
                error(request(port, path.replace(name, named.SECOND), body), 400, "WRONG_CHARACTER")
            page = named.scoped(request(port, path, body), name, 7)
            receipt(page, order, f"/c/{name}")
            compare_bytes(target.read_bytes(), order.raw)
        with resume(binary, assets, save, at) as port, named.untouched(save):
            error(request(port, path, body), 409, "STALE_FORM")
            named.view(port, name, 7, f"/forge/{order.survivor}")
            compare_bytes(target.read_bytes(), order.raw)


def clock(steps):
    # A free order leaves one regenerated turn unclaimed, even after restart.
    return NOW+1000 if isinstance(steps[1], Order) and steps[1].result["cost"] == 0 else NOW


def replay(binary, assets, steps):
    retry = log = None
    with fixture(steps[0].raw) as save:
        for i, step in enumerate(steps):
            with resume(binary, assets, save, clock(steps), retry) as port:
                compare_bytes(save.read_bytes(), step.raw)
                if step.slots:
                    storage(port, save, *step.slots)
                if step.refusal:
                    reject(port, save, *step.refusal)
                with preserved(save):
                    if step.stat:
                        check("working stats", step.stat in ok(request(port, "/equipment")), True)
                    if log:
                        check("retained combat", journal(ok(request(port, "/room-log"))), log)
                    if i+1 == len(steps):
                        break
                    action = steps[i+1]
                    retry = (review_form(port, action) if isinstance(action, Order)
                             else (action.path, action.body))
                html = ok(request(port, *retry))
                compare_bytes(save.read_bytes(), action.raw)
                if isinstance(action, Order):
                    receipt(named.Page(html), action)
                elif action.path == ROOM:
                    log = journal(html)
                    check("actual combat", "Hits dealt 2 · Hits taken 1" in log, True)


def retry_once(binary, assets, steps, lost):
    before, action = steps[:2]
    path, body = action.path, action.body
    with fixture(before.raw) as save:
        with resume(binary, assets, save, clock(steps)) as port:
            if lost:
                named.unread(port, path, body, save)
            else:
                gate = Barrier(2, timeout=5)

                def send(_):
                    gate.wait()
                    return request(port, path, body)

                with ThreadPoolExecutor(2) as clients:
                    winner, loser = sorted(clients.map(send, range(2)))
                receipt(named.Page(ok(winner)), action)
                error(loser, 409, "STALE_FORM")
            compare_bytes(save.read_bytes(), action.raw)
        with resume(binary, assets, save, clock(steps), (path, body)) as port:
            reject(port, save, path, dict(body, rev=body["rev"]+1), 404, "NOT_FOUND")
            compare_bytes(save.read_bytes(), action.raw)


def run(game, binary=None, assets=None):
    o = reference(game)
    games = dict(miner=list(newcomer(o)), blades=list(blades(o)), free=list(bags(o, True)),
                 partial=list(bags(o, False)), lucky=list(luck(o, True)), broken=list(luck(o, False)),
                 retirement=list(retirement(o)), identical=list(identical(o)), drops=list(drops(o)))
    for steps in games.values():
        audit(steps)
    blocked = list(barriers(o, games))
    corrupt = list(malformed(o, games))
    saves = [step.raw for steps in games.values() for step in steps] + [b[0] for b in blocked]
    check("distinct corruptions", len(set(corrupt)), len(corrupt))
    check("positive and negative cases separate", set(saves).isdisjoint(corrupt), True)
    for raw in saves + corrupt:
        check("bounded single record", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
    check("fixed named result", games["miner"][-1].raw.startswith(
        b"PR21 1 1 1000001271 249911 PR19 2 "), True)
    orders = [step for steps in games.values() for step in steps if isinstance(step, Order)]
    retries = [("lucky", False), ("free", False), ("broken", True), ("identical", True)]
    planned = dict(actions=sum(len(steps)-1 for steps in games.values()),
                   upgrades=sum(a.result["status"] == 1 for a in orders),
                   destroyed=sum(a.result["status"] == 3 for a in orders),
                   rerolls=sum(a.path == ROLL for a in orders), free=sum(a.result["cost"] == 0 for a in orders),
                   barriers=len(blocked), malformed=len(corrupt), races=2, lostReplies=2)
    summary = dict(referenceOnly=binary is None, revision=PIN, campaigns=list(games), planned=planned,
                   playerReachable=["miner"], projections=len(saves), limitBytes=LIMIT,
                   synthetic="Other games supply starting crafts, drops, clocks, progress and seeds.",
                   limits="Fixed clocks and selected histories. No browser, live game or disk fault injection.",
                   source_sha256=o["source_sha256"], reference_sha256=sha256(canonical(o).encode()).hexdigest(),
                   saves_sha256=sha256(b"".join(saves)).hexdigest(),
                   corrupt_sha256=sha256(b"".join(corrupt)).hexdigest())
    if binary is not None:
        character(binary, assets, games["miner"])
        for name, steps in games.items():
            if name != "miner":
                try:
                    replay(binary, assets, steps)
                except AssertionError as exc:
                    raise AssertionError(f"Forge campaign {name}") from exc
        for name, lost in retries:
            retry_once(binary, assets, games[name], lost)
        for raw, path, body, status, code in blocked:
            with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
                reject(port, save, path, body, status, code)
        for i, raw in enumerate(corrupt):
            with fixture(raw) as save:
                try:
                    refused_start(binary, assets, save, NOW, "INVALID_SAVE")
                except (AssertionError, subprocess.TimeoutExpired) as exc:
                    raise AssertionError(f"malformed Forge record {i}") from exc
        summary["passed"] = [*games, "races", "lostReplies", "barriers", "malformed"]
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
