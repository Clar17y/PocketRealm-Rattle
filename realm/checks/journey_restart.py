"""Exercise file and HTTP behavior across real loopback process restarts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic, sleep

from compare import canonical, check, request
from hunt_compare import before_history
from hunt_bench import schedule
from hunt_restart import patch
from lifecycle import HERO, NOW, fixture, frame, ok, preserved, refused_start, reject
from upgrade import resume
from work_bench import town
from work_compare import encode

EXPLORE = "/play/explore"
GATHER = "/play/gather"
OFFER = dict(rev=2, turns=2500, tier=1)
HOUR = 3_600_000


def field(seed):
    state = town(dict(HERO, hp=125, stamina=103, mana=53, turns=64800), 2)
    state.update(seed=seed, zone=1, discovered_at=NOW, gold=105)
    for row in state["nodes"]:
        row["remaining"] = 80
    return encode(state, "PR2")


def read(save):
    tag, *words = before_history(save.read_bytes()).split()
    check("version", tag, b"PR5")
    return list(map(int, words))


def report(words):
    """Offset after the variable number of deposits, sites and occupants."""
    pos = 273 + 5 * words[272]
    count = words[pos]
    pos += 1
    for _ in range(count):
        pos += 5 + 4 * words[pos + 4]
    check("record length", len(words), pos + 24 + 8 * words[pos + 23])
    return pos


def race(binary, assets):
    # The original form remains current on two pages. Only one journey runs.
    with fixture(field(48)) as save:
        with resume(binary, assets, save, NOW) as port:
            gate = Barrier(2, timeout=5)

            def start(_):
                gate.wait()
                return request(port, EXPLORE, OFFER)

            with ThreadPoolExecutor(2) as players:
                a, b = sorted(players.map(start, range(2)))
            check("only one write", (a[0], b[0], b"STALE_FORM" in b[1]), (200, 409, True))
            x = read(save)
            check("wounded", (x[0], x[1], x[5], x[21], x[249]), (3, 64330, 1, 90, 470))
            check("charge", "2,030 turns refunded" in ok(a), True)
            check("two independent oaks", x[272:283], [2, 4, 1, NOW, 77, 0, 6, 1, NOW, 31, 0])
            check("direct log untouched", "No encounters yet" in ok(request(port, "/encounter")), True)
            check("no direct hunt", x[237:249], [0] * 12)
        with preserved(save), resume(binary, assets, save, NOW, (EXPLORE, OFFER)) as port:
            check("identical page", request(port, "/journey"), a)
            check("two sites", "Discovered sites · 2" in ok(request(port, "/explore")), True)
            page = ok(request(port, "/"))
            check("newest first", page.index("Spot #6") < page.index("Spot #4"), True)
            reject(port, save, GATHER, dict(rev=3, node=3, turns=90), 404, "NOT_FOUND")
            reject(port, save, GATHER, dict(rev=3, node=4, turns=29), 400, "INVALID_TURNS")
        return before_history(save.read_bytes())


def gathering(binary, assets, original):
    # Restart after each successful gather. The chosen node never substitutes
    # for another oak of the same type, even when the chosen row disappears.
    old = list(map(int, original.split()[1:]))
    at = NOW + 4 * HOUR
    with fixture(original) as save:
        previous = None
        for rev, (when, node, turns, balance, logs, first, second) in enumerate([
            (NOW, 6, 91, 64240, 3, (77, 0), (28, 0)),
            (at, 4, 31, 64770, 4, (74, 2), (28, 0)),
            (at, 4, 31, 64740, 5, (73, 2), (28, 0)),
            (at, 6, 95040, 63960, 31, (73, 2), ()),
            (at, 1, 30, 63930, 32, (73, 2), ()),
        ], 3):
            with resume(binary, assets, save, when, previous) as port:
                form = dict(rev=rev, node=node, turns=turns)
                ok(request(port, GATHER, form))
                x = read(save)
                check("bank and stock", (x[0], x[1], x[43], x[34]), (rev+1, balance, logs, logs * 5))
                check("starter oak", x[26:28], [77, 2] if node == 1 else [80, 0])
                nodes = [4, 1, NOW, *first] + ([6, 1, NOW, *second] if second else [])
                check("independent nodes", x[272:273 + len(nodes)], [len(nodes)//5, *nodes])
                check("sites and report", x[273 + len(nodes):], old[283:])
                previous = GATHER, form
        with resume(binary, assets, save, at, previous) as port:
            reject(port, save, GATHER, dict(rev=8, node=6, turns=30), 404, "NOT_FOUND")
            ok(request(port, "/play/travel", dict(rev=8, destination=0)))
            reject(port, save, GATHER, dict(rev=9, node=4, turns=30), 400, "WRONG_ZONE")
            ok(request(port, "/play/craft", dict(rev=9, recipe=1, quantity=16)))
            ok(request(port, "/play/travel", dict(rev=10, destination=1)))
            x = read(save)
            check("made planks", (x[43], x[49]), (0, 16))
            check("no refill", x[272:278], [1, 4, 1, NOW, 73, 2])
        later = NOW + 5 * 365 * 24 * HOUR
        with resume(binary, assets, save, later) as port:
            with preserved(save):
                page = ok(request(port, "/"))
                check("nothing left to gather", ("Spot #" in page, "Expired" in page), (False, False))
                reject(port, save, GATHER, dict(rev=11, node=4, turns=30), 400, "NODE_DEPLETED")
            ok(request(port, EXPLORE, dict(rev=11, turns=100, tier=1)))
            y = read(save)
            check("older discovery preserved", y[273:278], [4, 1, NOW, 73, 2])
            check("progress after idle", y[249], 470 + y[report(y) + 2])
        with preserved(save), resume(binary, assets, save, later) as port:
            ok(request(port, "/explore"))


def abandoned(binary, assets):
    # This run includes two sites, a deposit, a cache and a final escape.
    initial = field(81)
    with fixture(initial) as save:
        with resume(binary, assets, save, NOW) as port:
            frame(port, EXPLORE, OFFER, abandon=True)
            deadline = monotonic() + 3
            while save.read_bytes() == initial:
                if monotonic() >= deadline:
                    raise TimeoutError("no committed journey")
                sleep(.01)
            page = request(port, "/journey")
            x = read(save)
            check("saved before retry", (x[0], x[1], x[5], x[249]), (3, 63023, 1, 1777))
            check("gem stocks", x[52:55], [1, 2, 0])
            check("gear", x[252:272], [1] + [0] * 19)
            check("discovered copper", x[272:278], [1, 5, 0, NOW, 62, 0])
        with preserved(save), resume(binary, assets, save, NOW, (EXPLORE, OFFER)) as port:
            check("retained page", request(port, "/journey"), page)
            check("gear in inventory", "Rat Hide Gloves" in ok(request(port, "/inventory")), True)
        return before_history(save.read_bytes())


def old_log(binary, assets):
    _, cycles = schedule()
    raw = cycles[0].rest_save
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                reject(port, save, EXPLORE, dict(rev=3, turns=99, tier=1), 400, "INVALID_TURNS")
                reject(port, save, EXPLORE, dict(rev=3, turns=100, tier=2), 400, "INVALID_TIER")
                reject(port, save, EXPLORE, dict(rev=3, turns=100), 400, "INVALID_FORM")
                reject(port, save, EXPLORE, dict(rev=3, turns=100, tier=1, seed=0), 400, "INVALID_FORM")
            ok(request(port, EXPLORE, dict(rev=3, turns=100, tier=1)))
            check("PR4 log inputs preserved", read(save)[237:249], list(map(int, raw.split()[-12:])))
        with preserved(save), resume(binary, assets, save, NOW) as port:
            check("direct history", "Field Mouse" in ok(request(port, "/encounter")), True)
            check("journey report", "Last journey" in ok(request(port, "/journey")), True)


def direct_after_journey(binary, assets, original):
    # Start with a genuine journey and a zeroed direct log. Also exercise a
    # fully explored zone where an elite can leave an injury above 100 HP.
    r = report(list(map(int, original.split()[1:])))
    veteran = patch(original, {20:59655, 249:30000, 250:3, r+4:30000, r+5:3})
    for initial, elite in ((original, False), (veteran, True)):
        with fixture(initial) as save:
            if elite:
                with resume(binary, assets, save, NOW) as port:
                    ok(request(port, EXPLORE, dict(rev=3, tier=4, turns=100)))
                    x = read(save)
                    # A Tough Great Boar is promoted to an elite after prefix
                    # scaling. It takes one damage, then the hero escapes.
                    check("elite record", x[222:225], [119, 120, NOW])
                    check("wounded escape", (x[5], x[20]), (1, 1_255_737_340))
                    check("abort at turn 11", x[report(x) + 2], 11)
            with resume(binary, assets, save, NOW) as port:
                before = read(save)
                check("no direct hunt yet", before[237:249], [0] * 12)
                form = dict(rev=before[0], mob=10 if elite else 1)
                result = request(port, "/play/fight", form)
                page = ok(result)
                x = read(save)
                check("one charge", (x[0], x[1]), (before[0] + 1, before[1] - 50))
                check("journey retained", x[249:], before[249:])
                check("direct inputs", x[237:239], [NOW, form["mob"]])
                if elite:
                    check("returned injury", x[244:246], [119, 311_754_382])
                    check("new prefix and level", (x[239], x[243]), (0, 1))
                    check("returning opponent", "Returning foe" in page, True)
                    check("new maximum clears injury", x[222:225], [0, 0, 0])
            with preserved(save), resume(binary, assets, save, NOW, ("/play/fight", form)) as port:
                check("direct log reopens", request(port, "/encounter"), result)
                check("journey still readable", "Last journey" in ok(request(port, "/journey")), True)


def malformed(binary, assets, same, tour):
    x = list(map(int, same.split()[1:]))
    r = report(x)
    events = r + 24
    cache = report(list(map(int, tour.split()[1:]))) + 24 + 4 * 8
    cases = [same[:-1], same + b"0", same.replace(b"PR5 ", b"PR4 "), same.rsplit(b" ", 1)[0] + b"\n"]
    for pos, n in [
        (249, 30001), (250, 4), (251, 6), (252, 1_000_001), (272, 2**64 - 1),
        (273, 3), (274, 3), (276, 0), (276, 78), (278, 4), (283, 2**32 - 1),
        (284, 4), (286, 7), (287, 2), (288, 11), (289, 12), (290, 2), (291, 11), (292, 0),
        (r+1, 99), (r+2, 0), (r+3, 2), (r+4, 7500), (r+6, 300), (r+7, 40),
        (r+8, 500000000), (r+9, 126), (r+10, 11), (r+11, 15), (r+23, 2**32 - 1),
        (events, 0), (events+8, 1), (events+9, 7), (events+4, 2), (events+6, 0),
        (events+13, 9), (events+16, 600), (events+48+5, 1),
    ]:
        cases.append(patch(same, {pos:n}))
    for pos, n in [(252, 0), (cache+2, 3), (cache+3, 8), (cache+6, 3), (cache+7, 6)]:
        cases.append(patch(tour, {pos:n}))
    for bad in cases:
        with fixture(bad) as save:
            refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    for pos in (275, 285, r):
        with fixture(patch(same, {pos:NOW + 1})) as save:
            refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
    return len(cases) + 3


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: journey_restart.py BINARY ASSET_DIR")
    binary, assets = (Path(v).resolve() for v in sys.argv[1:])
    same = race(binary, assets)
    direct_after_journey(binary, assets, same)
    gathering(binary, assets, same)
    tour = abandoned(binary, assets)
    old_log(binary, assets)
    rejected = malformed(binary, assets, same, tour)
    print(canonical({"passed": ["duplicate", "lost_receipt", "separate_deposits", "decay",
                                "removed_id", "craft_after_gather", "long_clocks", "saved_gear",
                                "direct_log", "hunt_after_journey", "returning_elite", "damaged_journals"], "rejected": rejected}))
