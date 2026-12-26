"""Time world events on Linux. Run with python3 -B event_bench.py BINARY ASSETS.

A character who plays alone and a private party come back to a land with four
events, at once, after thirty days and after a year. The character opens World
Events several times and then stores an action. The party's game starts. Every
minute in between has to be worked out. After that one of the party makes a
journey that finds an event, and the same journey in a zone without room. The
original scheduler forecasts the events. Every file and page is compared before
a number counts. The samples are whole nanoseconds in the order in which they
were taken.
"""
from hashlib import sha256
from pathlib import Path
import sys

from artisan_restart import birth
from boss_bench import timed
from boss_restart import RESUME, clock, root, start
from compare import ROOT, canonical, request
from event_restart import (A, CHAT, EVENTS, FINDER, HOUR, NAMES, announced, campaigns, cards, events_file, finder, forecast, header,
                           named, party)
from friend_restart import NOW, require
from journey_bench import checked_binary
from lifecycle import fixture
from mail_restart import verify
from talents_restart import revised
from upgrade import resume

DAYS = (0, 30, 365)
PAGES, REPEATS = 5, 20
# No start at this second finds a world boss.
BASE = NOW + 5*HOUR + 1_000
# Two events in Forest Edge.
FULL = [NOW, 7, 2, 0, 1, 0, NOW - HOUR, 1, 1, 0, NOW - HOUR]


def plans(game, name, now):
    """The land that somebody left and the one that is there now."""
    return forecast(game, name, [1], BASE), forecast(game, name, [1], now)


def alone(app, game, now, samples):
    name = named.FIRST
    left, plan = plans(game, name, now)
    before = header(left["last"]) + revised(birth(), 2)
    after = header(plan["last"]) + revised(party.campaign(name, 5), 3)
    require(len(plan["cards"]) == 4, "a full page")
    for _ in range(REPEATS):
        with fixture(named.ROOT) as save:
            target = named.sibling(save, name)
            target.write_bytes(before)
            with resume(*app, save, now) as port:
                for _ in range(PAGES):
                    reply, time = timed(request, port, f"/c/{name}/events")
                    cards(named.scoped(reply, name, 2).html, plan, (1, "Forest Edge"))
                    samples["page"].append(time)
                require(target.read_bytes() == before, "a page that writes nothing")
                reply, time = timed(request, port, f"/c/{name}/play/allocate",
                                    dict(player=name, rev=2, attribute=1, points=5))
                named.scoped(reply, name, 3)
                samples["action"].append(time)
            require(target.read_bytes() == after, "the forecast")
    return after


def together(app, game, now, samples):
    left, plan = plans(game, " ".join(NAMES), now)
    before, after = (campaigns() | {EVENTS: events_file(p["last"])} for p in (left, plan))
    after.update(announced(plan, now, left["last"]))
    for _ in range(REPEATS):
        with root(before) as save:
            samples["start"].append(timed(start, app, save, now)[1])
            verify(save, after)
    return after[EVENTS]


def away(app, game, days):
    samples = dict(page=[], action=[], start=[])
    now = BASE + days*24*HOUR
    files = alone(app, game, now, samples) + together(app, game, now, samples)
    return dict(days=days, saves_sha256=sha256(files).hexdigest(), samples_ns=samples)


def trip(app, files):
    """What the page tells, which files change and how long the reply takes."""
    with root(files) as save, clock(NOW), party.server(app, save, RESUME) as live:
        client = live.login(A, 3)
        reply, time = timed(client.request, "/play/explore", client.fields(3, tier=1, turns=2500))
        client.rev = 4
        found = "You triggered a world event" in client.page(reply).html
        after = {path.name: info[2] for path, info in party.saves(save).items()}
    return (found, {name: after[name] for name in after if after[name] != files.get(name)}), time


def journeys(app):
    lucky = finder()
    cases = dict(find=lucky, trip=lucky | {EVENTS: events_file(FULL)})
    results = {mode: trip(app, files)[0] for mode, files in cases.items()}
    require([(found, sorted(files)) for found, files in results.values()] ==
            [(True, [CHAT, EVENTS, FINDER]), (False, [FINDER])], "only one event and its notice")
    samples = {mode: [] for mode in cases}
    for _ in range(REPEATS):
        for mode, files in cases.items():
            result, time = trip(app, files)
            require(result == results[mode], "the same journey")
            samples[mode].append(time)
    digest = sha256(b"".join(raw for _, files in results.values() for _, raw in sorted(files.items()))).hexdigest()
    return dict(saves_sha256=digest, samples_ns=samples)


def run(app, game=ROOT / "game"):
    digest = checked_binary(app[0])
    spans = [away(app, game, days) for days in DAYS]
    trips = journeys(app)
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, pages=PAGES, away=spans, journeys=trips)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
    except Exception as exc:
        # Messages may contain private bytes.
        tb, lines = exc.__traceback__, []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit(f"event_bench failed at lines {', '.join(lines)}")
