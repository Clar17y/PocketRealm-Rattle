"""Campaign-level checks against the actual isolated game and its file store."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic, sleep

from compare import canonical, check, request
from hunt_compare import before_history
from hunt_bench import schedule, verify_fight
from lifecycle import (HERO, NOW, RECOVER, REST, TRAIN, battle, fixture, frame, ok, preserved,
                       refused_start, reject)
from upgrade import resume
from work_bench import town
from work_compare import encode

FIGHT = "/play/fight"
SELL = "/play/sell-loot"


def patch(raw, fields):
    parts = raw.split()
    for i, n in fields.items():
        parts[i + 1] = str(n).encode()
    return b" ".join(parts) + b"\n"


def numbers(save):
    tag, *fields = before_history(save.read_bytes()).split()
    check("save format", (tag, len(fields)), (b"PR4", 249))
    return list(map(int, fields))


def lost_receipt(binary, assets, initial, first):
    form = dict(rev=first.rev, mob=1)
    with fixture(initial) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                check("choices", ok(request(port, "/hunt")).count('action="/play/fight"'), 11)
                reject(port, save, FIGHT, dict(**form, seed=13), 400, "INVALID_FORM")
                reject(port, save, FIGHT, dict(rev=first.rev), 400, "INVALID_FORM")
            frame(port, FIGHT, form, abandon=True)
            deadline = monotonic() + 3
            while save.read_bytes() == initial:
                if monotonic() >= deadline:
                    raise TimeoutError("missing commit after abandoned encounter")
                sleep(.01)
            check("charged once", before_history(save.read_bytes()), first.fight_save)
            replay = request(port, "/encounter")
            verify_fight(replay, first)
        with preserved(save), resume(binary, assets, save, NOW, (FIGHT, form)) as port:
            check("unchanged replay", request(port, "/encounter"), replay)
            check("bestiary kill", "Previous encounters · 1 kill" in ok(request(port, "/hunt")), True)
            reject(port, save, SELL, dict(rev=2, item=0, quantity=1), 403, "NOT_IN_TOWN")


def duplicate(binary, assets, initial, first):
    with fixture(initial) as save, resume(binary, assets, save, NOW) as port:
        start = Barrier(2, timeout=5)

        def submit(_):
            start.wait()
            return request(port, FIGHT, dict(rev=first.rev, mob=1))

        with ThreadPoolExecutor(2) as clients:
            replies = sorted(clients.map(submit, range(2)))
        check("one winner", [r[0] for r in replies], [200, 409])
        verify_fight(replies[0], first)
        check("reason", b"STALE_FORM" in replies[1][1], True)
        check("one outcome", before_history(save.read_bytes()), first.fight_save)


def journey(binary, assets):
    # The same actions as a browser run, starting with three old inventory slots
    # and an independent training record. No need to inspect a player's save.
    s = town(dict(HERO, turns=64800, hp=125, stamina=103, mana=53), 2)
    s.update(bout=[NOW - 60_000, 0, 6, 11, 14], zone=1, discovered_at=NOW,
             stock=[4, 2, 6, 0, 0, 0], goods=[0, 0, 2, 0, 0, 0, 0])
    for node in s["nodes"]:
        node["remaining"] = 80
    with fixture(encode(s, "PR3")) as save:
        with resume(binary, assets, save, NOW) as port:
            previous = battle(ok(request(port, "/log")))
            form = dict(rev=2, mob=1)
            reply = ok(request(port, FIGHT, form))
            check("mouse", "42 rounds" in reply and "Victory" in reply, True)
            x = numbers(save)
            check("mouse end", (x[1], x[5], x[7], x[9], x[22], x[63]), (64750, 61, 93, 53, 1, 4))
            check("inventory", (x[42:48], x[48:55]), (s["stock"], s["goods"]))
            check("training preserved", battle(ok(request(port, "/log"))), previous)

        with resume(binary, assets, save, NOW, (FIGHT, form)) as port:
            lost = dict(rev=3, mob=10)
            report = ok(request(port, FIGHT, lost))
            check("knockout", "Knocked out" in report and "38" in report, True)
            x = numbers(save)
            check("returned", (x[1], x[5], x[11], x[17:20]), (64700, 0, 125, [0, 2, NOW]))
            check("great boar injury", x[222:225], [38, 40, NOW])
            check("locked hunt", 'action="/play/fight"' in ok(request(port, "/hunt")), False)
            reject(port, save, FIGHT, dict(rev=4, mob=1), 400, "IS_RECOVERING")
            reject(port, save, "/play/use", dict(rev=4, item=2), 400, "IS_RECOVERING")

        with resume(binary, assets, save, NOW, (FIGHT, lost)) as port:
            ok(request(port, RECOVER, dict(rev=4)))
            check("recovered", numbers(save)[5], 31)
            ok(request(port, TRAIN, dict(rev=5, mob=2, odd=1, even=7)))
            ok(request(port, "/play/craft", dict(rev=6, recipe=0, quantity=2)))
            ok(request(port, "/play/use", dict(rev=7, item=2)))
            check("stored actions", numbers(save)[63:], x[63:])
            check("hunt did not become training", "Great Boar" in ok(request(port, "/encounter")), True)
            ok(request(port, "/play/travel", dict(rev=8, destination=1)))
            final = numbers(save)
            check("paid return", (final[1], final[5], final[17:20]), (64515, 81, [1, 0, NOW]))
            check("stock unchanged by travel", final[24:30], [80, 0] * 3)
            check("crafted and consumed", (final[42], final[48], final[50]), (0, 2, 1))


def level_and_clocks(binary, assets, first):
    # A level-three character is four XP from the new physical skill average.
    raw = patch(first.rest_save, {63:636, 64:0, 66:2})
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            check("old cap", json.loads(ok(request(port, "/api/v1/resources")))["stamina"]["max"], 103)
            ok(request(port, FIGHT, dict(rev=first.rev + 2, mob=1)))
            x = numbers(save)
            check("level crossing", (x[63], x[66], x[243]), (640, 3, 3))
            before = battle(ok(request(port, "/encounter")))
        with resume(binary, assets, save, NOW) as port:
            live = json.loads(ok(request(port, "/api/v1/resources")))["stamina"]
            check("updated rates", live, dict(current=x[7], max=106, regenPerRound=10.4,
                                             regenPerSecond=1.04, restHealPerTurn=5.6))
            ok(request(port, REST, dict(rev=x[0], pool=1, turns=100)))
            check("new stamina", numbers(save)[7], 106)
            check("original melee level in log", "Melee level 3" in before, True)
        later = NOW + 5 * 31_536_000_000
        with resume(binary, assets, save, later) as port:
            with preserved(save):
                check("long-idle options", ok(request(port, "/hunt")).count('action="/play/fight"'), 11)
                check("same fight", battle(ok(request(port, "/encounter"))), before)
            ok(request(port, "/play/travel", dict(rev=x[0] + 1, destination=0)))
            check("untouched skill clock", numbers(save)[65], NOW)
            ok(request(port, "/play/travel", dict(rev=x[0] + 2, destination=1)))
            ok(request(port, FIGHT, dict(rev=x[0] + 3, mob=1)))
            check("melee reset on victory", numbers(save)[65], later)


def damaged(binary, assets, first):
    valid = first.fight_save
    cases = [valid[:-1], valid + b"0", valid.replace(b"PR4", b"PR3"), valid.rsplit(b" ", 1)[0] + b"\n"]
    for i, n in [(0, 0), (67, 1_000_001),
                 (75, 2048), (76, 1), (90, 0), (91, 0), (91, 5), (237, 0), (238, 11),
                 (239, 11), (240, 126), (241, 104), (242, 54), (243, 0), (244, 101),
                 (245, 2**32), (246, 2**31), (247, 5), (248, 2)]:
        cases.append(patch(valid, {i:n}))
    for raw in cases:
        with fixture(raw) as save:
            refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    for fields in ({63:1_000_000_001}, {72:1}, {72:4, 73:4, 74:NOW, 75:1}):
        with fixture(patch(valid, fields)) as save:
            refused_start(binary, assets, save, NOW, "INVALID_STATE")
    for fields in ({65:NOW + 1}, {237:NOW + 1}, {72:1, 73:4, 74:NOW + 1, 75:1}):
        with fixture(patch(valid, fields)) as save:
            refused_start(binary, assets, save, NOW, "CLOCK_RANGE")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: hunt_restart.py BINARY ASSET_DIR")
    binary, assets = (Path(arg).resolve() for arg in sys.argv[1:])
    initial, cycles = schedule()
    first = cycles[0]
    lost_receipt(binary, assets, initial, first)
    duplicate(binary, assets, initial, first)
    journey(binary, assets)
    level_and_clocks(binary, assets, first)
    damaged(binary, assets, first)
    print(canonical({"passed": ["lost_receipt", "duplicate", "separate_logs", "knockout_and_return",
                                "workshop_after_fight", "melee_level", "long_clocks", "invalid_saves"]}))
