"""Salvage and inventory over loopback HTTP in disposable fixed-clock games."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
import sys
from threading import Barrier

from artisan_restart import PIN, town, world
from arrival_restart import Page
from boss_restart import RESUME, root
from boss_stress import Aim, attempt, dying
from compare import canonical, check, request
from controlled import controlled
import friend_restart as party
from friend_restart import NAMES, expect, guard, require
from gear_compare import encode
from gear_restart import dressed, hp
from lifecycle import NOW, fixture, ok, preserved, refused_start, reject
from outfit_restart import key
import rotations_restart as rotations
import season_restart as seasons
import siteplay_restart as rooms
from upgrade import resume
from vex_restart import Member, Piece, split
from world_restart import goods, veteran

SINGLE = "/play/salvage"
BATCH = SINGLE + "-batch"
GEAR = key(29)
STASH = GEAR + 2000
HEALTH, GREATER = 100000057, 100000058


def head(save, orders, pieces, fights=0):
    fields = save.read_bytes().split()
    at = fields.index(b"PR51")
    require(list(map(int, fields[at+1:at+4])) == [orders, pieces, fights], "history counters")
    require(all(int(word[2:]) > 51 for word in fields[:at] if word.startswith(b"PR")), "wrapper order")
    return fields[at:]


def selection(rev, *items):
    return [("rev", rev), *(("item", k) for k in items)]


def returns(save, carried, stored):
    """Recipe 183 takes three, five and two units. Round each piece separately."""
    parts = split(save.read_bytes())
    stacks = goods(parts["PR9"])
    check("pieces left", stacks[GEAR], [3-carried, 2-stored])
    check("five per recipe", stacks[100000042], [3*carried, 3*stored])
    # The two processed materials are in PR18. The stash was filled first.
    check("three and two per recipe", parts["PR18"],
          [0, 2, 100000251, carried, stored, 0, 100000271, carried, stored, 0, 0])
    check("turns charged once", parts["PR5"][1], 64000 - 50*(carried + stored))


def solo(app, digest):
    s = town()
    s.update(hp=1, turns=64000)
    raw = world(s, [(57, 1, 0), (58, 0, 1), (GEAR-100000000, 3, 2)])
    rev = s["rev"]
    with fixture(raw) as save:
        with resume(*app, save, NOW) as port:
            with preserved(save):
                old = ok(request(port, "/salvage/all"))
                controls = Page(old).named["salvage-0"]
                selected = [(c["name"], int(c["value"])) for c in controls if c["name"] == "rev" or "checked" in c]
                require([c["name"] for c in controls[:2]] == ["rev", "terms"], "salvage price")
                require(selected == selection(rev, GEAR, GEAR, GEAR, STASH, STASH), "revision before three carried and two stored")
                require("Compared with equipped gear" in ok(request(port, "/equipment")), "preview before equip")
                require("No fights yet" in ok(request(port, "/fights")), "empty list")
                require("Restores 400 HP" in ok(request(port, "/storage/G")), "stash filter")
                require("Restores 400 HP" not in ok(request(port, "/storage/Z")), "hidden stash row")
            reject(port, save, SINGLE, dict(rev=rev, item=0), 404, "NOT_FOUND")
            reject(port, save, BATCH, selection(rev, *([GEAR]*51)), 400, "INVALID_FORM")
            reject(port, save, BATCH, selection(rev, 0, HEALTH), 400, "NO_SALVAGEABLE_ITEMS")
            form = dict(rev=rev, item=STASH)
            ok(request(port, SINGLE, form))
            head(save, 1, 1)
            returns(save, 0, 1)
            reject(port, save, SINGLE, form, 409, "STALE_FORM")
            mixed = selection(rev+1, GEAR, STASH, STASH, GEAR, HEALTH, 0)
            page = ok(request(port, BATCH, mixed))
            require("Salvaged 3 items" in page and "Spent 150 turns" in page, "mixed order")
            head(save, 2, 4)
            returns(save, 2, 2)
            reject(port, save, BATCH, mixed, 409, "STALE_FORM")
            require("Recent Activity" in ok(request(port, "/")), "recent activity")
        with resume(*app, save, NOW) as port:
            with preserved(save):
                require("Recent Activity" not in ok(request(port, "/")), "session ended")
                require("All 1 together" in ok(request(port, "/salvage")), "one item left")
                returns(save, 2, 2)
            ok(request(port, "/play/drink-stored", dict(rev=rev+2, item=GREATER)))
            require(hp(port)[0] == hp(port)[1], "healing clipped to maximum")
            reject(port, save, "/play/drink", dict(rev=rev+3, item=HEALTH), 400, "FULL_HP")
            sale = selection(rev+3, HEALTH, HEALTH, GEAR)
            with preserved(save):
                rows = Page(ok(request(port, "/inventory"))).named["sale-0"]
                require([c["name"] for c in rows[:2]] == ["rev", "terms"] and {HEALTH, GEAR} <= {int(c["value"]) for c in rows[2:]}, "sale selection")
            require("Stacks and pieces sold · 2 · +" in ok(request(port, "/play/sell-batch", sale)), "whole stack and one piece")
            reject(port, save, "/play/sell-batch", sale, 409, "STALE_FORM")
            head(save, 2, 4)
            stacks = goods(split(save.read_bytes())["PR9"])
            require(not {GEAR, HEALTH, GREATER}.intersection(stacks), "sold pieces and used potions are gone")
        with preserved(save), resume(*app, save, NOW) as port:
            require("no spare item" in ok(request(port, "/salvage")), "sale persisted")
        saved = save.read_bytes()
        digest.update(saved)
    for bad in [b"PR51 0 4 0 ", b"PR51 2 101 0 ", b"PR51 2 4 101 ", b"PR51 2 4 1 "]:
        with fixture(saved.replace(b"PR51 2 4 0 ", bad, 1)) as save:
            refused_start(*app, save, NOW, "INVALID_SAVE")
    # A template with a long condition leaves at most one byte for the new record.
    row = rotations.record(1, "Long", rotations.slot(2, 3, effect="x", then=1))
    with fixture(seasons.filled(rotations.library(2, 1, row) + raw)) as save:
        with resume(*app, save, NOW) as port:
            reject(port, save, SINGLE, dict(rev=rev, item=GEAR), 400, "CAMPAIGN_LIMIT")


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
                check("source", int(head(save, 0, 0, 1)[5]), source)
            with preserved(save), resume(*app, save, NOW) as port:
                require('class="fight"' in ok(request(port, "/fights")), "history after restart")
                if source == 1:
                    require("PocketRealm Combat Log" in ok(request(port, "/encounter")), "copy text")
            digest.update(save.read_bytes())
    with fixture(encode(veteran())) as save:
        with resume(*app, save, NOW) as port:
            ok(request(port, "/play/travel", dict(rev=37, destination=2)))
            head(save, 0, 0, 2)
        with preserved(save), resume(*app, save, NOW) as port:
            for source, count in [("travel", 2), ("exploring", 0)]:
                html = ok(request(port, f"/fights/all/{source}/2/all/xp/1"))
                check("road fights in the original zone", html.count('class="fight"'), count)
        digest.update(save.read_bytes())
    with fixture(rooms.ROOT) as save:
        player = rooms.Player(*app, save, rooms.NAME)
        with player.serve():
            rooms.create(player, 0)
            rooms.enter(player)
            rev = player.form(player.get("/site-fight"), rooms.ROUND)["rev"]
            for action in (SINGLE, BATCH):
                player.refuse(action, dict(player=rooms.NAME, rev=rev, item=GEAR), 400, "ENCOUNTER_SITE_LOCKED")
            require(b"PR51 " not in player.file.read_bytes(), "no entry before settlement")
        rooms.fight(player)
        fields = head(player.file, 0, 0, 1)
        require(fields[5] == b"4" and fields[13] == b"1", "manual room")
        digest.update(player.file.read_bytes())


def supplied(name):
    piece = Piece(GEAR, 29, 100, 10000, copies=2)
    return Member(name, zone=0, pieces=(piece,)).encode()


def season(app, digest):
    with seasons.root(seasons.Story(app).state) as save:
        for step in [("create", "Frost", "2023-11-14", "2023-12-14T18:00"), ("prepare", 1), ("activate", 1)]:
            require(seasons.run(app, save, NOW, *step)[0] == 0, "season start")
        # The season folder sits beside the enrolled accounts. The ordinary
        # party snapshot accepts only files, so use the season driver's roster.
        with party.server(app, save, RESUME, known=NAMES) as live:
            seasons.Seat(live, NAMES[0]).turn("season-join", rev=1, name="Moss")
        # Give only this seasonal character two pieces before restarting.
        member = seasons.MEMBERS[0]
        away = save.parent / seasons.inside(1, member)
        away.write_bytes(supplied("Moss"))
        with preserved(save.with_name(member)):
            with party.server(app, save, RESUME, known=NAMES) as live:
                seat = seasons.Seat(live, NAMES[0])
                require(seat.name == "Moss", "seasonal character")
                seat.act("salvage-batch", rev=100, item=GEAR)
                head(away, 1, 1)
                require("Recent Activity" in seat.get("/"), "seasonal receipt")
                require("Recent Activity" not in seasons.Seat(live, NAMES[1]).get("/"), "separate history")
            require(seasons.run(app, save, NOW, "end", 1)[0] == 0, "season ended")
            with party.server(app, save, RESUME, known=NAMES) as live, seasons.guard(save):
                seat = seasons.Seat(live, NAMES[0])
                for action in ("salvage", "salvage-batch"):
                    seat.act(action, 403, "SEASON_ENDED", rev=101, item=GEAR)
            digest.update(away.read_bytes())


def trophies(app, digest, files):
    # Two Alpha Pelt Chests from sites, with no boss wins, pay for one shield.
    stock = key(34)
    gear = Piece(stock, 34, 120, 12000, copies=2)
    player = Member(NAMES[0], zone=0, gold=750, pieces=(gear,))
    with root(files | {"member-P01.save": player.encode()}) as save:
        member = save.with_name("member-P01.save")
        with party.server(app, save, RESUME) as live:
            c = live.login(NAMES[0], 100)
            form = list(c.fields(100).items()) + [("item", stock)] * 2
            expect(c.request(BATCH, form), 200)
            require(head(member, 1, 2)[4:7] == [b"T", b"4", b"0"], "four fangs from two pieces")
        with party.server(app, save, RESUME) as live:
            c = live.login(NAMES[0], 101)
            expect(c.request("/play/trade", c.fields(101, offer=0, item=0)), 200)
        with party.server(app, save, RESUME) as live, guard(save):
            c = live.login(NAMES[0], 102)
            expect(c.request("/play/trade", c.fields(101, offer=0, item=0)), 409, "STALE_FORM")
            require(head(member, 1, 2)[4:7] == [b"T", b"4", b"0"], "spent fangs stay accounted for")
            digest.update(member.read_bytes())


def group(app, digest):
    files = {"realm.save": party.world()}
    for i, name in enumerate(NAMES, 1):
        files[f"member-P{i:02}.save"] = supplied(name)
    trophies(app, digest, files)
    path = lambda save, i: save.with_name(f"member-P{i:02}.save")
    fields = dict(rev=100, item=GEAR)
    with root(files) as save:
        with party.server(app, save, RESUME) as live:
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
            require("Recent Activity" not in expect(live.login(NAMES[2], 100).request("/"), 200).decode(),
                    "the third member sees no one else's activity")
            require(path(save, 3).read_bytes() == files["member-P03.save"], "third member untouched")
    # The only write is a compare-and-replace. Interrupt it before, between
    # the temporary write and replacement, and after the replacement.
    aim = Aim(Random(51))

    def trial(binary, hand=None):
        with root(files) as save:
            with party.server((binary, app[1]), save, RESUME) as live:
                c = live.login(NAMES[0], 100)
                with hand.replacing(live.proc, 0) if hand else dying(live.proc, aim.delay()):
                    reply = attempt(c, fields, path=SINGLE)
            actual = path(save, 1).read_bytes()
            done = actual == expected
            require(done or actual == files["member-P01.save"], "atomic replacement")
            require(done or not reply, "an acknowledged order must survive")
            pending = list(save.parent.glob(".realm.save.tmp.*"))
            require(len(pending) <= (not done), "at most one unfinished replacement")
            if hand:
                require(pending and pending[0].read_bytes() == expected, "complete salvage ready to replace the save")
            aim.saw("after" if done else "between" if pending else "before")
            with party.server(app, save, RESUME) as live:
                c = live.login(NAMES[0], 100 + done)
                expect(c.request(SINGLE, c.fields(**fields)), *((409, "STALE_FORM") if done else (200,)))
                with guard(save):
                    expect(c.request(SINGLE, c.fields(**fields)), 409, "STALE_FORM")
                require(path(save, 1).read_bytes() == expected, "same decision after retry")
            require(not list(save.parent.glob(".realm.save.tmp.*")), "restart removed the unfinished save")

    # A timer can miss the short interval between the write and the rename.
    with controlled(app[0]) as (command, hand):
        hand.clock(NOW)
        trial(command, hand)
        while aim.missing():
            if aim.seen["before"] and aim.seen["after"]:
                trial(command, hand)
            else:
                trial(app[0])
    return aim.hits


def run(app):
    digest = sha256()
    solo(app, digest)
    battles(app, digest)
    season(app, digest)
    hits = group(app, digest)
    return dict(revision=PIN, http=True, members=3, raced=3, damaged=4,
                interrupted=hits, sources=[1, 2, 3, 4], manual=True, season=True, full=True, trophies=True,
                saves_sha256=digest.hexdigest())


if __name__ == "__main__":
    print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
