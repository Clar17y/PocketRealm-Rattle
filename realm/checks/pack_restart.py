"""Backpack lifecycle checks for isolated, fixed-clock Linux games."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import sys
from threading import Barrier
from time import monotonic, sleep

from compare import canonical, check, instance, request
from gear_compare import encode
from gear_restart import dressed, supplies
from hunt_bench import mouse
from hunt_compare import compare_bytes
from hunt_restart import patch
from site_restart import crowded
from journey_bench import word
from lifecycle import (HERO, MAX_REV, NOW, error, fixture, frame, ok, preserved,
                       refused_start, reject)
from upgrade import resume
from work_bench import skill, town


def packed(state, *, stacks=(), gear=(), next_id=1, sessions=()):
    """Build expected bytes from explicit stash rows and ordered pending drops."""
    inner = encode(state)
    if not stacks and not gear and next_id == 1 and not sessions:
        return inner
    fields = [next_id, len(stacks)]
    for key, quantity, older in stacks:
        fields.extend((key, quantity, older))
    fields.extend((len(gear), *gear, len(sessions)))
    for identity, created, entries in sessions:
        fields.extend((identity, created, len(entries)))
        for code, quantity in entries:
            fields.extend((code, quantity))
    return b"PR8 " + " ".join(map(str, fields)).encode("ascii") + b" " + inner


def storage(port, save, used, capacity=24, sessions=()):
    with preserved(save):
        page = ok(request(port, "/storage"))
        check("backpack slots", re.findall(r"(\d+) / (\d+) slots used", page),
              [(str(used), str(capacity))])
        check("visible sessions", re.findall(r'name="session" value="(\d+)"', page),
              list(map(str, sessions)))
        return page


def commit(port, save, state, action, controls, **prefix):
    """The caller supplies the expected post-state except its revision."""
    path = "/play/" + action
    pairs = controls.items() if isinstance(controls, dict) else controls
    form = [("rev", state["rev"]), *pairs]
    state["rev"] += 1
    expected = packed(state, **prefix)
    page = ok(request(port, path, form))
    check(action + " receipt", f'<span>Save {state["rev"]}</span>' in page, True)
    compare_bytes(save.read_bytes(), expected)
    return path, form


def millbrook(state):
    state.update(zone=0, previous=1)
    return state


def legacy(binary, assets):
    # A stash-only change wraps each old format without opening a newer shop,
    # hunt, room or gear record. Emptying it removes the entire prefix.
    field = town(HERO, 37)
    del field["goods"]
    hunt = millbrook(supplies())
    del hunt["journey"]
    # PR4 predates exploration and must carry a real direct-fight history.
    seed, _, _, _ = mouse(7315)
    hunt["last"] = [NOW, 1, 0, 125, 103, 53, 1, 0, seed, 0, 4, 1]
    hunt["records"][1]["mask"] = 1
    hunt["records"][1]["kills"][0] = 1
    for version, s in enumerate((field, town(HERO, 37), hunt), 2):
        s["stock"][5] = 5
        raw = encode(s)
        check("original version", raw[:3], f"PR{version}".encode())
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, 1 + int(version == 4))
                s["stock"][5] = 2
                retry = commit(port, save, s, "deposit", dict(item=6, quantity=3),
                               stacks=[(6, 3, 2)])
            with resume(binary, assets, save, NOW, retry) as port:
                s["stock"][5] = 5
                commit(port, save, s, "withdraw", dict(item=6, quantity=3))

    for version in (5, 6):
        s = millbrook(supplies())
        if version == 6:
            s.update(recipes=0, roomLog=[0]*32)
        with fixture(encode(s)) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, 5)
                retry = commit(port, save, s, "deposit", dict(item=34, quantity=1), gear=[16])
                storage(port, save, 4)
                reject(port, save, "/play/sell-gear", dict(rev=38, item=16), 400, "ITEM_IN_STASH")
            with resume(binary, assets, save, NOW, retry) as port:
                s.update(recipes=0, roomLog=[0]*32,
                         gear=dict(slots=[0, 0, 0, 16], masks=[0]*3, edits=[]))
                retry = commit(port, save, s, "equip", dict(item=16), gear=[16])
                storage(port, save, 4)
                reject(port, save, "/play/discard", dict(rev=39, item=34, quantity=1, stash=1),
                       400, "ITEM_EQUIPPED")
            with resume(binary, assets, save, NOW, retry) as port:
                s["gear"]["slots"][3] = 0
                commit(port, save, s, "unequip", dict(slot=4), gear=[16])
                storage(port, save, 4)
                commit(port, save, s, "withdraw", dict(item=34, quantity=1))
                storage(port, save, 5)


def mine_two(s, gems):
    # Two level-one actions, no decay or level crossing in these fixtures.
    draws = [word(s["seed"]), word(word(s["seed"]))]
    check("bonus gems", sum(x / 2**32 < .03 for x in draws), gems)
    s.update(seed=draws[-1], turns=s["turns"]-60, character_xp=s["character_xp"]+3)
    s["skills"][0] = skill(10)
    s["nodes"][0]["remaining"] -= 2
    s["stock"][0] += 2
    s["stock"][3] += gems


def fifo(binary, assets):
    s = millbrook(dressed())
    s["stock"][0] = 5
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            s["stock"][0] = 2
            retry = commit(port, save, s, "deposit", dict(item=1, quantity=3), stacks=[(1, 3, 2)])
            reject(port, save, "/play/craft", dict(rev=38, recipe=0, quantity=3),
                   400, "INSUFFICIENT_ITEMS")
        with resume(binary, assets, save, NOW, retry) as port:
            # Exact exhaustion of the older carried stack.
            s["stock"][0], s["goods"][0], s["work"][0] = 0, 1, skill(8)
            s.update(turns=63995, character_xp=194)
            stash = [(1, 3, 0)]
            commit(port, save, s, "craft", dict(recipe=0, quantity=1), stacks=stash)
            s.update(zone=1, previous=0)
            commit(port, save, s, "travel", dict(destination=1), stacks=stash)
            mine_two(s, 0)
            commit(port, save, s, "gather", dict(node=0, turns=60), stacks=stash)
            millbrook(s)
            retry = commit(port, save, s, "travel", dict(destination=0), stacks=stash)
        with resume(binary, assets, save, NOW, retry) as port:
            # The new ore is younger. A withdrawal merges into that newer stack.
            s["stock"][0] = 3
            commit(port, save, s, "withdraw", dict(item=1, quantity=1), stacks=[(1, 2, 0)])
            s["stock"][0], s["goods"][0], s["work"][0] = 1, 3, skill(24)
            s.update(turns=63925, character_xp=201)
            commit(port, save, s, "craft", dict(recipe=0, quantity=2))
            s["goods"][0] = 0
            commit(port, save, s, "deposit", dict(item=7, quantity=3), stacks=[(7, 3, 0)])
            s["goods"][0] = 1
            commit(port, save, s, "withdraw", dict(item=7, quantity=1), stacks=[(7, 2, 0)])
            commit(port, save, s, "discard", dict(item=7, quantity=1, stash=1), stacks=[(7, 1, 0)])


def batch(binary, assets):
    s = millbrook(dressed([[21, 0, 60]]))
    s["journey"]["gear"][0] += 22
    s["stock"][0] = 2
    s["extra"][4] = 4
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 25)
            reject(port, save, "/play/craft", dict(rev=37, recipe=0, quantity=1),
                   400, "OVER_ENCUMBERED")
            s["goods"][2] = 2
            commit(port, save, s, "deposit", dict(item=9, quantity=1), stacks=[(9, 1, 2)])
            # Worn #1 and absent #2 are skipped. Broken #21 is a real slot.
            items = [19, 20, 39, 39, 18] + [18]*45
            s["extra"][4] = 0
            stash = [(9, 1, 2), (18, 4, 0)]
            retry = commit(port, save, s, "deposit-batch", [("item", i) for i in items],
                           stacks=stash, gear=[21])
            storage(port, save, 23)
        with resume(binary, assets, save, NOW, retry) as port:
            # Request order wins over key order. Stop at 18 before merging 9.
            commit(port, save, s, "withdraw-batch", [("item", i) for i in (39, 39, 18, 9)],
                   stacks=stash)
            storage(port, save, 24)
            reject(port, save, "/play/withdraw", dict(rev=40, item=9, quantity=1),
                   400, "INVENTORY_FULL")
            s["goods"][2] = 3
            commit(port, save, s, "withdraw-batch", [("item", 9), ("item", 18)],
                   stacks=[(18, 4, 0)])
            # The cost would empty the ore stack, but admission comes first.
            reject(port, save, "/play/craft", dict(rev=41, recipe=0, quantity=1),
                   400, "INVENTORY_FULL")
            s["stock"][0] = 0
            commit(port, save, s, "discard", dict(item=1, quantity=2, stash=0), stacks=[(18, 4, 0)])
            s["extra"][4] = 4
            commit(port, save, s, "withdraw", dict(item=18, quantity=4))
            storage(port, save, 24)
    named(binary, assets)


def chosen(page, action, item):
    """What a browser sends for one checked box: every field of that form in the order of the page."""
    fields, = [fields for path, fields in page.forms if path.endswith(action)]
    form = [(a["name"], a["value"]) for a in fields if a.get("type") != "checkbox" or a["value"] == str(item)]
    check(action + " box", ("item", str(item)) in form, True)
    return form


def named(binary, assets):
    """The boxes of a named character count only after the fields that say whose they are. Move five Copper Ore to the
    stash and back with the forms of the storage page, alone and in a private group."""
    # These drivers build on this one.
    import friend_restart as party
    name, parse, parts = party.A, party.named.Page, party.player
    outer, base = parts(party.campaign(name))
    base = patch(base, {0: 2, 17: 0, 18: 1, 42: 5})

    def move(file, get, post):
        for revision, action, left in ((3, "/play/deposit-batch", 0), (4, "/play/withdraw-batch", 5)):
            post(action, chosen(parse(get("/storage")), action, 1))
            front, back = parts(file.read_bytes())
            check(action, back, patch(base, {0: revision, 42: left}))
            check(action + " stash", b" PR8 1 1 1 5 " in b" " + front, left == 0)
        check("nothing else changed", front, outer)

    with fixture(party.named.ROOT) as save:
        file, home = party.named.sibling(save, name), f"/c/{name}"
        file.write_bytes(outer + base)
        with resume(binary, assets, save, NOW) as port:
            move(file, lambda path: ok(request(port, home + path)), lambda path, form: ok(request(port, home + path, form)))
    with fixture(party.world()) as save:
        for other in party.NAMES:
            party.member(save, other).write_bytes(outer + base if other == name else party.campaign(other))
        with party.server((binary, assets), save) as live:
            client = live.login(name, 2)
            move(party.member(save, name), lambda path: party.expect(client.request(path), 200).decode(),
                 lambda path, form: party.expect(client.request(path, form), 200))


def champion(binary, assets):
    s = millbrook(dressed())
    s.update(champion_until=NOW+1, hp=80)
    s["journey"]["gear"][0] += 31
    stash = [(3, 4, 0), (9, 1, 0)]
    with fixture(packed(s, stacks=stash)) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 32, 32)
            # At equality the output can merge, even with all the sage stored.
            s.update(turns=63995, character_xp=193)
            s["goods"][2], s["work"][1] = 4, skill(6)
            stash = [(3, 2, 0), (9, 1, 0)]
            retry = commit(port, save, s, "craft", dict(recipe=2, quantity=1), stacks=stash)
        with resume(binary, assets, save, NOW+1, retry) as port:
            storage(port, save, 32)
            reject(port, save, "/play/craft", dict(rev=38, recipe=2, quantity=1),
                   400, "OVER_ENCUMBERED")
            reject(port, save, "/play/travel", dict(rev=38, destination=1), 400, "OVER_ENCUMBERED")
            s.update(hp=130, hp_at=NOW+1)
            commit(port, save, s, "use-stored", {}, stacks=[(3, 2, 0)])
            s["goods"][2], s["gold"] = 3, 121
            commit(port, save, s, "sell-goods", dict(item=2, quantity=1), stacks=[(3, 2, 0)])
            ids = list(range(21, 162, 20))
            prefix = dict(stacks=[(3, 2, 0)], gear=ids)
            commit(port, save, s, "deposit-batch", [("item", 18+i) for i in reversed(ids)], **prefix)
            storage(port, save, 24)
            s.update(zone=1, previous=0)
            commit(port, save, s, "travel", dict(destination=1), **prefix)


def wilderness(binary, assets):
    s = dressed([[21, 0, 60]])
    s["journey"]["gear"][0] += 22
    s["stock"][0] = 2
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 24)
            for action in ("deposit", "withdraw", "deposit-batch", "withdraw-batch"):
                form = dict(rev=37, item=1)
                if not action.endswith("-batch"):
                    form["quantity"] = 1
                reject(port, save, "/play/"+action, form, 403, "NOT_IN_TOWN")
            reject(port, save, "/play/gather", dict(rev=37, node=1, turns=30), 400, "INVENTORY_FULL")
            reject(port, save, "/play/discard", dict(rev=37, item=19, quantity=1, stash=0),
                   400, "ITEM_EQUIPPED")
            s["gear"]["slots"][0] = 0
            retry = commit(port, save, s, "unequip", dict(slot=1))
        with resume(binary, assets, save, NOW, retry) as port:
            storage(port, save, 25)
            for action, controls in [
                ("travel", dict(destination=0)), ("fight", dict(mob=1)),
                ("room", dict(site=22)), ("explore", dict(turns=100, tier=1)),
                ("gather", dict(node=1, turns=30)),
            ]:
                reject(port, save, "/play/"+action, dict(rev=38, **controls), 400, "OVER_ENCUMBERED")
            mine_two(s, 0)
            commit(port, save, s, "gather", dict(node=0, turns=60))
            s["stock"][0] = 1
            commit(port, save, s, "discard", dict(item=1, quantity=3, stash=0))
            reject(port, save, "/play/travel", dict(rev=40, destination=0), 400, "OVER_ENCUMBERED")
            s["gear"]["edits"] = [[21, 0, 0]]
            commit(port, save, s, "discard", dict(item=39, quantity=1, stash=0))
            storage(port, save, 24)
            millbrook(s)
            commit(port, save, s, "travel", dict(destination=0))

    # One free slot buys the ore. Two bonus rubies create one extra stack.
    s = dressed()
    s["journey"]["gear"][0] += 22
    s["seed"] = 12345
    with fixture(encode(s)) as save, resume(binary, assets, save, NOW) as port:
        storage(port, save, 23)
        mine_two(s, 2)
        commit(port, save, s, "gather", dict(node=0, turns=60))
        storage(port, save, 25)
        reject(port, save, "/play/travel", dict(rev=38, destination=0), 400, "OVER_ENCUMBERED")
        s["stock"][3] = 0
        commit(port, save, s, "discard", dict(item=4, quantity=2, stash=0))
        millbrook(s)
        commit(port, save, s, "travel", dict(destination=0))


def identity(binary, assets):
    s = millbrook(dressed([[36, 150, 90], [56, 0, 1]]))
    s["journey"]["gear"][15] = 3
    pending = dict(next_id=2, sessions=[(1, NOW, [(34, 1), (34, 1)])])
    with fixture(packed(s, **pending)) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 3, sessions=[1])
            reject(port, save, "/play/deposit", dict(rev=37, item=34, quantity=1),
                   400, "ITEM_EQUIPPED")
            commit(port, save, s, "deposit-batch", [("item", 74), ("item", 54)],
                   gear=[36, 56], **pending)
            reject(port, save, "/play/sell-gear", dict(rev=38, item=36), 400, "ITEM_IN_STASH")
            s["gear"]["slots"][3] = 36
            retry = commit(port, save, s, "equip", dict(item=36), gear=[36, 56], **pending)
            storage(port, save, 2, sessions=[1])
        with resume(binary, assets, save, NOW, retry) as port:
            # Common mace repair loses floor(6 * 0.637...) maximum durability.
            s.update(turns=63925, seed=word(s["seed"]))
            s["gear"]["edits"][0] = [36, 8700, 87]
            commit(port, save, s, "repair", dict(item=36), gear=[36, 56], **pending)
            s.update(turns=63812, seed=word(s["seed"]))
            s["gear"]["edits"][1] = [56, 0, 0]
            commit(port, save, s, "repair", dict(item=56), gear=[36], **pending)
            s["gear"]["slots"][3] = 16
            commit(port, save, s, "equip", dict(item=16), gear=[36], **pending)
            storage(port, save, 1, sessions=[1])
            s["gear"]["edits"][0] = [36, 0, 0]
            retry = commit(port, save, s, "discard", dict(item=54, quantity=1, stash=1), **pending)
        with resume(binary, assets, save, NOW, retry) as port:
            reject(port, save, "/play/equip", dict(rev=43, item=76), 404, "NOT_FOUND")
            s["journey"]["gear"][15] = 5
            commit(port, save, s, "claim", picks(1, 1, 1, 0), next_id=2)
            for gone in (36, 56):
                reject(port, save, "/play/equip", dict(rev=44, item=gone), 404, "NOT_FOUND")
            s["gear"]["slots"][3] = 96
            commit(port, save, s, "equip", dict(item=96), next_id=2)
            commit(port, save, s, "deposit", dict(item=94, quantity=1), gear=[76], next_id=2)
            storage(port, save, 2)


def picks(session, *indices):
    return [("session", session), *(("pick", i) for i in indices)]


def selection(binary, assets):
    s = millbrook(dressed())
    s["journey"]["gear"][0] += 20
    s["stock"][0] = 1
    stash = [(1, 2, 1)]
    sessions = [(1, NOW, [(38, 1), (1, 3), (14, 2)]), (2, NOW, [(34, 1)])]
    with fixture(packed(s, stacks=stash, next_id=3, sessions=sessions)) as save:
        with resume(binary, assets, save, NOW) as port:
            page = storage(port, save, 22, sessions=[1, 2])
            check("claim warning", "Selecting nothing discards the entire session" in page, True)
            # Pick the merge first. It still reserves one of the two slots.
            s["stock"][0], s["extra"][0] = 4, 2
            retry = commit(port, save, s, "claim", picks(1, 99, 1, 1, MAX_REV, 2, 0),
                           stacks=stash, next_id=3, sessions=sessions[1:])
            storage(port, save, 23, sessions=[2])
        with resume(binary, assets, save, NOW, retry) as port:
            reject(port, save, "/play/claim", dict(rev=38, session=1, pick=0), 410, "LOOT_EXPIRED")
            commit(port, save, s, "claim", picks(2), stacks=stash, next_id=3)
            # One old unit, two stored, then one of the three fresh units.
            s["stock"][0], s["goods"][0], s["work"][0] = 2, 2, skill(16)
            s.update(turns=63990, character_xp=196)
            commit(port, save, s, "craft", dict(recipe=0, quantity=2), next_id=3)
            storage(port, save, 24)

    for used in (23, 24, 25):
        s = dressed()
        s["journey"]["gear"][0] += used-1
        with fixture(packed(s, next_id=2, sessions=[(1, NOW, [(34, 1), (9, 2)])])) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, used, sessions=[1])
                if used == 23:
                    s["goods"][2] += 2
                retry = commit(port, save, s, "claim", picks(1, 1, 0), next_id=2)
            with resume(binary, assets, save, NOW, retry) as port:
                storage(port, save, used)
                reject(port, save, "/play/claim", dict(rev=38, session=1), 410, "LOOT_EXPIRED")


def expiry(binary, assets):
    for age in (599_999, 600_000):
        s = dressed()
        session = (1, NOW, [(18, 3)])
        with fixture(packed(s, next_id=2, sessions=[session])) as save:
            with resume(binary, assets, save, NOW+599_998) as port:
                storage(port, save, 1, sessions=[1])
            with resume(binary, assets, save, NOW+age) as port:
                form = dict(rev=37, session=1, pick=0)
                reject(port, save, "/play/claim", dict(form, rev=36), 409, "STALE_FORM")
                if age < 600_000:
                    storage(port, save, 1, sessions=[1])
                    s["extra"][4] = 3
                    retry = commit(port, save, s, "claim", picks(1, 0), next_id=2)
                else:
                    storage(port, save, 1)
                    reject(port, save, "/play/claim", form, 410, "LOOT_EXPIRED")
                    # Only a committed action may prune the expired session.
                    s["goods"][2] -= 1
                    retry = commit(port, save, s, "discard", dict(item=9, quantity=1, stash=0),
                                   next_id=2)
            with resume(binary, assets, save, NOW+600_001, retry) as port:
                storage(port, save, 1 + int(age < 600_000))
                reject(port, save, "/play/claim", dict(form, rev=38), 410, "LOOT_EXPIRED")


def claim_once(binary, assets):
    path = "/play/claim"
    forms = [dict(rev=37, session=1, pick=i) for i in (0, 1)]
    for abandon in (True, False):
        s = dressed()
        raw = packed(s, next_id=2, sessions=[(1, NOW, [(14, 3), (18, 5)])])
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                if abandon:
                    winner = 0
                    frame(port, path, forms[winner], abandon=True)
                    deadline = monotonic()+3
                    while save.read_bytes() == raw:
                        if monotonic() >= deadline:
                            raise TimeoutError("unread claim had no effect")
                        sleep(.01)
                    storage(port, save, 2)
                else:
                    gate = Barrier(2, timeout=5)

                    def submit(form):
                        gate.wait()
                        return request(port, path, form)

                    with ThreadPoolExecutor(2) as clients:
                        results = list(clients.map(submit, forms))
                    statuses = [status for status, _ in results]
                    check("one winning claim", sorted(statuses), [200, 409])
                    winner = statuses.index(200)
                    error(results[1-winner], 409, "STALE_FORM")
                s["rev"] = 38
                s["extra"][4*winner] = (3, 5)[winner]
                expected = packed(s, next_id=2)
                compare_bytes(save.read_bytes(), expected)
            with resume(binary, assets, save, NOW, (path, forms[winner])) as port:
                reject(port, save, path, dict(forms[1-winner], rev=38), 410, "LOOT_EXPIRED")
                compare_bytes(save.read_bytes(), expected)


def rollback(binary, assets):
    s = dressed()
    s["stock"][0] = 1_000_000
    pending = dict(next_id=2, sessions=[(1, NOW, [(34, 1), (1, 1)])])
    form = [("rev", 37), *picks(1, 0, 1)]
    with fixture(packed(s, **pending)) as save:
        with resume(binary, assets, save, NOW) as port:
            # The first grant can fit, the second would overflow a stack.
            reject(port, save, "/play/claim", form, 400, "STOCK_LIMIT")
            storage(port, save, 2, sessions=[1])
        with instance(binary, assets, save.parent, NOW) as (port, process):
            # Simulate a concurrent external replacement as in lifecycle.py.
            # Keep the same pending session but change a separate field.
            s["gold"] += 1
            save.write_bytes(packed(s, **pending))
            with preserved(save):
                error(request(port, "/play/claim", dict(rev=37, session=1, pick=0)),
                      409, "SAVE_CONFLICT")
                check("stopped after conflict", process.wait(timeout=3), 1)
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 2, sessions=[1])
            s["journey"]["gear"][15] += 1
            commit(port, save, s, "claim", picks(1, 0), next_id=2)
            storage(port, save, 3)


def forms(binary, assets):
    s = millbrook(dressed())
    s["stock"][0] = 1
    pending = dict(next_id=2, sessions=[(1, NOW, [(18, 2)])])
    deposit = [("rev", 37), ("item", 9), ("quantity", 1)]
    claim = [("rev", 37), *picks(1, 0)]
    with fixture(packed(s, stacks=[(1, 1_000_000, 0), (6, 3, 0)], **pending)) as save:
        with resume(binary, assets, save, NOW) as port:
            for path, form in [
                ("deposit", deposit[1:]), ("deposit", deposit + [("quantity", 1)]),
                ("withdraw", deposit[:-1]), ("withdraw", deposit + [("item", 9)]),
                ("discard", deposit), ("discard", deposit + [("stash", 2)]),
                ("withdraw-batch", [("rev", 37)] + [("item", 6)]*51),
                ("use-stored", dict(rev=37, item=9)),
                ("claim", claim[1:]), ("claim", claim + [("rev", 37)]),
                ("claim", dict(rev=37, pick=0)), ("claim", claim + [("session", 1)]),
                ("claim", claim + [("item", 0)]), ("claim", claim + [("pick", "01")]),
                ("claim", claim + [("pick", 2**32)]),
            ]:
                reject(port, save, "/play/"+path, form, 400, "INVALID_FORM")
            reject(port, save, "/play/deposit-batch", [("rev", 37)], 400, "NOTHING_SELECTED")
            for path, item, quantity, code in [
                ("deposit", 9, 0, "INVALID_QUANTITY"), ("deposit", 9, 4, "INVALID_QUANTITY"),
                ("withdraw", 6, 4, "INVALID_QUANTITY"), ("withdraw", 9, 1, "NOT_STASHED"),
                ("deposit", 6, 1, "ALREADY_STASHED"), ("deposit", 1, 1, "STOCK_LIMIT"),
            ]:
                reject(port, save, "/play/"+path, dict(rev=37, item=item, quantity=quantity), 400, code)
            reject(port, save, "/play/deposit", dict(rev=37, item=20, quantity=1), 404, "NOT_FOUND")
            reject(port, save, "/play/claim", dict(rev=37, session=2), 410, "LOOT_EXPIRED")
            s["extra"][4] = 2
            commit(port, save, s, "claim", picks(1, 0), stacks=[(1, 1_000_000, 0), (6, 3, 0)],
                   next_id=2)
    s["rev"] = MAX_REV
    with fixture(packed(s, **pending)) as save, resume(binary, assets, save, NOW) as port:
        reject(port, save, "/play/claim", claim, 409, "STALE_FORM")
        reject(port, save, "/play/claim", dict(rev=MAX_REV, session=1), 409, "REVISION_LIMIT")


def boundaries(binary, assets):
    # A clock behind a valid save must be distinguished from corruption.
    raw = packed(dressed(), next_id=2, sessions=[(1, NOW+1, [(18, 1)])])
    with fixture(raw) as save:
        refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
        with resume(binary, assets, save, NOW+1) as port:
            storage(port, save, 1, sessions=[1])
    # Gear removals retain an ID. A nearly full file can refuse that extra
    # record. Release one site first, then retry and make a free return.
    raw, site = crowded()
    with fixture(patch(raw, {252:25})) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 25)
            discard = dict(rev=37, item=19, quantity=1, stash=0)
            reject(port, save, "/play/discard", discard, 400, "CAMPAIGN_LIMIT")
            ok(request(port, "/play/abandon", dict(rev=37, site=site)))
            discard["rev"] += 1
            ok(request(port, "/play/discard", discard))
            storage(port, save, 24)
        with resume(binary, assets, save, NOW, ("/play/discard", discard)) as port:
            ok(request(port, "/play/travel", dict(rev=39, destination=0)))
            storage(port, save, 24)


def invalid(binary, assets):
    s = dressed([[21, 0, 0]])
    s["journey"]["gear"][0] = 3
    s["journey"]["gear"][15] = 2
    inner = encode(s)
    valid = packed(s, stacks=[(9, 1, 2)], gear=[36, 41], next_id=2,
                   sessions=[(1, NOW, [(18, 2), (38, 1)])])
    with fixture(valid) as save, resume(binary, assets, save, NOW) as port:
        storage(port, save, 1, sessions=[1])
    cases = [
        valid[:-1], valid + b"0", valid.replace(b"PR8 2", b"PR8 02"),
        valid.replace(b"PR8 2", b"PR8  2"), valid.replace(b"PR7", b"PR8"),
        b"PR8 1 0 0 0 " + inner, b"PR8 0 0 0 0 " + inner,
        b"PR8 4294967296 0 0 0 " + inner, b"PR8 1 4294967295 " + inner,
        b"PR8 1 0 4294967295 " + inner, b"PR8 2 0 0 4294967295 " + inner,
        f"PR8 2 0 0 1 1 {NOW} 4294967295 ".encode() + inner,
    ]
    for rows in [
        [(0, 1, 0)], [(19, 1, 0)], [(9, 0, 0)], [(9, 1_000_001, 0)], [(9, 1, 4)],
        [(9, 1, 0), (9, 2, 0)], [(9, 1, 0), (1, 2, 0)],
    ]:
        cases.append(packed(s, stacks=rows))
    # Zero, ungranted, destroyed, duplicate and out-of-order IDs.
    for ids in ([0], [2], [21], [41, 41], [41, 36]):
        cases.append(packed(s, gear=ids))
    row = (1, NOW, [(18, 1)])
    for sessions in [
        [(0, NOW, [(18, 1)])], [(3, NOW, [(18, 1)])], [row, row],
        [(2, NOW, [(14, 1)]), row], [(1, NOW-1, [(18, 1)]), (2, NOW-2, [(18, 1)])],
        [(1, NOW, [])], [(1, NOW, [(0, 1)])], [(1, NOW, [(39, 1)])],
        [(1, NOW, [(9, 0)])], [(1, NOW, [(14, 1_000_001)])],
        [(1, NOW, [(18, 1), (18, 2)])], [(1, NOW, [(19, 2)])],
    ]:
        cases.append(packed(s, next_id=3, sessions=sessions))
    for index, raw in enumerate(cases):
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(f"damaged PR8 case {index} {exc}") from exc
    return len(cases)


def run(binary, assets):
    groups = (legacy, fifo, batch, champion, wilderness, identity, selection, expiry,
              claim_once, rollback, forms, boundaries)
    for group in groups:
        group(binary, assets)
    rejected = invalid(binary, assets)
    return {"passed": [group.__name__ for group in (*groups, invalid)], "rejected": rejected}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: pack_restart.py BINARY ASSET_DIR")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
