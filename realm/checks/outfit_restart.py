"""Equipment transactions and retained combat inputs in private Linux games.

Run with python3 -B outfit_restart.py BINARY ASSETS. Only the wolf chest
case tests acquisition. Other stock and near-break conditions are fixtures.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic, sleep

from build_compare import prefix as profile
from build_restart import journal, player
from compare import canonical, check, request
from gear_compare import encode
from gear_restart import EQUIP, FIGHT, JOURNEY, REMOVE, REPAIR, ROOM, hp
from hunt_compare import before_history, compare_bytes
from hunt_restart import patch
from journey_bench import word
from lifecycle import NOW, error, fixture, frame, ok, preserved, refused_start, reject
from pack_restart import packed, storage
from upgrade import resume
from vault_world import encode as vault_save, pr9
from world_compare import BASE, prefix
from world_restart import TRAVEL, goods, submit, veteran

SELL = "/play/sell-gear"
DISCARD = "/play/discard"
WORLD_ROOM = "/play/world-room"
TICK = 14_400_000


def key(kind, rarity=1):
    return BASE + 88 + (kind - 5)*5 + rarity - 1


def tracked(serial, kind, rarity=1):
    return 1_000_000_000 + (serial - 1)*1000 + (kind - 1)*5 + rarity


def worn(weapon=0, chest=0, gloves=0, ring=0):
    return (weapon, 0, 0, chest, 0, 0, gloves, 0, ring, 0, 0, 0)


def rack(next_serial, rows=(), past=()):
    values = [next_serial, len(rows)]
    for row in rows:
        values.extend(row)
    history = dict(past)
    values.append(sum(history))
    for bit in sorted(history):
        values.extend(history[bit])
    return b"PR12 " + " ".join(map(str, values)).encode("ascii") + b" "


def base_fields(raw):
    return list(map(int, player(raw)[1].split()[1:]))


def belt_wear(raw):
    # The legacy belt takes the same hits as every working armor piece.
    fields = base_fields(raw)
    edits = fields[257:257+3*fields[256]]
    remaining = dict(zip(edits[::3], edits[1::3]))
    return 6000 - remaining.get(6, 6000)


def world_goods(raw):
    section = raw.split(b"PR9 ", 1)[1].split(b" PR", 1)[0]
    return goods(list(map(int, section.split())))


def logs_match(port, save, logs):
    with preserved(save):
        for path, original in logs.items():
            check("replayed " + path, journal(ok(request(port, path))), original)


def town(rev, stock=(), stash=(), **changes):
    s = veteran(False)
    s.update(rev=rev, zone=0, previous=1, character_xp=1_000_000, attributes=99, **changes)
    # One potion stack and 22 spare legacy gloves leave a single free slot.
    s["journey"]["gear"] = [22] + [0]*19
    return prefix(0, 1, 0, 15, goods=stock) + packed(s, gear=stash)


def admission(binary, assets):
    blade, first, second = key(20), tracked(1, 20), tracked(2, 20)
    raw = town(37, [(blade-BASE, 1, 1)])
    form = dict(rev=37, item=blade)
    active = (first, 11000, 110, 1)
    expected = rack(2, [active]) + town(38, [(blade-BASE, 0, 1)])
    for lost in (True, False):
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, 24)
                reject(port, save, "/play/withdraw", dict(rev=37, item=blade, quantity=1),
                       400, "INVENTORY_FULL")
                if lost:
                    frame(port, EQUIP, form, abandon=True)
                    deadline = monotonic() + 3
                    while save.read_bytes() == raw:
                        if monotonic() >= deadline:
                            raise TimeoutError("unread activation produced no save")
                        sleep(.01)
                else:
                    gate = Barrier(2, timeout=5)

                    def equip(_):
                        gate.wait()
                        return request(port, EQUIP, form)

                    with ThreadPoolExecutor(2) as clients:
                        winner, loser = sorted(clients.map(equip, range(2)))
                    error(loser, 409, "STALE_FORM")
                    check("winning receipt", f"Equipped Common Crawler Fang Blade #{first}" in ok(winner), True)
                compare_bytes(save.read_bytes(), expected)
                storage(port, save, 23)
            with resume(binary, assets, save, NOW, (EQUIP, form)) as port:
                reject(port, save, EQUIP, dict(rev=38, item=blade), 404, "NOT_FOUND")
                reject(port, save, SELL, dict(rev=38, item=first), 400, "ITEM_EQUIPPED")
                reject(port, save, "/play/deposit", dict(rev=38, item=first+18, quantity=1),
                       400, "ITEM_EQUIPPED")
                with preserved(save):
                    page = ok(request(port, REPAIR, dict(rev=38, item=first)))
                    check("free repair", "already at full durability" in page, True)
                if lost:
                    continue
                submit(port, "/play/withdraw", 38, item=blade, quantity=1)
                submit(port, EQUIP, 39, item=blade)
                spare = (first, 11000, 110, 0)
                compare_bytes(save.read_bytes(), rack(3, [spare, (second, 11000, 110, 1)]) + town(40))
                storage(port, save, 24)
                submit(port, "/play/deposit", 40, item=first+18, quantity=1)
                reject(port, save, SELL, dict(rev=41, item=first), 400, "ITEM_IN_STASH")
                page = submit(port, EQUIP, 41, item=first)
                check("stashed owner", "Equipped from stash" in page, True)
                compare_bytes(save.read_bytes(), rack(3, [active, (second, 11000, 110, 0)])
                              + town(42, stash=[first]))
                storage(port, save, 24)
            with resume(binary, assets, save, NOW) as port:
                reject(port, save, DISCARD, dict(rev=42, item=first+18, quantity=1, stash=1),
                       400, "ITEM_EQUIPPED")
                submit(port, SELL, 42, item=second)
                compare_bytes(save.read_bytes(), rack(3, [active]) + town(43, stash=[first], gold=149))
                submit(port, REMOVE, 43, slot=101)
                storage(port, save, 23)
                submit(port, DISCARD, 44, item=first+18, quantity=1, stash=1)
                compare_bytes(save.read_bytes(), rack(3) + town(45, gold=149))
            with preserved(save), resume(binary, assets, save, NOW) as port:
                for item in (first, second, blade):
                    reject(port, save, EQUIP, dict(rev=45, item=item), 404, "NOT_FOUND")


def last_serial(binary, assets):
    # Rejected activation cannot spend the last serial. Existing tracked
    # items can still be equipped after allocation reaches its limit.
    blade, staff = key(20), key(35)
    item = tracked(3_000_000, 20)
    goods_left = [(blade-BASE, 1, 0), (staff-BASE, 1, 0)]
    start = [(blade-BASE, 2, 0), (staff-BASE, 1, 0)]
    with fixture(rack(3_000_000) + town(37, start)) as save:
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, EQUIP, dict(rev=37, item=staff), 400, "INSUFFICIENT_LEVEL")
            submit(port, EQUIP, 37, item=blade)
            head = rack(3_000_001, [(item, 11000, 110, 1)])
            compare_bytes(save.read_bytes(), head + town(38, goods_left))
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, EQUIP, dict(rev=38, item=blade), 400, "CAMPAIGN_LIMIT")
            reject(port, save, REMOVE, dict(rev=38, slot=113), 400, "INVALID_SLOT")
            submit(port, REMOVE, 38, slot=101)
            submit(port, EQUIP, 39, item=item)
            compare_bytes(save.read_bytes(), head + town(40, goods_left))


def repairs(binary, assets):
    # The same broken, worn, stashed chest can be one turn short, refill
    # with exactly one point of decay (legendary), or lose its last point.
    item = tracked(1, 34, 5)
    form = dict(rev=37, item=item)
    for turns, maximum in [(112, 120), (113, 120), (113, 1)]:
        raw = rack(2, [(item, 0, maximum, 1)]) + town(37, stash=[item], turns=turns)
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                check("broken chest", hp(port), (125, 125, None))
                if turns == 112:
                    reject(port, save, REPAIR, form, 400, "INSUFFICIENT_TURNS")
                    continue
                page = submit(port, REPAIR, **form)
                destroyed = maximum == 1
                phrase = "destroyed during repair" if destroyed else "New maximum durability 119"
                check("repair receipt", phrase in page and "Spent 113 turns" in page, True)
                rows = [] if destroyed else [(item, 11900, 119, 1)]
                expected = rack(2, rows) + town(38, stash=[] if destroyed else [item],
                                                seed=word(1035), turns=0)
                compare_bytes(save.read_bytes(), expected)
            with preserved(save), resume(binary, assets, save, NOW, (REPAIR, form)) as port:
                check("repaired cap", hp(port), (125, 125 if destroyed else 133, None))
                storage(port, save, 23)
                if destroyed:
                    reject(port, save, REMOVE, dict(rev=38, slot=104), 404, "NOT_FOUND")
                    reject(port, save, EQUIP, dict(rev=38, item=item), 404, "NOT_FOUND")


def wolves():
    # vault-world.mjs gear-34. Seven decayed enemies leave the mini-boss.
    # Raise character XP for the level-eight chest, keeping the original
    # starter allocation, melee level, combat resources, kit and rolls.
    roles = ((1, 0), (0, 0), (0, 0), (0, 2))
    party = [(11, role, 0, room) for room, pair in enumerate(roles, 1) for role in pair]
    return pr9(party, at=NOW-7*TICK, seed=774553834, hp=130, stamina=103,
               character_xp=1_000_000, attributes=99, recipes=0, roomLog=[0]*32,
               gear=dict(slots=[1, 6, 11, 16], masks=[0]*3, edits=[]))


def earned(binary, assets):
    chest, item = key(34), tracked(1, 34)
    stats = (6, 0, 0, 0, 0, 0)
    logs = {}
    with fixture(wolves()) as save:
        check("no initial chest", world_goods(save.read_bytes()), {})
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, EQUIP, dict(rev=37, item=chest), 404, "NOT_FOUND")
            room = journal(submit(port, WORLD_ROOM, 37, site=3))
            logs["/room-log"] = room
            for marker in ("Site cleared", "Site #3 · Room 4 of 4", "Alpha Pelt Chest", "<summary>Round 1 "):
                check("wolf chest " + marker, marker in room, True)
            cleared = before_history(save.read_bytes())
            check("PR10 receipt", cleared.startswith(b"PR10 1 0 0 "), True)
            check("one earned chest", world_goods(cleared)[chest], [1, 0])
        with resume(binary, assets, save, NOW, (WORLD_ROOM, dict(rev=37, site=3))) as port:
            submit(port, "/play/allocate", 38, attribute=0, points=1)
            outer, base = player(cleared)
            compare_bytes(save.read_bytes(), profile(stats) + outer + patch(base, {0:39, 23:98}))
        with resume(binary, assets, save, NOW) as port:
            equipment = ok(request(port, "/equipment"))
            check("earned control", f'name="item" value="{chest}"' in equipment
                  and "Equip one · Common Alpha Pelt Chest" in equipment, True)
            old_hp = hp(port)[0]
            page = submit(port, EQUIP, 39, item=chest)
            for text in (f"Equipped Common Alpha Pelt Chest #{item}", "HP bonus <b>+13</b>",
                         'name="slot" value="104"'):
                check("mixed gear " + text, text in page, True)
            check("no free healing", hp(port), (old_hp, 143, None))
            raw = before_history(save.read_bytes())
            head = rack(2, [(item, 12000, 120, 1)]) + profile(stats)
            check("PR12 over PR11 and PR10", raw.startswith(head + b"PR10 "), True)
            other = world_goods(cleared)
            del other[chest]
            check("exact conversion", world_goods(raw), other)
            reject(port, save, EQUIP, dict(rev=40, item=chest), 404, "NOT_FOUND")
            submit(port, "/play/rest", 40, pool=0, turns=50)
            check("rest with chest", hp(port), (143, 143, None))
            submit(port, REMOVE, 41, slot=104)
            check("projected health", hp(port), (135, 135, None))
            check("raw health", base_fields(save.read_bytes())[5], 143)
        with resume(binary, assets, save, NOW) as port:
            check("reopened cap", hp(port), (135, 135, None))
            submit(port, EQUIP, 42, item=item)
            check("stored health restored", hp(port), (143, 143, None))
            hunt = journal(submit(port, FIGHT, 43, mob=11))
            logs["/encounter"] = hunt
            check("mixed hunt", "Your HP 143 →" in hunt and "<summary>Round 1 " in hunt, True)
            hunted = before_history(save.read_bytes())
            loss = belt_wear(hunted) - belt_wear(cleared)
            check("same armor loss", int(hunted.split()[4]), 12000-loss)
            logs["/journey"] = journal(submit(port, JOURNEY, 44, tier=1, turns=100))
            logs["/travel-log"] = journal(submit(port, TRAVEL, 45, destination=1))
            check("world journey", "Deep Forest · Last journey" in logs["/journey"], True)
            check("return", "Free travel · No ambushes" in logs["/travel-log"], True)
            submit(port, REMOVE, 46, slot=104)
            submit(port, DISCARD, 47, item=item+18, quantity=1, stash=0)
            submit(port, REMOVE, 48, slot=4)
            submit(port, "/play/allocate", 49, attribute=1, points=1)
            bits = (8, 16, 32)
            expected = rack(2, past={b:worn(chest=34) for b in bits})
            expected += profile((6, 1, 0, 0, 0, 0), {b:stats for b in bits})
            check("both historical profiles", before_history(save.read_bytes()).startswith(expected + b"PR10 "), True)
            logs_match(port, save, logs)
        with preserved(save), resume(binary, assets, save, NOW+1) as port:
            reject(port, save, EQUIP, dict(rev=50, item=item), 404, "NOT_FOUND")
            logs_match(port, save, logs)
    return hunted


def equipment_luck(binary, assets):
    # The next roll lies between 3% at zero and 3.9% with the ring.
    # The original route reads equipment Luck, not the character attribute.
    ring = key(6)
    for equipped in (False, True):
        for luck in (0, 99):
            s = veteran(False, seed=2007565284)
            s.update(character_xp=1_000_000, attributes=99)
            s["skills"][0].update(xp=0, points=0)
            raw = prefix(1, 0, 0, 15, goods=[(ring-BASE, 1, 0)]) + encode(s)
            with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
                rev = 37
                if luck:
                    submit(port, "/play/allocate", rev, attribute=4, points=luck)
                    rev += 1
                if equipped:
                    submit(port, EQUIP, rev, item=ring)
                    rev += 1
                submit(port, "/play/gather", rev, node=0, turns=30)
                fields = base_fields(save.read_bytes())
                check("single gem draw", fields[20], 148176371)
                check("ore and gear-only gem", fields[42:48], [1, 0, 0, int(equipped), 0, 0])


def forest(binary, assets):
    equipment_luck(binary, assets)
    # A second copy will displace the broken blade. The old gloves and
    # mace share their physical slots with the tracked gloves and blade.
    s = veteran(seed=9)
    s.update(character_xp=1_000_000, attributes=99)
    s["gear"]["slots"][3] = 0
    stock = [(key(k)-BASE, 1, 0) for k in (7, 20)]
    blade, gloves, spare = tracked(1, 20), tracked(2, 7), tracked(3, 20)
    raw = rack(2, [(blade, 1, 110, 1)]) + prefix(1, 0, 0, 15, goods=stock) + encode(s)
    logs = {}
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, EQUIP, 37, item=key(7))
            reject(port, save, REMOVE, dict(rev=38, slot=1), 404, "NOT_FOUND")
            room = journal(submit(port, ROOM, 38, site=22))
            logs["/room-log"] = room
            check("two hits", "Hits dealt 2 · Hits taken 1" in room, True)
            past = {2:worn(20, gloves=7)}
            rows = [(blade, 0, 110, 1), (gloves, 7997, 80, 1)]
            after = before_history(save.read_bytes())
            check("distinct wear", after.startswith(rack(3, rows, past) + b"PR9 "), True)
            check("legacy slots and masks", base_fields(after)[249:256], [0, 6, 11, 0, 0, 6, 0])
        with resume(binary, assets, save, NOW, (ROOM, dict(rev=38, site=22))) as port:
            page = ok(request(port, "/equipment"))
            check("broken still worn", "Broken" in page and 'name="slot" value="101"' in page, True)
            logs["/encounter"] = journal(submit(port, FIGHT, 39, mob=1))
            past[1] = worn(gloves=7)
            after = before_history(save.read_bytes())
            current = 8000 - belt_wear(after)
            check("gloves never healed", 0 < current <= 7997, True)
            rows[1] = (gloves, current, 80, 1)
            check("broken excluded", after.startswith(rack(3, rows, past) + b"PR9 "), True)
            submit(port, EQUIP, 40, item=key(20))
            rows[0] = (blade, 0, 110, 0)
            rows.append((spare, 11000, 110, 1))
            check("independent copies", before_history(save.read_bytes()).startswith(rack(4, rows, past) + b"PR9 "), True)
            submit(port, EQUIP, 41, item=1)
            reject(port, save, REMOVE, dict(rev=42, slot=107), 404, "NOT_FOUND")
            logs["/journey"] = journal(submit(port, JOURNEY, 42, turns=100, tier=1))
            past[4] = worn(20)
            submit(port, EQUIP, 43, item=16)
            for rev, item in enumerate((blade, gloves, spare), 44):
                submit(port, DISCARD, rev, item=item+18, quantity=1, stash=0)
            final = before_history(save.read_bytes())
            check("deleted gear history", final.startswith(rack(4, past=past) + b"PR9 "), True)
            check("legacy restored", base_fields(final)[249:256], [1, 6, 11, 16, 6, 6, 7])
            logs_match(port, save, logs)
        with preserved(save), resume(binary, assets, save, NOW+1) as port:
            logs_match(port, save, logs)


def spiders():
    # vault-world.mjs zero-hp-win. Sprite Dust Ring changes magic power and
    # luck only. Its last hundredth should break without changing melee rolls.
    at = NOW-TICK
    sites = [dict(id=i, zone=3, at=at, family=0, size=0, status=[0]*3,
                  slots=[[37, 0, 0, 1], [37, 1, 0, 1]]) for i in (3, 4)]
    trip = dict(at=at, to=3, end=3, offered=100, spent=100, level=100, tier=2,
                before=12000, after=12100, revealed=0, skill_xp=0, character_xp=0,
                lost=0, start_hp=125, end_hp=125, drops=[], events=[[3, i*10, i, 0, 0, 2] for i in (3, 4)])
    trip["from"] = 3
    s = dict(zone=3, previous=1, home=0, time=NOW, hp=25, stamina=103, mana=53, mask=0,
             rev=37, turns=64000, seed=0, gold=119, recovery=0, melee=veteran(False)["melee"],
             character_xp=1_000_000, attributes=99, gear={}, stacks={}, journey=trip, sites=sites, next_id=5)
    return rack(2, [(tracked(1, 12), 1, 100, 1)]) + vault_save(s)


def poison(binary, assets):
    item = tracked(1, 12)
    past = {64:worn(ring=12)}
    with fixture(spiders()) as save:
        with resume(binary, assets, save, NOW) as port:
            room = journal(submit(port, WORLD_ROOM, 37, site=3))
            check("poison win", "Site cleared" in room and "poison took your last HP" in room, True)
            check("not recovering", hp(port), (0, 125, None))
            expected = rack(2, [(item, 0, 100, 1)], past)
            check("last hit broke ring", before_history(save.read_bytes()).startswith(expected + b"PR10 "), True)
            reject(port, save, WORLD_ROOM, dict(rev=38, site=4), 400, "NO_HP")
        with resume(binary, assets, save, NOW) as port:
            submit(port, REMOVE, 38, slot=109)
            submit(port, DISCARD, 39, item=item+18, quantity=1, stash=0)
            check("room outlives ring", before_history(save.read_bytes()).startswith(rack(2, past=past) + b"PR10 "), True)
        for elapsed, points in [(1666, 0), (1667, 1)]:
            with preserved(save), resume(binary, assets, save, NOW+elapsed) as port:
                check("passive health", hp(port), (points, 125, None))
                logs_match(port, save, {"/room-log":room})


def corruptions(hunted):
    # Start from a real 143-HP hunt. Removing its chest input is impossible
    # even though deleting the live item alone would be perfectly legal.
    head, inner = hunted.split(b"PR11 ", 1)
    inner = b"PR11 " + inner
    row = (tracked(1, 34), int(head.split()[4]), 120, 1)
    past = {8:worn(chest=34)}
    check("original hunt header", head, rack(2, [row], past))
    yield "missing newline", hunted[:-1]
    yield "trailing data", hunted + b"0"
    yield "leading zero", hunted.replace(b"PR12 2 ", b"PR12 02 ", 1)
    yield "truncated record", b"PR12 2 1 1000000166 0 120 " + inner
    yield "missing world", head + player(inner)[1]
    yield "omitted history", rack(2, [row]) + inner
    yield "empty history", rack(2, [row], {8:worn()}) + inner
    yield "history without log", rack(2, [row], {1:worn(chest=34), **past}) + inner
    yield "legacy weapon conflict", rack(3, [row], {8:worn(20, 34)}) + inner
    yield "old level one", rack(2, past={32:worn(20)}) + wolves()
    yield "legacy glove conflict", rack(2, [(tracked(1, 7), 0, 80, 1)]) + wolves()
    yield "dangling stash", rack(2) + town(37, stash=[row[0]])
    other = (tracked(2, 34), 0, 120, 1)
    for reason, rows in [
        ("duplicate id", [row, row]), ("duplicate serial", [row, (tracked(1, 34, 2), 0, 120, 0)]),
        ("descending", [other, (*row[:3], 0)]), ("broken slot conflict", [row, other]),
    ]:
        yield reason, rack(3, rows, past) + inner
    for reason, fields in [
        ("inactive", {0:1}), ("serial limit", {0:3_000_002}), ("count", {1:2**32-1}),
        ("unissued id", {2:tracked(2, 34)}), ("legacy id", {2:tracked(1, 4)}),
        ("catalog only", {2:tracked(1, 37)}), ("magic locked", {2:tracked(1, 35)}),
        ("overfull", {3:12001}), ("zero maximum", {3:0, 4:0}),
        ("excess maximum", {4:121}), ("worn flag", {5:2}), ("history mask", {6:128}),
        ("wrong slot", {10:7}), ("legacy history", {10:0, 13:1}),
    ]:
        yield reason, patch(hunted, fields)
    # No touched sites, one mini-boss. The PR10 party begins after its
    # three header words, thirteen attempt fields and the opponent count.
    before, room = hunted.split(b"PR10 ", 1)
    check("original mini-boss", room.split()[17:20], [b"11", b"2", b"0"])
    yield "unknown opponent role", before + patch(b"PR10 " + room, {18:3})


def invalid(binary, assets, hunted):
    count = 0
    for reason, damaged in corruptions(hunted):
        with fixture(damaged) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(reason) from exc
        count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: outfit_restart.py BINARY ASSETS")
    binary, assets = (Path(v).resolve() for v in sys.argv[1:])
    admission(binary, assets)
    last_serial(binary, assets)
    repairs(binary, assets)
    hunted = earned(binary, assets)
    forest(binary, assets)
    poison(binary, assets)
    rejected = invalid(binary, assets, hunted)
    print(canonical(dict(passed=["duplicate", "lost_reply", "full_pack", "stash_swap", "sale", "last_serial",
                                 "repair", "destruction", "earned_chest", "clipped_hp", "mixed_logs",
                                 "breakage", "zero_hp"], rejected=rejected)))
