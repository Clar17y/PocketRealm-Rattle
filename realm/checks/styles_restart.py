"""PR13 acceptance in private fixed-clock games. Run with BINARY ASSETS.

Only the claim cases test acquisition. XP near a level, cache stock and
nearly destroyed gear are fixtures. All subsequent changes go through HTTP.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic, sleep

from build_compare import prefix as profile
from build_restart import journal
from compare import canonical, check, encode, instance, request, server
from gear_compare import encode as campaign
from gear_restart import EQUIP, FIGHT, JOURNEY, REMOVE, REPAIR, ROOM, hp
from hunt_compare import before_history, compare_bytes
from hunt_restart import patch
from journey_bench import word
from lifecycle import (HERO, NOW, RECOVER, REST, error, fixture, frame, ok,
                       preserved, refused_start, reject)
from outfit_restart import (DISCARD, SELL, base_fields, key, logs_match, rack,
                            town, tracked, worn)
from pack_restart import millbrook, packed, storage
from site_bench import initial
from upgrade import resume
from world_compare import BASE, prefix
from world_restart import TRAVEL, submit, veteran


CLAIM = "/play/starter-weapon"
EMPTY = (0, 0, NOW, 0)
BOW = tracked(1, 42)
STAFF = tracked(2, 43)


def practice(ranged=EMPTY, magic=EMPTY, melee=0, past=()):
    """Only non-default inputs have rows, in PR11 report order."""
    history = dict(past)
    values = [*ranged, *magic, melee, sum(history)]
    for bit in sorted(history):
        values.extend(history[bit])
    return b"PR13 " + " ".join(map(str, values)).encode("ascii") + b" "


def starter(style, serial=1, equipped=0):
    return tracked(serial, 41 + style), 7000, 70, equipped


def claims(binary, assets):
    # A new fallen game is already PR2. The competing forms below also
    # exercise a genuine PR1 migration, retaining the training cooldown.
    fallen = dict(HERO, turns=86400, hp=0, recovery=125)
    sword = starter(0)
    with fixture() as save:
        with server(binary, assets, save.parent, NOW) as port:
            compare_bytes(save.read_bytes(), encode(0, fallen, epoch=NOW))
            for bad in (dict(rev=0), dict(rev=0, style="01"), dict(rev=0, style=-1),
                        [("rev", 0), ("style", 0), ("style", 1)]):
                reject(port, save, CLAIM, bad, 400, "INVALID_FORM")
            reject(port, save, CLAIM, dict(rev=0, style=3), 400, "INVALID_STYLE")
            page = submit(port, CLAIM, 0, style=0)
            check("equipment receipt", f'id="gear-{sword[0]}"' in page, True)
            compare_bytes(save.read_bytes(), practice() + rack(2, [sword]) + encode(1, fallen, epoch=NOW))
            reject(port, save, EQUIP, dict(rev=1, item=sword[0]), 400, "IS_RECOVERING")
        with resume(binary, assets, save, NOW, (CLAIM, dict(rev=0, style=0))) as port:
            submit(port, RECOVER, 1)
            submit(port, EQUIP, 2, item=sword[0])
            recovered = dict(HERO, turns=64675, hp=31)
            compare_bytes(save.read_bytes(), practice() + rack(2, [starter(0, equipped=1)])
                          + encode(3, recovered, epoch=NOW))

    rev, bout = 370862763, (NOW, 0, 6, 11, 14)
    old = encode(rev, HERO, bout=bout)
    forms = [dict(rev=rev, style=s) for s in (1, 2)]
    for lost in (False, True):
        with fixture(old) as save:
            with resume(binary, assets, save, NOW) as port:
                if lost:
                    winner = 1
                    frame(port, CLAIM, forms[winner], abandon=True)
                    deadline = monotonic() + 4
                    while save.read_bytes() == old:
                        if monotonic() >= deadline:
                            raise TimeoutError("no save after abandoned starter claim")
                        sleep(.01)
                    ok(request(port, "/equipment"))
                else:
                    gate = Barrier(2, timeout=5)

                    def claim(form):
                        gate.wait()
                        return request(port, CLAIM, form)

                    with ThreadPoolExecutor(2) as clients:
                        replies = list(clients.map(claim, forms))
                    statuses = [r[0] for r in replies]
                    check("exclusive claim", sorted(statuses), [200, 409])
                    winner = statuses.index(200)
                    error(replies[1-winner], 409, "STALE_FORM")
                    item = starter(forms[winner]["style"])[0]
                    check("winning ID", f'id="gear-{item}"' in ok(replies[winner]), True)
                expected = (practice() + rack(2, [starter(forms[winner]["style"])])
                            + encode(rev+1, HERO, epoch=NOW, bout=bout))
                compare_bytes(save.read_bytes(), expected)
            with preserved(save), resume(binary, assets, save, NOW+1, (CLAIM, forms[winner])) as port:
                reject(port, save, CLAIM, forms[1-winner], 409, "STALE_FORM")
                reject(port, save, CLAIM, dict(rev=rev+1, style=0), 400, "ALREADY_CLAIMED")
                storage(port, save, 1)

    # Replace the private save between load and publication. The prepared
    # claim must not overwrite a different campaign with the same revision.
    with fixture(old) as save, instance(binary, assets, save.parent, NOW) as (port, process):
        save.write_bytes(encode(rev, dict(HERO, turns=999), bout=bout))
        with preserved(save):
            error(request(port, CLAIM, forms[0]), 409, "SAVE_CONFLICT")
            check("conflicted owner stopped", process.wait(timeout=3), 1)


def ownership(binary, assets):
    state = millbrook(initial())
    state["journey"]["gear"][0] = 25
    pending = dict(next_id=2, sessions=[(1, NOW, [(34, 1), (34, 1)])])
    with fixture(packed(state, **pending)) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 25, sessions=[1])
            old = journal(ok(request(port, "/journey")))
            submit(port, CLAIM, 37, style=1)
            state["rev"] = 38
            head = practice() + rack(2, [starter(1)])
            compare_bytes(save.read_bytes(), head + packed(state, **pending))
            storage(port, save, 26, sessions=[1])
            reject(port, save, TRAVEL, dict(rev=38, destination=1), 409, "PENDING_LOOT")
            reject(port, save, SELL, dict(rev=38, item=BOW), 400, "NOT_SELLABLE")
            submit(port, "/play/deposit", 38, item=BOW+18, quantity=1)
            state["rev"] = 39
            compare_bytes(save.read_bytes(), head + packed(state, gear=[BOW], **pending))
        with resume(binary, assets, save, NOW+1) as port:
            storage(port, save, 25, sessions=[1])
            reject(port, save, CLAIM, dict(rev=39, style=2), 400, "ALREADY_CLAIMED")
            submit(port, DISCARD, 39, item=BOW+18, quantity=1, stash=1)
            state["rev"] = 40
            compare_bytes(save.read_bytes(), practice() + rack(2) + packed(state, **pending))
        with resume(binary, assets, save, NOW+2) as port:
            submit(port, CLAIM, 40, style=2)
            state["rev"] = 41
            compare_bytes(save.read_bytes(), practice() + rack(3, [starter(2, 2)]) + packed(state, **pending))
            reject(port, save, EQUIP, dict(rev=41, item=BOW), 404, "NOT_FOUND")
            logs_match(port, save, {"/journey": old})
        # Once the loot expires, the extra weapon still blocks travel.
        with resume(binary, assets, save, NOW+600_000) as port:
            reject(port, save, TRAVEL, dict(rev=41, destination=1), 400, "OVER_ENCUMBERED")

    # A broken tier-one weapon costs 75 turns. One point of maximum
    # guarantees destruction regardless of the repair draw.
    skills = practice((80, 4, NOW-1000, 1), (640, 9, NOW-2000, 3))
    broken = rack(2, [(BOW, 0, 1, 1)])
    for turns in (74, 75):
        with fixture(skills + broken + town(37, stash=[BOW], turns=turns)) as save:
            with resume(binary, assets, save, NOW) as port:
                reject(port, save, CLAIM, dict(rev=37, style=0), 400, "ALREADY_CLAIMED")
                if turns == 74:
                    reject(port, save, REPAIR, dict(rev=37, item=BOW), 400, "INSUFFICIENT_TURNS")
                    continue
                submit(port, REPAIR, 37, item=BOW)
                compare_bytes(save.read_bytes(), skills + rack(2) + town(38, turns=0, seed=word(1035)))
            with resume(binary, assets, save, NOW+1, (REPAIR, dict(rev=37, item=BOW))) as port:
                reject(port, save, REMOVE, dict(rev=38, slot=101), 404, "NOT_FOUND")
                submit(port, CLAIM, 38, style=1)
                compare_bytes(save.read_bytes(), skills + rack(3, [starter(1, 2)])
                              + town(39, turns=0, seed=word(1035)))


def resources(binary, assets):
    # Levels 1/29/20 give stamina level 10 and mana level 20. Equipping
    # after twenty seconds must preserve both clocks and the raw values.
    skills = practice((84100, 0, NOW, 28), (40000, 0, NOW, 19))
    hero = initial()
    hero.update(turns=1000, carry=0, stamina=80, mana=40)
    hero["melee"].update(xp=0, points=0)
    when = NOW + 20000
    head = skills + rack(2, [starter(1, equipped=1)])
    with fixture(skills + rack(2, [starter(1)]) + campaign(hero)) as save:
        with resume(binary, assets, save, when) as port:
            submit(port, EQUIP, 37, item=BOW)
            hero["rev"] = 38
            compare_bytes(save.read_bytes(), head + campaign(hero))
            with preserved(save):
                pools = json.loads(ok(request(port, "/api/v1/resources")))
                check("stamina", pools["stamina"], dict(current=104, max=130, regenPerRound=12,
                                                       regenPerSecond=1.2, restHealPerTurn=8))
                check("mana", pools["mana"], dict(current=56, max=110, regenPerRound=8,
                                                 regenPerSecond=.8, restHealPerTurn=7))
            reject(port, save, REST, dict(rev=37, pool=0, turns=2), 409, "STALE_FORM")
            submit(port, REST, 38, pool=2, turns=2)
            hero.update(rev=39, turns=1018, turn_at=when, mana=70, mana_at=when)
            compare_bytes(save.read_bytes(), head + campaign(hero))
        with resume(binary, assets, save, when, (REST, dict(rev=38, pool=2, turns=2))) as port:
            submit(port, REST, 39, pool=0, turns=100)
            # max(ceil(26/8), ceil(40/7)) turns, not the offered amount.
            hero.update(rev=40, turns=1012, hp_at=when, stamina=130, stamina_at=when, mana=110)
            compare_bytes(save.read_bytes(), head + campaign(hero))
        with resume(binary, assets, save, when+1) as port:
            reject(port, save, REST, dict(rev=40, pool=0, turns=1), 400, "FULLY_RESTED")


def knockout(binary, assets):
    # Upgrade a PR12 with a worn, damaged cache blade. At zero stamina
    # the adventurer can only defend against the Great Boar (seed 0).
    s = veteran(False, seed=0)
    s.update(hp=1, stamina=0, mana=0)
    world = prefix(1, 0, 0, 15)
    blade = (tracked(1, 20), 8721, 110, 1)
    with fixture(rack(2, [blade]) + world + campaign(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, CLAIM, 37, style=2)
            s["rev"] = 38
            compare_bytes(save.read_bytes(), practice() + rack(3, [blade, starter(2, 2)]) + world + campaign(s))
            submit(port, EQUIP, 38, item=STAFF)
            log = journal(submit(port, FIGHT, 39, mob=10))
            check("boar defeat", "Knocked out" in log and "Defend" in log, True)
            check("recovery cost", hp(port), (0, 125, 125))
            raw = before_history(save.read_bytes())
            rows = [(*blade[:3], 0), starter(2, 2, 1)]
            check("default form, staff history", raw.startswith(practice() + rack(3, rows, {1: worn(43)})), True)
            fields = base_fields(raw)
            check("no defeat XP", (fields[63:67], fields[247:249]), ([1000000, 0, NOW, 99], [0, 0]))
            reject(port, save, REMOVE, dict(rev=40, slot=101), 400, "IS_RECOVERING")
        with resume(binary, assets, save, NOW, (FIGHT, dict(rev=39, mob=10))) as port:
            submit(port, RECOVER, 40)
            check("recovered", hp(port), (31, 125, None))
            submit(port, EQUIP, 41, item=blade[0])
            logs_match(port, save, {"/encounter": log})


# Kind, training style, required level, common durability. Level 100 in
# character and Melee deliberately cannot satisfy either weapon skill.
LOCKED = ((10, 1, 8, 90), (11, 2, 8, 90), (21, 1, 16, 110), (22, 2, 16, 110),
          (30, 1, 25, 130), (31, 2, 25, 130), (32, 2, 30, 150), (35, 2, 16, 130))


def threshold_saves(kind, style, level, maximum, broken, *, prior_gear=False):
    """Seed 4. Normal mouse, player first, one Light Attack, one tail."""
    s = veteran(False, seed=4)
    s.update(character_xp=1000000, attributes=19)
    if prior_gear:
        s.update(gear=dict(slots=[0]*4, masks=[0]*3, edits=[]), recipes=0, roomLog=[0]*32)
    stats = (5, 0, 80, 0, 0, 0) if style == 1 else (5, 0, 0, 80, 0, 0)
    weapon = 41 + style
    item = tracked(1, weapon)
    stock = prefix(1, 0, 0, 15, goods=[(key(kind)-BASE, 1, 0)])
    xp = min(100, 10*level) * level**2
    skills = [(43, 43, NOW-43200000, 0)] * 2
    skills[style-1] = (xp-4, 500, NOW-43200000, level-2)
    row = (item, 0 if broken else 7000, 70, 1)
    before = practice(*skills) + rack(2, [row]) + profile(stats) + stock + campaign(s)

    # Only the skill used resets at twelve hours. Keep the level on
    # entry for the replay even after unlocking the cache weapon.
    levels = (level-1, 1) if style == 1 else (1, level-1)
    skills[style-1] = (xp, 4, NOW, level-1)
    head = practice(*skills, past={1: (*levels, weapon if broken else 0)})
    past = {} if broken else {1: worn(weapon)}
    row = (item, 0 if broken else 6997, 70, 1)
    build = profile(stats, {1: stats})
    s.update(rev=38, turns=63950, stamina=192, seed=3485759038, character_xp=1000001,
             last=[NOW, 1, 0, 125, 202, 53, 100, 0, word(4), 119, 4, 1])
    s["records"][1]["mask"] = 1
    s["records"][1]["kills"][0] = 1
    s["extra"][0] = 1
    fought = head + rack(2, [row], past) + build + stock + campaign(s)
    s["rev"] = 39
    rows = [(*row[:3], 0), (tracked(2, kind), maximum*100, maximum, 1)]
    equipped = head + rack(3, rows, past) + build + prefix(1, 0, 0, 15) + campaign(s)
    return before, fought, equipped


def thresholds(binary, assets):
    # Repeat both level-seven hunts with broken weapons and identical
    # draws. The mouse has one physical defence and zero magic defence.
    cases = [(case, False) for case in LOCKED] + [(case, True) for case in LOCKED[:2]]
    for case, broken in cases:
        kind, style, _, _ = case
        before, fought, equipped = threshold_saves(*case, broken)
        with fixture(before) as save:
            with resume(binary, assets, save, NOW) as port:
                reject(port, save, EQUIP, dict(rev=37, item=key(kind)), 400, "INSUFFICIENT_LEVEL")
                log = journal(submit(port, FIGHT, 37, mob=1))
                check("single attack", log.count("<summary>Round "), 1)
                if kind in (10, 11):
                    # Damage roll .61265 in 18..48, 19..50 or 19..51.
                    bow, staff = (20, 21) if broken else (21, 23)
                    damage = bow if style == 1 else staff
                    check("Light Attack", f"Light Attack · {damage} damage" in log, True)
                compare_bytes(save.read_bytes(), fought)
                reject(port, save, EQUIP, dict(rev=37, item=key(kind)), 409, "STALE_FORM")
            with resume(binary, assets, save, NOW, (FIGHT, dict(rev=37, mob=1))) as port:
                submit(port, EQUIP, 38, item=key(kind))
                compare_bytes(save.read_bytes(), equipped)
                reject(port, save, CLAIM, dict(rev=39, style=0), 400, "ALREADY_CLAIMED")
                submit(port, "/play/allocate", 39, attribute=style+1, points=19)
            with resume(binary, assets, save, NOW+1) as port:
                logs_match(port, save, {"/encounter": log})


def forest_saves():
    """Independent projections for a continuous three-report campaign."""
    s = initial()
    s.update(seed=1057, stamina=109, character_xp=1000000, attributes=4)
    s["melee"].update(xp=72, points=0)
    stats = (5, 35, 60, 0, 0, 0)
    magic = (2160, 0, NOW, 5)
    rows = [(BOW, 1, 70, 1)]
    out = [practice((5116, 0, NOW, 6), magic) + rack(2, rows) + profile(stats) + campaign(s)]

    # The 600-word tape has one hit on turn 26. The next four
    # draws select a normal mouse. One hit breaks the last hundredth.
    s.update(rev=38, turns=63900, stamina=99, seed=2524055621, character_xp=1000001)
    s["records"][1]["mask"] = 1
    s["records"][1]["kills"][0] = 1
    trip = s["journey"]
    trip.update(progress=5500, events=[[26, 1, 1, 0, 0, 1, 1, 125]])
    trip["summary"].update(before=5400, skill_xp=4, character_xp=1)
    forms = {4: (7, 6, 0)}
    gear = {4: worn(42)}
    ranged = (5120, 4, NOW, 7)

    def snapshot():
        return (practice(ranged, magic, 1, forms) + rack(2, rows, gear)
                + profile(stats, {bit: stats for bit in forms}) + campaign(s))

    rows = [(BOW, 0, 70, 1)]
    out.append(snapshot())
    s["rev"] = 39
    rows = [(BOW, 0, 70, 0)]
    out.append(snapshot())

    # No weapon. Automatic rooms use Melee even at Ranged 8. The
    # second mouse lands a single hit. The chest contains four pelts.
    site = trip["sites"].pop()["id"]
    log = [NOW, site, 1, 1, 125, 99, 53, 1, s["seed"], 119, 2,
           *([1, 0, 0] * 2), *([0] * 9), 1, 1, 0, 0, 8, 2]
    s.update(rev=40, turns=63800, seed=3316953148, hp=123, stamina=100, mana=64,
             roomLog=log, recipes=0, character_xp=1000003)
    s["melee"].update(xp=80, window=8, points=1)
    s["extra"][1] = 4
    forms[2] = (8, 6, 0)
    out.append(snapshot())

    # Still unarmed. The hunt now uses Ranged. At the top of the
    # 14..39 roll the hit deals 22 damage instead of Melee's 12.
    s["last"] = [NOW, 1, 0, 123, 100, 64, 2, 0, word(s["seed"]), 119, 4, 1]
    s.update(rev=41, turns=63750, seed=1736997917, stamina=90, character_xp=1000004)
    s["records"][1]["kills"][0] = 2
    s["extra"][:2] = [1, 5]
    forms[1] = (8, 6, 0)
    ranged = (5124, 8, NOW, 7)
    out.append(snapshot())
    # Retire the bow, claim and equip a staff, then spend the last
    # four points on Dexterity. All three original profiles survive.
    s.update(rev=45, attributes=0)
    out.append(practice(ranged, magic, 1, forms) + rack(3, [starter(2, 2, 1)], gear)
               + profile((5, 35, 64, 0, 0, 0), {bit: stats for bit in forms}) + campaign(s))
    return out


def forest(binary, assets):
    start, explored, removed, cleared, hunted, final = forest_saves()
    logs = {}
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            logs["/journey"] = journal(submit(port, JOURNEY, 37, turns=100, tier=1))
            check("real ambush", "<h3>Ambush</h3>" in logs["/journey"], True)
            compare_bytes(save.read_bytes(), explored)
            reject(port, save, CLAIM, dict(rev=38, style=2), 400, "ALREADY_CLAIMED")
            submit(port, REMOVE, 38, slot=101)
            compare_bytes(save.read_bytes(), removed)
        with resume(binary, assets, save, NOW) as port:
            room = journal(submit(port, ROOM, 39, site=22))
            logs["/room-log"] = room
            check("two opponents", room.count("<b>Defeated</b>"), 2)
            check("two attacks", room.count("<summary>Round "), 2)
            compare_bytes(save.read_bytes(), cleared)
            hunt = journal(submit(port, FIGHT, 40, mob=1))
            logs["/encounter"] = hunt
            check("unarmed Ranged", "Light Attack · 22 damage" in hunt, True)
            compare_bytes(save.read_bytes(), hunted)
            logs_match(port, save, logs)
        with resume(binary, assets, save, NOW+1, (FIGHT, dict(rev=40, mob=1))) as port:
            submit(port, DISCARD, 41, item=BOW+18, quantity=1, stash=0)
            submit(port, CLAIM, 42, style=2)
            submit(port, EQUIP, 43, item=STAFF)
            submit(port, "/play/allocate", 44, attribute=2, points=4)
            compare_bytes(save.read_bytes(), final)
            logs_match(port, save, logs)
        with resume(binary, assets, save, NOW+20000) as port:
            logs_match(port, save, logs)


def retained_pairs(binary, assets):
    # Start from the accepted threshold hunt. Melee 100 kills the same
    # mouse with a broken mace. Strip the sole lifetime grant afterwards.
    _, original, _ = threshold_saves(*LOCKED[0], True, prior_gear=True)
    mace = patch(original, {12: 4})
    # PR4 fields, empty gear and room, then three journey fields.
    i = mace.split().index(b"PR7") + 249 + 10 + 3 + 15
    check("one common mace", mace.split()[i+1:i+6], [b"1"] + [b"0"] * 4)
    yield "unearned broken mace", mace, patch(mace, {i: 0})
    _, trip, _, room, *_ = forest_saves()
    # A level-one bow still credits Ranged in the ambush. In the
    # unarmed room only Melee counts despite the higher Ranged level.
    bow = patch(trip, {0: 4, 3: 0, 10: 1})
    yield "journey ranged award", bow, patch(bow, {0: 3})
    i = room.split().index(b"PR6") + 63
    melee = patch(room, {i: 8, i+3: 0})
    yield "room melee award", melee, patch(melee, {i: 7})
    j = melee.split().index(b"PR12")
    check("working bow", melee.split()[j+8], b"42")
    sword = patch(melee, {i: 12, j: 3, j+7: 41})
    yield "combined melee awards", sword, patch(sword, {i: 11})
    staff = patch(bow, {4: 4, 7: 0, 11: 1, 12: 43})
    # A broken staff still selects Magic and grants no bonuses.
    old, tail = staff.split(b"PR12 ", 1)
    staff = old + rack(3, [starter(1)]) + b"PR11 " + tail.split(b"PR11 ", 1)[1]
    yield "journey magic award", staff, patch(staff, {4: 3})

    # Two genuine submissions on the old PR5 to PR6 path.
    s = initial()
    s.update(seed=1057, character_xp=0, attributes=0)
    with fixture(campaign(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, JOURNEY, 37, turns=100, tier=1)
            check("first character award", before_history(save.read_bytes()).split()[23], b"1")
            submit(port, ROOM, 38, site=22)
            both = before_history(save.read_bytes())
            check("cumulative character XP", both.split()[23], b"3")
    yield "combined character awards", both, patch(both, {22: 2})


def corruptions():
    base = encode(1, HERO, epoch=NOW)
    bow = rack(2, [starter(1)])
    valid = practice() + bow + base
    yield "missing LF", valid[:-1]
    yield "extra LF", valid + b"\n"
    yield "extra word", valid[:-1] + b" 0\n"
    yield "double space", valid.replace(b" ", b"  ", 1)
    yield "leading zero", patch(valid, {1: "00"})
    yield "unsigned overflow", patch(valid, {4: 2**32})
    yield "missing rack", practice() + base
    yield "missing practice", bow + base
    yield "legacy payload", practice() + bow + encode(1, HERO)
    yield "missing history words", patch(valid, {9: 1})
    yield "unknown bit", patch(valid, {9: 128})
    yield "no Forest report", patch(valid, {8: 1})
    yield "no hunt", practice(past={1: (1, 1, 42)}) + bow + base
    yield "duplicate starters", practice() + rack(3, [starter(1), starter(2, 2)]) + base
    for name, item in (("uncommon starter", tracked(1, 42, 2)), ("unknown kind", tracked(1, 163)),
                       ("catalog only", tracked(1, 38))):
        yield name, practice() + rack(2, [(item, 7000, 70, 0)]) + base

    # Mutate the exact accepted bow hunt. An omitted default is legal,
    # as is losing the live weapon. An explicit default, a second main
    # hand in the same report or a truncated row is never canonical.
    _, fought, _ = threshold_saves(*LOCKED[0], False)
    _, rest = fought.split(b"PR12 ", 1)
    inner = b"PR12 " + rest
    yield "extra history words", patch(fought, {9: 0})
    yield "truncated row", fought.replace(b"7 1 0 PR12 ", b"7 1 PR12 ", 1)
    yield "explicit default", patch(fought, {10: 1})
    yield "zero level", patch(fought, {11: 0})
    yield "future ranged", patch(fought, {10: 9})
    yield "future magic", patch(fought, {11: 2})
    yield "broken and working hand", patch(fought, {12: 43})
    yield "unexpected room", practice((5120, 4, NOW, 7), (43, 43, NOW-43200000, 0),
                                      past={1: (7, 1, 0), 2: (7, 1, 0)}) + inner
    _, broken, _ = threshold_saves(*LOCKED[0], True)
    yield "broken gloves", patch(broken, {12: 7})
    yield "unknown broken kind", patch(broken, {12: 163})
    yield "future forest melee", patch(forest_saves()[-1], {8: 3})


def invalid(binary, assets):
    count = 0
    for name, raw in corruptions():
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(f"PR13 {name}: {exc}") from exc
        count += 1
    for name, accepted, invalid_save in retained_pairs(binary, assets):
        with fixture(accepted) as save:
            with resume(binary, assets, save, NOW) as port:
                ok(request(port, "/skills"))
        with fixture(invalid_save) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(f"retained {name}: {exc}") from exc
        count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: styles_restart.py BINARY ASSETS")
    binary, assets = (Path(arg).resolve() for arg in sys.argv[1:])
    checks = (claims, ownership, resources, knockout, thresholds, forest)
    for run in checks:
        run(binary, assets)
    print(canonical(dict(passed=[run.__name__ for run in checks], weapons=len(LOCKED),
                         rejected=invalid(binary, assets))))
