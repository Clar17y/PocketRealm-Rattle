"""World events in private Linux games, alone and in a party.

Run with python3 -B event_restart.py BINARY ASSETS [--game PATH]. The original
scheduler forecasts every record. One party waits on the real clock until its
events begin, which takes five minutes. All other games have a fixed clock.
All campaigns are synthetic. Never print responses, sessions or save bytes.
"""
import argparse
from contextlib import ExitStack, contextmanager
from html import unescape
import json
from pathlib import Path
import re
from struct import pack, unpack_from
import subprocess
import sys
from time import monotonic, sleep
from unittest.mock import patch as replaced

import arrival_restart as named
import friend_restart as party
from artisan_restart import birth
from build_restart import player
from compare import canonical, check, request
from friend_restart import A, B, NAMES, expect, guard, require, world as circle
from hunt_restart import patch
from lifecycle import NOW, error, fixture, ok, preserved
from mail_restart import FIRST, INITIAL, files as mail_files, interrupted, root, verify
from talents_restart import revised
from upgrade import resume

HERE = Path(__file__).resolve().parent
MINUTE, HOUR = 60_000, 3_600_000
LATER = NOW + 5 * HOUR + 90_000
START, EVENTS = "/play/events-start", "events.save"
# A party's events begin when its game has been running for so long.
WAIT = 300_000
QUIET = [NOW, 7, 0]


def seed(name):
    word = 0x45564E54
    for byte in name.encode():
        word = ((word ^ byte) * 1664525 + 1013904223) % 2**32
    return word


def forecast(game, name, zones, until, at=NOW):
    raw = subprocess.run(["node", HERE / "event-plans.mjs", game], check=True, capture_output=True, timeout=120,
                         input=canonical(dict(seed=seed(name), zones=zones, at=at, until=until)).encode()).stdout
    return json.loads(raw)


def header(record, marks=None, found=(0, 0)):
    """What one character's file says about its events."""
    marks = marks or {}
    fields = ["PR29", *([1, *record] if record else [0])]
    for report in range(7):
        rows = marks.get(report, [])
        fields += [len(rows), *(n for row in rows for n in row)]
    return (" ".join(map(str, [*fields, *found])) + " ").encode()


def events_file(record, pending=None, names=NAMES, born=NOW):
    checked, word, count, *rows = record
    raw = pack("<4sBQB", b"PRE1", pending is not None, born, len(names))
    for name in names:
        raw += bytes([len(name)]) + name.encode()
    raw += pack("<QIB", checked, word, count)
    for i in range(count):
        template, zone, target, start = rows[4*i:4*i+4]
        raw += pack("<BBBQ", template, zone, target, start)
    if pending:
        actor, turns, tier, at, before = pending
        raw += pack("<BIBQI", actor, turns, tier, at, len(before)) + before
    return raw


def cards(html, plan, here):
    """The page must show the original's cards in its three groups."""
    text = unescape(re.sub(r"\s+", " ", html))
    groups = [("Global Events", lambda z: z == 0), (f"Active in {here[1]}", lambda z: z == here[0] != 0),
              ("Other Zones", lambda z: z not in (0, here[0]))]
    place = 0
    for heading, belongs in groups:
        rows = [c for c in plan["cards"] if belongs(c["zone"])]
        check(heading, f"<h2>{heading}</h2>" in text, bool(rows))
        for card in rows:
            for part in (card["title"], card["text"], card["share"], f"<span>{card['time']}</span>"):
                place = text.find(part, place)
                require(place >= 0, "card in the original's order")
    check("cards", text.count("<article"), len(plan["cards"]))


def alone(app, game):
    name = named.FIRST
    plan = forecast(game, name, [1], LATER)
    require(plan["first"][:1] == [NOW] and plan["last"][2] == 4, "a busy land")
    base = f"/c/{name}"
    with fixture(named.ROOT) as save:
        target = named.sibling(save, name)
        target.write_bytes(birth())
        with resume(*app, save, NOW) as port, named.untouched(save, name):
            with preserved(target):
                page = named.view(port, name, 1, "/events")
                check("start form", page.values(base + START, "rev"), ["1"])
                error(request(port, base + START, dict(player=name, rev=2)), 409, "STALE_FORM")
            page = named.scoped(request(port, base + START, dict(player=name, rev=1)), name, 2)
            check("receipt", "World events started" in page.html, True)
            begun = header(plan["first"]) + revised(birth(), 2)
            check("first check", target.read_bytes(), begun)
            with preserved(target):
                error(request(port, base + START, dict(player=name, rev=1)), 409, "STALE_FORM")
                error(request(port, base + START, dict(player=name, rev=2)), 400, "EVENTS_ALREADY_STARTED")
        with resume(*app, save, LATER) as port, named.untouched(save, name):
            # Reading shows every event since the last visit and writes nothing.
            with preserved(target):
                for _ in range(2):
                    cards(named.view(port, name, 2, "/events").html, plan, (1, "Forest Edge"))
            named.view(port, name, 2, "/play/allocate", attribute=1, points=5)
            check("caught up", target.read_bytes(), header(plan["last"]) + revised(party.campaign(name, 5), 3))
        with resume(*app, save, LATER - 2 * MINUTE) as port, preserved(target):
            require(request(port, base + "/events")[0] != 200, "a clock that went back")
    return plan


def supplied(record, word=12345, marks=None):
    head, base = player(revised(birth(), 3))
    return (header(record, marks) if record else b"") + head + patch(base, {20: word})


def journeys(app, texts):
    """The same journeys with room for an event, without room and without events."""
    names = [f"Walker_{i:02}" for i in range(1, 61)]
    full = [NOW, 7, 2, 0, 1, 0, NOW - HOUR, 1, 1, 0, NOW - HOUR]
    seen = []
    for record in (QUIET, full, None):
        with fixture(named.ROOT) as save:
            for i, name in enumerate(names):
                raw = supplied(record, 7919 * (i + 1))
                named.sibling(save, name).write_bytes(raw.replace(named.FIRST.encode(), name.encode(), 1))
            with resume(*app, save, NOW) as port:
                for name in names:
                    page = named.view(port, name, 3, "/play/explore", tier=1, turns=2500).html
                    raw = named.sibling(save, name).read_bytes()
                    title = re.search(r"You triggered a world event: <b>([^<]+)</b> — ([^<]+) <a", page)
                    noted = "Local record only" in page
                    outcome = 0
                    if record:
                        head = raw.split(b" PR", 1)[0].split()
                        outcome = int(head[-2])
                        count = int(head[4])
                        check("nothing else started", count, record[2] + (outcome == 2))
                        if title:
                            row = list(map(int, head[5+4*record[2]:9+4*record[2]]))
                            check("the event of the page", (row[1:], [row[0], *map(unescape, title.groups())] in texts),
                                  ([1, 0, NOW], True))
                    check("only a started event is told", (bool(title), noted), (outcome == 2, noted and not record))
                    seen.append((outcome, noted, player(raw)[1].split()[21:24]))
    third = len(names)
    started, refused, none = seen[:third], seen[third:2*third], seen[2*third:]
    finds = sum(noted for _, noted, _ in none)
    require(finds > 2, "journeys with an event")
    for x, y, z in zip(started, refused, none):
        check("the same journey", (x[0], y[0]), (2, 1) if z[1] else (0, 0))
        check("the same rewards", x[2] == y[2] == z[2], True)
    return len(seen), finds


def influence(app):
    """Badges, prices and a report that outlives its events."""
    strong = [NOW, 7, 2, 8, 1, 0, NOW - HOUR, 6, 1, 0, NOW - HOUR]
    dear = [NOW, 7, 1, 1, 1, 0, NOW - HOUR]
    name = named.FIRST
    with fixture(named.ROOT) as save:
        target = named.sibling(save, name)
        target.write_bytes(supplied(strong))
        with resume(*app, save, NOW) as port:
            page = named.view(port, name, 3, "/hunt").html
            check("badges", (page.count("+30% HP") > 5, page.count("+25% DMG") > 5), (True, True))
            fought = named.view(port, name, 3, "/play/fight", mob=1).html
            require("+30% HP" in fought, "badge of the fight")
            marks = {0: [(6, 0), (8, 0)]}
            check("kept", target.read_bytes().startswith(header(strong, marks)), True)
        with resume(*app, save, NOW + 7 * HOUR) as port:
            again = named.view(port, name, 4, "/encounter").html
            require("+30% HP" in again and "+25% DMG" in again, "badge of the old fight")
        target.write_bytes(supplied(dear))
        with resume(*app, save, NOW) as port:
            page = named.view(port, name, 3).html
            require("40 turns per action (+33% turn cost)" in page, "dearer gathering")
            with preserved(target):
                error(request(port, f"/c/{name}/play/gather", dict(player=name, rev=3, node=0, turns=39)), 400, "INSUFFICIENT_TURNS")
            named.view(port, name, 3, "/play/gather", node=0, turns=79)
            # One action. A free character can use 64,800 turns at most.
            check("paid price", player(target.read_bytes())[1].split()[1:3], [b"4", b"64760"])


@contextmanager
def unattended(app, game):
    """A party on the real clock. Its events begin without a request, while other games run."""
    with ExitStack() as stack:
        save = stack.enter_context(fixture())
        with replaced.object(party, "NOW", "live"):
            stack.enter_context(party.server(app, save))
        begun, file, before = monotonic(), save.with_name(EVENTS), party.snapshot(save)
        yield
        while not file.exists():
            require(monotonic() < begun + WAIT / 1000 + 5, "the events begin")
            sleep(.1)
        after = party.snapshot(save)
        raw = after.pop(file)[2]
        require(after == before, "only the events are written")
        born, checked = unpack_from("<Q", before[save][2], 5)[0], unpack_from("<Q", raw, len(events_file(QUIET)) - 13)[0]
        require(born + WAIT <= checked < born + WAIT + 5000, "after five minutes")
        first = forecast(game, " ".join(NAMES), [1], checked, checked)["first"]
        # A boss that came with the start of the game holds the first event back.
        if save.with_name("encounters.save").exists():
            first = [checked, seed(" ".join(NAMES)), 0]
        check("first check", raw, events_file(first, born=born))


def together(app, game):
    """Everyone shares the events, and only a draw or a find writes them."""
    until = LATER - 45_000  # The search of this restart finds no boss.
    plan = forecast(game, " ".join(NAMES), [1], until)
    members = {f"member-P{i+1:02}.save": party.campaign(name) for i, name in enumerate(NAMES)}
    folder = {"realm.save": circle()} | members
    with root(folder) as save, party.server(app, save, ("party",)) as live:
        a, b = live.login(A), live.login(B)
        with guard(save):
            page = a.page(a.request("/events")).html
            require("Your party's land is still quiet." in unescape(page) and START not in page, "quiet land")
            expect(b.request(START, b.fields(1)), 404, "NOT_FOUND")
    with root(folder | {EVENTS: events_file(plan["first"])}) as save:
        with replaced.object(party, "NOW", until), party.server(app, save, ("party",)) as live:
            verify(save, folder | {EVENTS: events_file(plan["last"])})
            with guard(save):
                for who in (A, B):
                    client = live.login(who)
                    cards(client.page(client.request("/events")).html, plan, (1, "Forest Edge"))
                    expect(client.request(START, client.fields(1)), 404, "NOT_FOUND")
        with replaced.object(party, "NOW", NOW), guard(save):
            party.refused(app, save, ("party",))
    return finds_together(app, members)


def finds_together(app, members):
    """Stop between the files of a journey that found an event."""
    quiet = events_file(QUIET)
    head, base = player(revised(members["member-P01.save"], 3))
    for word in range(1, 60):
        before = head + patch(base, {20: 7919 * word})
        folder = {"realm.save": circle()} | members | {"member-P01.save": before, EVENTS: quiet}
        with root(folder) as save:
            with party.server(app, save, ("party",)) as live:
                a, b = live.login(A, 3), live.login(B)
                reply = a.request("/play/explore", a.fields(3, tier=1, turns=2500))
                a.rev = 4
                html = a.page(reply).html
                if "You triggered a world event" not in html:
                    continue
                require("Active in Forest Edge" in b.page(b.request("/events")).html, "seen by the others")
            after = {path.name: path.read_bytes() for path in save.parent.iterdir()}
        require(sorted(name for name in after if after[name] != folder[name]) == [EVENTS, "member-P01.save"], "two files")
        require(after["member-P01.save"].startswith(header(None, found=(2, 0))), "finder's note")
        checked, drawn, count, template, zone, target, start = unpack_from("<QIBBBBQ", after[EVENTS], len(quiet) - 13)
        check("the find", (checked, drawn, count, zone, target, start), (NOW, 7, 1, 1, 0, NOW))
        pending = events_file(QUIET, (1, 2500, 1, NOW, before))
        stopped = before, after["member-P01.save"]
        for member in stopped:
            with root(folder | {EVENTS: pending, "member-P01.save": member}) as save:
                for _ in range(2):
                    with party.server(app, save, ("party",)):
                        verify(save, after)
        broken = [
            folder | {EVENTS: pending, "member-P01.save": party.campaign(A, 1)},
            folder | {EVENTS: events_file(QUIET, names=(B, A, NAMES[2]))},
            folder | {EVENTS: events_file(QUIET, (2, 2500, 1, NOW, before))},
            folder | {EVENTS: events_file(QUIET, (1, 2500, 2, NOW, before))},
            folder | {EVENTS: events_file(QUIET, (1, 2500, 1, NOW - 1, before))},
            folder | {EVENTS: events_file([NOW + 1, 7, 0])},
            folder | {EVENTS: events_file([NOW, 7, 1, 6, 7, 0, NOW])},
            folder | {EVENTS: events_file([NOW, 7, 1, 68, 1, 0, NOW])},
            folder | {EVENTS: quiet[:-1]}, folder | {EVENTS: quiet + b"\0"}, folder | {EVENTS: b"PRE2" + quiet[4:]},
            folder | {"member-P01.save": header(QUIET) + before},
            {name: raw for name, raw in folder.items() if name != "member-P02.save"},
        ]
        # Two unfinished decisions can never come from this game.
        letter = interrupted(FIRST, False)
        require(letter["realm.save"] == INITIAL and "mail.save" in letter, "unfinished letter")
        broken.append(letter | {EVENTS: events_file(QUIET, (1, 2500, 1, NOW, letter["member-P01.save"]))})
        for index, state in enumerate(broken):
            with root(state) as save:
                try:
                    party.refused(app, save, ("party",))
                except Exception:
                    raise SystemExit(f"event_restart damaged folder {index+1}") from None
        with root(letter | {EVENTS: quiet}) as save, party.server(app, save, ("party",)):
            verify(save, mail_files(1) | {EVENTS: quiet})
        return dict(recoveries=len(stopped) + 1, damaged=len(broken))
    raise AssertionError("no event in 59 journeys")


def run(game, binary, assets):
    app = binary.resolve(), assets.resolve()
    with unattended(app, game):
        plan = alone(app, game)
        trips, finds = journeys(app, plan["found"])
        influence(app)
        shared = together(app, game)
    return dict(cards=len(plan["cards"]), journeys=trips, finds=finds, liveStarts=1) | shared


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=HERE.parents[1] / "game")
    parser.add_argument("binary", type=Path)
    parser.add_argument("assets", type=Path)
    args = parser.parse_args()
    try:
        print(canonical(run(args.game, args.binary, args.assets)))
    except Exception as exc:
        # Helper exceptions can contain private bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("event_restart failed at lines " + ", ".join(lines))
