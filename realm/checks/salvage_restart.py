"""Salvage and inventory over loopback HTTP in disposable fixed-clock games."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
import sys
from threading import Barrier

from artisan_restart import PIN, town, world
from boss_restart import root
from boss_stress import Aim, attempt, dying
from compare import canonical, check, request
import friend_restart as party
from friend_restart import NAMES, expect, guard, require
from gear_compare import encode
from gear_restart import dressed, hp
from lifecycle import NOW, fixture, ok, preserved, refused_start, reject
from outfit_restart import key
from upgrade import resume
from vex_restart import Member, Piece

SINGLE = "/play/salvage"
BATCH = SINGLE + "-batch"
GEAR = key(29)
STASH = GEAR + 2000
HEALTH, GREATER = 100000057, 100000058


def head(save, orders, pieces, fights=0):
    expected = f"PR51 {orders} {pieces} {fights} ".encode()
    require(save.read_bytes().startswith(expected), "history counters and order")


def selection(rev, *items):
    return [("rev", rev), *(("item", k) for k in items)]


def solo(app, digest):
    s = town()
    s.update(hp=1, turns=64000)
    raw = world(s, [(57, 1, 0), (58, 0, 1), (GEAR-100000000, 3, 2)])
    rev = s["rev"]
    with fixture(raw) as save:
        with resume(*app, save, NOW) as port:
            with preserved(save):
                old = ok(request(port, "/salvage/all"))
                require(old.count(" checked>") == 5, "three carried and two stored")
                require(old.index('name="rev"') < old.index('form="salvage-0"'), "revision before selection")
                require("No fights yet" in ok(request(port, "/fights")), "empty list")
                require("Restores 400 HP" in ok(request(port, "/storage/G")), "stash filter")
                require("Restores 400 HP" not in ok(request(port, "/storage/Z")), "hidden stash row")
            reject(port, save, SINGLE, dict(rev=rev, item=0), 404, "NOT_FOUND")
            reject(port, save, BATCH, selection(rev, *([GEAR]*51)), 400, "INVALID_FORM")
            reject(port, save, BATCH, selection(rev, 0, HEALTH), 400, "NO_SALVAGEABLE_ITEMS")
            form = dict(rev=rev, item=STASH)
            ok(request(port, SINGLE, form))
            head(save, 1, 1)
            reject(port, save, SINGLE, form, 409, "STALE_FORM")
            mixed = selection(rev+1, GEAR, STASH, STASH, GEAR, HEALTH, 0)
            page = ok(request(port, BATCH, mixed))
            require("Salvaged 3 items" in page and "Spent 150 turns" in page, "mixed order")
            head(save, 2, 4)
            reject(port, save, BATCH, mixed, 409, "STALE_FORM")
            require("Recent Activity" in ok(request(port, "/")), "recent activity")
        with resume(*app, save, NOW) as port:
            with preserved(save):
                require("Recent Activity" not in ok(request(port, "/")), "session ended")
                require("All 1 together" in ok(request(port, "/salvage")), "one item left")
            ok(request(port, "/play/drink-stored", dict(rev=rev+2, item=GREATER)))
            require(hp(port)[0] == hp(port)[1], "healing clipped to maximum")
            reject(port, save, "/play/drink", dict(rev=rev+3, item=HEALTH), 400, "FULL_HP")
            sale = selection(rev+3, HEALTH, HEALTH, GEAR)
            require("Sold 2 items" in ok(request(port, "/play/sell-batch", sale)), "whole stack and one piece")
            reject(port, save, "/play/sell-batch", sale, 409, "STALE_FORM")
            head(save, 2, 4)
        with preserved(save), resume(*app, save, NOW) as port:
            require("no spare item" in ok(request(port, "/salvage")), "sale persisted")
        saved = save.read_bytes()
        digest.update(saved)
    for bad in [b"PR51 0 4 0 ", b"PR51 2 101 0 ", b"PR51 2 4 101 ", b"PR51 2 4 1 "]:
        with fixture(saved.replace(b"PR51 2 4 0 ", bad, 1)) as save:
            refused_start(*app, save, NOW, "INVALID_SAVE")


def battles(app, digest):
    with fixture(encode(dressed([[16, 0, 1]]))) as save:
        with resume(*app, save, NOW) as port:
            form = dict(rev=37)
            page = ok(request(port, "/play/repair-all", form))
            require("too worn" in page.lower(), "last durability point")
            reject(port, save, "/play/repair-all", form, 409, "STALE_FORM")
            with preserved(save):
                ok(request(port, "/play/repair-all", dict(rev=38)))
        digest.update(save.read_bytes())
    for action, args, seed, source in [
        ("fight", dict(mob=10), 0, 1),
        ("explore", dict(turns=100, tier=1), 24, 2),
        ("room", dict(site=22), 9, 4),
    ]:
        s = dressed()
        s["seed"] = seed
        with fixture(encode(s)) as save:
            with resume(*app, save, NOW) as port:
                ok(request(port, "/play/"+action, dict(rev=37, **args)))
                head(save, 0, 0, 1)
                check("source", int(save.read_bytes().split()[5]), source)
            with preserved(save), resume(*app, save, NOW) as port:
                require('class="fight"' in ok(request(port, "/fights")), "history after restart")
                if source == 1:
                    require("PocketRealm Combat Log" in ok(request(port, "/encounter")), "copy text")
            digest.update(save.read_bytes())


def group(app, digest):
    files = {"realm.save": party.world()}
    for i, name in enumerate(NAMES, 1):
        piece = Piece(GEAR, 29, 100, 10000, copies=2)
        files[f"member-P{i:02}.save"] = Member(name, zone=0, pieces=(piece,)).encode()
    path = lambda save, i: save.with_name(f"member-P{i:02}.save")
    fields = dict(rev=100, item=GEAR)
    with root(files) as save:
        with party.server(app, save, ("party",)) as live:
            clients = [live.login(name, 100) for name in NAMES[:2]]
            for c in clients:
                c.page(c.request("/salvage/all"))
            gate = Barrier(3, timeout=10)

            def send(c):
                gate.wait()
                return c.request(SINGLE, c.fields(**fields))

            with ThreadPoolExecutor(3) as pool:
                a, b, other = pool.map(send, [clients[0], *clients])
            first, stale = sorted([a, b], key=lambda r: r[0])
            expect(first, 200)
            expect(stale, 409, "STALE_FORM")
            expect(other, 200)
            for i in (1, 2):
                head(path(save, i), 1, 1)
                digest.update(path(save, i).read_bytes())
            expected = path(save, 1).read_bytes()
            require(path(save, 3).read_bytes() == files["member-P03.save"], "third member untouched")
    # The only write is a compare-and-replace. Interrupt it before, between
    # the temporary write and replacement, and after the replacement.
    aim = Aim(Random(51))
    while aim.missing():
        with root(files) as save:
            with party.server(app, save, ("party",)) as live:
                c = live.login(NAMES[0], 100)
                with dying(live.proc, aim.delay()):
                    reply = attempt(c, fields, path=SINGLE)
            actual = path(save, 1).read_bytes()
            done = actual == expected
            require(done or actual == files["member-P01.save"], "atomic replacement")
            require(done or not reply, "an acknowledged order must survive")
            pending = list(save.parent.glob(".realm.save.tmp.*"))
            aim.saw("after" if done else "between" if pending else "before")
            with party.server(app, save, ("party",)) as live:
                c = live.login(NAMES[0], 100 + done)
                expect(c.request(SINGLE, c.fields(**fields)), *((409, "STALE_FORM") if done else (200,)))
                with guard(save):
                    expect(c.request(SINGLE, c.fields(**fields)), 409, "STALE_FORM")
                require(path(save, 1).read_bytes() == expected, "same decision after retry")
    return aim.hits


def run(app):
    digest = sha256()
    solo(app, digest)
    battles(app, digest)
    hits = group(app, digest)
    return dict(revision=PIN, http=True, members=3, raced=3, damaged=4,
                interrupted=hits, sources=[1, 2, 4], saves_sha256=digest.hexdigest())


if __name__ == "__main__":
    print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
