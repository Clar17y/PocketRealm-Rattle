"""Restart and adversity cases on private, fixed-clock map campaigns."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
import sys
from threading import Barrier
from time import monotonic, sleep

from compare import ROOT, canonical, check, request
from hunt_compare import before_history
from gear_compare import encode
from gear_restart import dressed, supplies
from hunt_restart import patch
from lifecycle import NOW, fixture, frame, ok, preserved, refused_start, reject
from pack_restart import packed, storage
from upgrade import resume
from world_compare import BASE, TRACKS, prefix

sys.path.insert(0, str(ROOT))

TRAVEL = "/play/travel"
EXPLORE = "/play/explore"
GATHER = "/play/gather-world"
FIGHT = "/play/fight"
LIMITS = (45000, 45000, 60000, 60000, 60000, 80000, 80000, 100000)
PREVIOUS = (1, 1, 2, 3, 2, 7, 7, 8)


def veteran(armed=True, seed=1035):
    s = dressed() if armed else supplies()
    s["journey"].update(progress=30000, exits=3)
    s["journey"]["summary"].update(before=29900, prior_exits=3, tier=4)
    s["seed"] = seed
    for record in s["skills"]:
        record.update(xp=1000000, window=0, points=99)
    return s


def fields(save):
    raw = before_history(save.read_bytes())
    check("map saved", raw[:4], b"PR9 ")
    head, rest = raw[4:].split(b" PR", 1)
    return list(map(int, head.split())), list(map(int, rest.rsplit(b" PR", 1)[-1].split()[1:]))


def state(save, pos, rev, turns):
    w, x = fields(save)
    check("position", w[:4], pos)
    check("bank and revision", x[:2], [rev, turns])
    return w, x


def goods(w):
    return {BASE+w[k]:w[k+1:k+3] for k in range(15, 15+w[14]*3, 3)}


def submit(port, path, rev, **args):
    page = ok(request(port, path, dict(rev=rev, **args)))
    check("revision on " + path, f"<span>Save {rev+1}</span>" in page, True)
    return page


def report(page):
    # Action links reflect current location and availability. Keep all
    # historical text, including the original amounts, rounds and loot.
    main = page.split("<aside",1)[0]
    main = re.sub(r'<div class="continue">.*?</div>', "", main, flags=re.S)
    return re.sub(r' · <a href="/(?:#spot-|sites#site-)\d+">View (?:spot|site)</a>', "", main)


def migration(binary, assets):
    # A free return must neither repeat the first ambush nor refill a node.
    s = veteran()
    raw = packed(s, stacks=[(9, 1, 3)])
    form = dict(rev=37, destination=2)
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                ok(request(port, "/map"))
                reject(port, save, TRAVEL, dict(rev=37, destination=7), 400, "ZONE_NOT_DISCOVERED")
            frame(port, TRAVEL, form, abandon=True)
            deadline = monotonic() + 3
            while save.read_bytes() == raw:
                if monotonic() > deadline:
                    raise TimeoutError("missing paid trip after client exit")
                sleep(.01)
            w, x = state(save, [2,1,0,15], 38, 63950)
            check("PR8 retained", b" PR8 " in save.read_bytes(), True)
            check("two ambushes", (x[5], w[-1]), (90, 0))
            first = ok(request(port, "/travel-log"))
            check("place of arrival", "<small>Deep Forest · Travel log</small>" in first, True)
        with resume(binary, assets, save, NOW, (TRAVEL, form)) as port:
            check("paid log after lost reply", ok(request(port, "/travel-log")), first)
            reject(port, save, "/play/room", dict(rev=38, site=22), 400, "WRONG_ZONE")
            reject(port, save, "/play/gather", dict(rev=38, node=0, turns=30), 400, "WRONG_ZONE")
            reject(port, save, FIGHT, dict(rev=38, mob=1), 400, "INVALID_MOB")
            submit(port, EXPLORE, 38, tier=1, turns=2500)
            w, x = state(save, [2,1,0,15], 39, 61450)
            check("new zone track", (w[4], w[12], x[5]), (2500, 10, 49))
            check("legacy starter capacity", x[24:30], [80,0]*3)
            journal = ok(request(port, "/journey"))
            submit(port, GATHER, 39, node=6, turns=30)
            w, x = state(save, [2,1,0,15], 40, 61420)
            check("tin ore and XP", (goods(w)[BASE][0], x[30]), (10, 1_000_006))
            submit(port, FIGHT, 40, mob=11)
            battle = ok(request(port, "/encounter"))
            check("later encounter", "Young Wolf" in battle, True)
            submit(port, TRAVEL, 41, destination=1)
            w, x = state(save, [1,2,0,15], 42, 61370)
            check("track unchanged", w[4], 2500)
            reject(port, save, GATHER, dict(rev=42, node=6, turns=30), 400, "WRONG_ZONE")
            reject(port, save, "/play/abandon-world", dict(rev=42, site=3), 400, "WRONG_ZONE")
        with resume(binary, assets, save, NOW+1) as port:
            # Only the reports are immutable. The sidebar tracks current time and location.
            for path, old in (("/journey", journal), ("/encounter", battle)):
                page = ok(request(port, path))
                check("retained " + path, report(page), report(old))
            prev = fields(save)[1][20]
            submit(port, TRAVEL, 42, destination=2)
            w, x = state(save, [2,1,0,15], 43, 61370)
            check("second free return", x[20], prev)
            submit(port, "/play/abandon-world", 43, site=3)
            reject(port, save, "/play/abandon-world", dict(rev=44, site=3), 404, "NOT_FOUND")
            submit(port, "/play/unequip", 44, slot=4)
        with resume(binary, assets, save, NOW+2) as port:
            check("replay after removing mace", "Young Wolf" in ok(request(port, "/encounter")), True)
            state(save, [2,1,0,15], 45, 61370)


def first_exit(binary, assets):
    # Only completion may supply these missing exits at settlement. This
    # starts as plain PR5, without any new-format or equipment record.
    s = veteran(False)
    j = s["journey"]
    j.update(progress=29900, exits=0)
    j["summary"].update(before=29800, prior_exits=0)
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, TRAVEL, dict(rev=37, destination=2), 400, "ZONE_NOT_DISCOVERED")
            submit(port, EXPLORE, 37, tier=4, turns=100)
            check("no eager PR9", before_history(save.read_bytes())[:3], b"PR5")
            submit(port, TRAVEL, 38, destination=3)
            state(save, [3,1,0,15], 39, 63850)
        with preserved(save), resume(binary, assets, save, NOW+1) as port:
            check("starter unlock survived", "Cave Entrance" in ok(request(port, "/map")), True)


def thornwall(binary, assets):
    s = veteran(False, 123)
    # Only the first arrival unlocks both new routes, even at zero progress.
    raw = prefix(6, 2, 0, 255) + encode(s)
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, TRAVEL, 37, destination=7)
            state(save, [7,6,7,1023], 38, 63750)
            submit(port, TRAVEL, 38, destination=8)
            state(save, [8,7,7,1023], 39, 63350)
        with resume(binary, assets, save, NOW+1) as port:
            reject(port, save, TRAVEL, dict(rev=39, destination=10), 400, "ZONE_NOT_DISCOVERED")
            submit(port, TRAVEL, 39, destination=7)
            state(save, [7,8,7,1023], 40, 63350)
    s.update(hp=1, stamina=0, seed=0)
    with fixture(prefix(8,7,7,2047) + encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            page = submit(port, TRAVEL, 37, destination=10)
            check("remaining fare", "385 turns refunded" in page, True)
            _, x = state(save, [7,11,7,2047], 38, 63985)
            check("knockout", (x[5], x[11]), (0, 125))
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, TRAVEL, dict(rev=38, destination=8), 400, "IS_RECOVERING")
            submit(port, "/play/recover", 38)
            submit(port, TRAVEL, 39, destination=8)
            state(save, [8,7,7,2047], 40, 63460)


def returning(binary, assets):
    s = veteran(False, 2)
    s.update(hp=1)
    with fixture(prefix(8,7,7,2047) + encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            submit(port, FIGHT, 37, mob=75)
            w, _ = state(save, [7,11,7,2047], 38, 63950)
            check("injured opponent", w[15:21], [1,75,32,45,NOW,1])
            replay = ok(request(port, "/encounter"))
        with resume(binary, assets, save, NOW) as port:
            check("interrupted fight", ok(request(port, "/encounter")), replay)
            submit(port, "/play/recover", 38)
            submit(port, "/play/rest", 39, pool=0, turns=50)
            submit(port, TRAVEL, 40, destination=8)
            submit(port, FIGHT, 41, mob=75)
        with preserved(save), resume(binary, assets, save, NOW+1) as port:
            ok(request(port, "/encounter"))
            check("recovered session", fields(save)[1][0], 42)


def inventory(binary, assets):
    s = veteran()
    s.update(zone=0, previous=1)
    # The last two keys are pristine equipment. Each copy occupies a slot.
    unclaimed = [(1,NOW,[(BASE+76,2),(BASE+88,1),(BASE+88,1)])]
    raw = prefix(7,6,7,2047,goods=[[0,6,3],[88,2,1],[247,0,2]]) + packed(
        s, next_id=2, sessions=unclaimed)
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 4, sessions=[1])
            submit(port, "/play/sell-world", 37, item=BASE, quantity=2)
            w, x = state(save, [7,6,7,2047], 38, 64000)
            check("sold only carried tin", (x[21], goods(w)[BASE]), (123, [4,3]))
            submit(port, "/play/deposit", 38, item=BASE, quantity=2)
            submit(port, "/play/withdraw", 39, item=BASE+247, quantity=1)
            storage(port, save, 5, sessions=[1])
            form = [("rev",40),("session",1),("pick",2),("pick",2),("pick",1),("pick",0)]
            ok(request(port, "/play/claim", form))
            storage(port, save, 8)
            reject(port, save, "/play/claim", form, 409, "STALE_FORM")
        with resume(binary, assets, save, NOW+1) as port:
            w, _ = state(save, [7,6,7,2047], 41, 64000)
            check("three distinct new entries", goods(w), {
                BASE:[2,5], BASE+76:[2,0], BASE+88:[4,1], BASE+247:[1,1]})
            submit(port, "/play/discard", 41, item=BASE+88, quantity=1, stash=0)
            submit(port, "/play/withdraw", 42, item=BASE, quantity=5)
            submit(port, "/play/sell-world", 43, item=BASE+76, quantity=2)
            storage(port, save, 6)
            w, x = state(save, [7,6,7,2047], 44, 64000)
            check("sale, transfer and removal", (x[21], goods(w)),
                  (127,{BASE:[7,0],BASE+88:[3,1],BASE+247:[1,1]}))


def simultaneous(binary, assets):
    s = veteran()
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            barrier = Barrier(2)
            def travel(target):
                barrier.wait(timeout=3)
                return request(port, TRAVEL, dict(rev=37, destination=target))
            with ThreadPoolExecutor(max_workers=2) as executor:
                both = list(executor.map(travel, (2,3)))
            check("one ticket", sorted(code for code, _ in both), [200,409])
            destination = 2 if both[0][0] == 200 else 3
            state(save, [destination,1,0,15], 38, 63950)
        with resume(binary, assets, save, NOW) as port:
            reject(port, save, TRAVEL, dict(rev=37, destination=5-destination), 409, "STALE_FORM")
            submit(port, TRAVEL, 38, destination=1)
            state(save, [1,destination,0,15], 39, 63950)


def sweep(binary, assets):
    # Combine every remote tier with untouched or equipped gear, available
    # capacity or a full bag, and the same reproducible set of departure seeds.
    counts = Counter()
    digest = sha256()
    for tier in range(1,5):
        tracks = [size*(tier-1)//4 for size in LIMITS]
        for i in range(14):
            for zone, previous in zip(TRACKS, PREVIOUS):
                seed = ((i + 33*zone + 14*tier) * 2654435761) % 2**32
                s = veteran(i%3 != 0, seed)
                if i%2:
                    s["journey"]["gear"][0] += 23 if i%3 else 19
                raw = prefix(zone, previous, 7 if zone > 7 else 0, 2047, progress=tracks) + encode(s)
                with fixture(raw) as save:
                    with resume(binary, assets, save, NOW) as port:
                        submit(port, EXPLORE, 37, tier=tier, turns=2500)
                        before = report(ok(request(port, "/journey")))
                    data = before_history(save.read_bytes())
                    w, x = fields(save)
                    check("sweep revision", x[0], 38)
                    counts["total"] += 1
                    counts["pending"] += int(b" PR8 " in data)
                    counts["aborted"] += int(x[1] != 61500 or x[11] > 0)
                    counts["knockouts"] += int(x[11] > 0)
                    counts["new_goods"] += int(w[14] > 0)
                    counts["largest"] = max(counts["largest"], len(data))
                    digest.update(data)
                    with preserved(save), resume(binary, assets, save, NOW+1) as port:
                        check("reopened report", report(ok(request(port, "/journey"))), before)
                        ok(request(port, "/storage"))
                        ok(request(port, "/sites"))
    check("sweep", counts["total"], 448)
    return dict(counts, saves_sha256=digest.hexdigest())


def invalid(binary, assets):
    old = encode(veteran())
    empty = prefix(2, 1, 0, 15)
    raw = empty + old
    with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
        ok(request(port, "/map"))
    broken = [raw[:-1], raw+b"0", b"PR9 " + raw, raw.replace(b"PR9 2 ", b"PR9 02 "),
              raw.replace(b"PR9 2 ", b"PR9  2 "), raw.replace(b"PR7", b"PR1")]
    for i, n in [(0,11),(0,2**32-1),(1,2),(1,11),(1,9),(2,1),(2,7),(3,7),(3,11),
                 (3,15+256),(3,2**32-1),(4,45001),(6,500),(11,1),(12,2),(12,7),
                 (13,1),(13,2),(13,4),(14,2**32-1),(15,2**32-1),(16,2**32-1),
                 (17,2**32-1),(18,1),(19,1),(20,1)]:
        broken.append(patch(raw, {i:n}))
    for rows in [[[248,1,0]],[[1,0,0]],[[0,1,0],[0,1,0]],[[1,2,0],[0,1,0]],
                 [[0,1_000_001,0]],[[88,0,1_000_001]]]:
        broken.append(prefix(2,1,0,15,goods=rows) + old)
    for row in [[3,0,0,0,1],[11,7,7,NOW,1],[11,0,1,0,1],[11,0,0,0,2048],
                [11,0,0,0,0],[11,0,0,0,2],[107,0,0,0,1]]:
        broken.append(prefix(2,1,0,15,entries=[row+[1]+[0]*10]) + old)
    raw = prefix(2,1,0,15,entries=[[11,1,2,NOW+1,1]+[0]*11]) + old
    with fixture(raw) as save:
        refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
    for i, data in enumerate(broken):
        with fixture(data) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(f"bad PR9 record {i}: {exc}") from exc
    return len(broken)


def artwork(binary, assets):
    # Compare every visible WebP with the pinned staging output.
    from realm.assets import ALL_IMAGES, IMAGES
    files = sorted(assets.glob("*.webp"))
    check("all staged keys", {p.stem for p in files}, set(ALL_IMAGES))
    with fixture(encode(veteran())) as save, resume(binary, assets, save, NOW) as port:
        with preserved(save):
            for file in files:
                status, body = request(port, "/" + file.name)
                check("served " + file.name, status, 200)
                check("image digest", sha256(body).digest(), sha256(file.read_bytes()).digest())
            for path in ("/LICENSE", "/town.webp.webp", "/unknown.webp", "/Town.webp", "/deep_forest.jpg"):
                check(path, request(port, path)[0], 404)
    # Keep the recorded map count stable while exercising the new catalog too.
    return len(IMAGES)


def run(binary, assets):
    cases = (migration, first_exit, thornwall, returning, inventory, simultaneous)
    for case in cases:
        case(binary, assets)
    return dict(passed=[f.__name__ for f in cases], rejected=invalid(binary, assets),
                images=artwork(binary, assets), sweep=sweep(binary, assets))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: world_restart.py BINARY ASSET_DIR")
    print(canonical(run(*(Path(s).resolve() for s in sys.argv[1:]))))
