"""Native site history, at-most-once charges and on-disk compatibility."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic, sleep

from compare import canonical, check, request
from hunt_compare import before_history
from hunt_restart import patch
from journey_restart import EXPLORE, OFFER, field
from lifecycle import NOW, fixture, frame, ok, preserved, refused_start, reject
from site_bench import initial, schedule, verify_page
from site_compare import LIMIT, encode
from upgrade import resume

PLAY = "/play/room"
DROP = "/play/abandon"
LOG = "/room-log"
TICK = 14_400_000


def words(save):
    tag, *rest = before_history(save.read_bytes()).split()
    check("format", tag, b"PR6")
    return list(map(int, rest))


def duplicate(binary, assets, start, first):
    form = dict(rev=first.rev, site=first.site)
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, PLAY, dict(**form, cost=0), 400, "INVALID_FORM")
            reject(port, save, PLAY, dict(rev=37), 400, "INVALID_FORM")
            gate = Barrier(2, timeout=5)

            def submit(_):
                gate.wait()
                return request(port, PLAY, form)

            with ThreadPoolExecutor(2) as clients:
                success, retry = sorted(clients.map(submit, range(2)))
            check("winner and refusal", (success[0], retry[0], b"STALE_FORM" in retry[1]), (200, 409, True))
            verify_page(success, first)
            check("unique commit", before_history(save.read_bytes()), first.save)
        with preserved(save), resume(binary, assets, save, NOW, (PLAY, form)) as port:
            check("same result", request(port, LOG), success)
            reject(port, save, PLAY, dict(rev=38, site=first.site), 404, "NOT_FOUND")
            reject(port, save, DROP, dict(rev=38, site=first.site), 404, "NOT_FOUND")


def unread_chest(binary, assets, cycles):
    # The twelfth site learns a recipe. The next grants the gloves themselves.
    for i in (11, 12):
        before = cycles[i-1].save
        plan = cycles[i]
        form = dict(rev=plan.rev, site=plan.site)
        with fixture(before) as save:
            with resume(binary, assets, save, NOW) as port:
                frame(port, PLAY, form, abandon=True)
                deadline = monotonic() + 3
                while save.read_bytes() == before:
                    if monotonic() >= deadline:
                        raise TimeoutError("site charge did not reach the file")
                    sleep(.01)
                verify_page(request(port, LOG), plan)
                check("reward accepted once", before_history(save.read_bytes()), plan.save)
            with preserved(save), resume(binary, assets, save, NOW, (PLAY, form)) as port:
                verify_page(request(port, LOG), plan)
                check("learned", words(save)[249], 1)
                check("glove count", words(save)[285], int(i == 12))


def rooms(binary, assets):
    # A real journey yields two medium sites. Start with a higher Melee
    # level for the two clears without changing either discovered roster.
    with fixture(field(81)) as save:
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, EXPLORE, OFFER))
            raw = before_history(save.read_bytes())
    before = patch(raw, {5:125, 7:103, 9:53, 63:1_000_000, 64:0, 66:99})
    with fixture(before) as save:
        form = dict(rev=3, site=3)
        with resume(binary, assets, save, NOW) as port:
            page = ok(request(port, PLAY, form))
            check("clear one", "<h1>Room cleared</h1>" in page and "Spent 200 turns" in page, True)
            x = words(save)
            check("room one", (x[1], x[252], x[253], x[276:279]), (62823, 1, 2, [0, 1, 0]))
            one = before_history(save.read_bytes())
        with resume(binary, assets, save, NOW, (PLAY, form)) as port:
            check("reopen room one", ok(request(port, LOG)), page)
            second = dict(rev=4, site=3)
            result = ok(request(port, PLAY, second))
            check("final", "<h1>Site cleared</h1>" in result and "Spent 150 turns" in result, True)
            y = words(save)
            check("room two", (y[1], y[252], y[276:279]), (62673, 2, [1, 2, 0]))
            check("loot", (y[69]-x[69], y[50]-x[50]), (16, 1))
        with resume(binary, assets, save, NOW, (PLAY, second)) as port:
            reject(port, save, PLAY, dict(rev=5, site=3), 404, "NOT_FOUND")
            check("chest replay", ok(request(port, LOG)), result)
            ok(request(port, DROP, dict(rev=5, site=4)))
            check("no extra charge", words(save)[1], 62673)
            check("no remaining site", "No sites to visit" in ok(request(port, "/sites")), True)
            check("historical discoveries", "Site #3" in ok(request(port, "/journey")), True)
            ok(request(port, "/play/fight", dict(rev=6, mob=1)))
            ok(request(port, EXPLORE, dict(rev=7, turns=100, tier=1)))
        with preserved(save), resume(binary, assets, save, NOW) as port:
            check("later activity retained room", "16 × Spider Silk" in ok(request(port, LOG)), True)
            check("new hunt", "Field Mouse" in ok(request(port, "/encounter")), True)
            check("old site id never reused", "site-3\"" not in ok(request(port, "/sites")), True)
    return one


def decay(binary, assets, start):
    with fixture(start) as save:
        for offset, price in [(TICK-1, 100), (TICK, 50)]:
            with preserved(save), resume(binary, assets, save, NOW + offset) as port:
                check("decayed preview", f"site #22 for {price} turns" in ok(request(port, "/sites")), True)
        at = NOW + 2 * TICK
        with resume(binary, assets, save, at) as port:
            with preserved(save):
                check("expired options", 'action="/play/room"' in ok(request(port, "/sites")), False)
                reject(port, save, PLAY, dict(rev=37, site=22), 410, "SITE_DECAYED")
            ok(request(port, DROP, dict(rev=37, site=22)))
            check("expired removal", (words(save)[1], words(save)[249:251]), (64000, [0, 0]))
        with preserved(save), resume(binary, assets, save, at + 1) as port:
            check("no fake fight", "No room battles yet" in ok(request(port, LOG)), True)
            reject(port, save, DROP, dict(rev=38, site=22), 404, "NOT_FOUND")


def lethal_tick(binary, assets):
    # The first ordinary spider decayed. Its elite sibling dies on the same
    # round as its venom reduces the player to zero. The original service
    # keeps the victory and records no cooldown or recovery charge.
    s = initial()
    s.update(hp=17, stamina=10, mana=0, seed=0, discovered_at=NOW - TICK - 60_000,
             melee=dict(xp=90_000, window=0, reset_at=NOW, points=29))
    s["goods"][2] = 1
    j = s["journey"]
    j["sites"] = [dict(id=i, at=NOW - TICK, family=1, size=0, count=2,
                       slots=[4, 0, 0, 1, 4, 1, 0, 1]) for i in (3, 4)]
    j["summary"]["at"] = NOW - TICK
    j.update(events=[[12, 2, 3, 1, 0, 2, 0, 0], [42, 2, 4, 1, 0, 2, 0, 0]], next_id=5)
    form = dict(rev=37, site=4)
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            result = request(port, PLAY, form)
            page = ok(result)
            check("last venom", "Site cleared" in page and "poison took your last HP" in page, True)
            x = words(save)
            check("win at zero", (x[0], x[1], x[5], x[6], x[11], x[63]), (38, 63950, 0, NOW, 0, 90010))
            check("rewards", x[276:282], [1, 1, 1, 0, 10, 3])
            raw = before_history(save.read_bytes())
        with preserved(save), resume(binary, assets, save, NOW, (PLAY, form)) as port:
            check("zero replay", request(port, LOG), result)
            for path, controls, reason in [
                (PLAY, dict(site=3), "NO_HP"), ("/play/fight", dict(mob=1), "NO_HP"),
                (EXPLORE, dict(turns=100, tier=1), "NO_HP"),
                ("/play/travel", dict(destination=0), "IS_RECOVERING"),
                ("/play/recover", {}, "NOT_RECOVERING"),
            ]:
                reject(port, save, path, dict(rev=38, **controls), 400, reason)
            for path, action in [("/", "travel"), ("/sites", "room"), ("/hunt", "fight"), ("/explore", "explore")]:
                check("locked " + action, f'action="/play/{action}"' in ok(request(port, path)), False)
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, "/play/rest", dict(rev=38, pool=0, turns=1)))
            check("paid rest", (words(save)[1], words(save)[5]), (63949, 3))
        with preserved(save), resume(binary, assets, save, NOW) as port:
            check("reopened after rest", 'action="/play/room"' in ok(request(port, "/sites")), True)
    with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
        ok(request(port, "/play/use", dict(rev=38, item=2)))
        check("potion from zero", words(save)[5], 50)
    with fixture(raw) as save:
        with preserved(save), resume(binary, assets, save, NOW + 1666) as port:
            reject(port, save, PLAY, dict(rev=38, site=3), 400, "NO_HP")
        with resume(binary, assets, save, NOW + 1667) as port:
            check("passive point", 'action="/play/room"' in ok(request(port, "/sites")), True)
            ok(request(port, "/play/travel", dict(rev=38, destination=0)))
            check("travel after passive heal", (words(save)[5], words(save)[17]), (0, 0))
        with preserved(save), resume(binary, assets, save, NOW + 1667) as port:
            ok(request(port, "/"))
    # Neither a changed HP clock nor a different winning battle is evidence
    # for the zero outside recovery.
    with fixture(patch(raw, {6:NOW - 1})) as save:
        refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    with fixture(patch(schedule()[1][0].save, {5:0})) as save:
        refused_start(binary, assets, save, NOW, "INVALID_SAVE")


def crowded():
    s = initial()
    j = s["journey"]
    j["sites"].clear()
    # Each untouched site has the two original slots and no combat state.
    for i in range(3, 1900):
        row = dict(id=i, at=NOW, family=0, size=0, count=2, slots=[1,0,0,1] * 2)
        j["sites"].append(row)
    def candidate(n):
        state = dict(s, journey=dict(j, next_id=3+n, sites=j["sites"][:n],
                                     events=[[42, 2, 2+n, 0, 0, 2, 0, 0]]))
        return encode(state)
    low, high = 1, len(j["sites"])
    while low < high:
        mid = (low + high + 1) // 2
        if len(candidate(mid)) <= LIMIT: low = mid
        else: high = mid-1
    return candidate(low), low+2


def free_space(binary, assets):
    start, site = crowded()
    check("nearly full", 0 <= LIMIT - len(start) < 50, True)
    with fixture(start) as save:
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, PLAY, dict(rev=37, site=site), 400, "CAMPAIGN_LIMIT")
            ok(request(port, DROP, dict(rev=37, site=site)))
            after = save.read_bytes()
            check("abandon frees space", len(after) < len(start), True)
        with preserved(save), resume(binary, assets, save, NOW) as port:
            reject(port, save, DROP, dict(rev=37, site=site), 409, "STALE_FORM")
    return dict(sites=site-2, before=len(start), after=len(after))


def damaged(binary, assets, first, one):
    cases = [first[:-1], first.rsplit(b" ", 1)[0] + b"\n", first.replace(b"PR6", b"PR5")]
    for index, bad in [
        (249, 16), (249, 1), (250, 0), (251, 0), (251, 23), (252, 2), (253, 0),
        (254, 126), (255, 203), (256, 54), (257, 0), (258, 2**32), (259, 2**31),
        (260, 0), (260, 6), (261, 11), (262, 11), (263, 2), (264, 8), (267, 1),
        (276, 0), (277, 0), (278, 5), (279, 16), (280, 9), (281, 1),
    ]:
        cases.append(patch(first, {index:bad}))
    # PR6 room one on the seven-member site. Validate the sparse status.
    x = list(map(int, one.split()[1:]))
    i = 306 + x[305]*5
    num = x[i]
    i += 1
    for _ in range(num):
        i += 5 + x[i+4] * 4
    check("one changed site", x[i:i+5], [1, 3, 15, 0, 1])
    for pos, value in [(i, 2**32-1), (i+1, 17), (i+2, 2), (i+2, 127),
                       (i+3, 1), (i+4, 0), (i+4, 2)]:
        cases.append(patch(one, {pos:value}))
    for raw in cases:
        with fixture(raw) as save:
            refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    with fixture(patch(first, {250:NOW+1})) as save:
        refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
    # A missing change count makes the next site ID the report timestamp,
    # which lies outside the valid range for a campaign clock.
    with fixture(patch(one, {i:0})) as save:
        refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
    return len(cases) + 2


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: site_restart.py BINARY ASSET_DIR")
    binary, assets = (Path(v).resolve() for v in sys.argv[1:])
    initial_bytes, cycles, _ = schedule()
    duplicate(binary, assets, initial_bytes, cycles[0])
    unread_chest(binary, assets, cycles)
    one = rooms(binary, assets)
    decay(binary, assets, initial_bytes)
    lethal_tick(binary, assets)
    space = free_space(binary, assets)
    rejected = damaged(binary, assets, cycles[0].save, one) + 2
    print(canonical({"passed": ["duplicate", "unread_recipe", "unread_gear", "two_rooms",
                                "independent_logs", "incremental_decay", "abandon",
                                "near_capacity", "lethal_tick", "passive_heal", "invalid_saves"], "space": space, "rejected": rejected}))
