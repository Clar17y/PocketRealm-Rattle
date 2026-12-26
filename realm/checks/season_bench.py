"""Time seasons on Linux. Run with python3 -B season_bench.py BINARY ASSETS.

In groups of 2, 8 and 32 members everybody has a character in both realms. The
game starts with them, shows the seasons and a board, and one member plays the
other character. Then a new week gives its crowns, and a season that has ended
brings everybody home. Each repetition begins with the same files and has to
leave the same files. The samples are whole nanoseconds in the order in which
they were taken.
"""
from hashlib import sha256

from boss_bench import timed
from boss_restart import RESUME, clock, start
import friend_restart as party
from friend_restart import NOW, campaign, expect, require
from journey_bench import checked_binary
from pvp_restart import main
from season_restart import END, GROUP, MONDAY, SEASONS, WEEK, Seat, files, inside, root, run, supplied

SIZES = (2, 8, 32)
REPEATS = 20


def host(app, save, at, *step):
    require(run(app, save, at, *step)[0] == 0, "a step of the host")


def later(state, n, week):
    """After so many weeks everybody has more experience in both realms, each another amount."""
    grown = dict(state)
    for i in range(1, n + 1):
        name = f"member-P{i:02}.save"
        for key, more in ((name, 7), (inside(1, name), 13)):
            grown[key] = supplied(state[key], week * (1_000 + more*i), week * (100 + i), i)
    return grown


def seasoned(app, accounts, names):
    """The group in the first full week of its season, before the next crowns and after the end."""
    state = {GROUP: party.world(names=names)} | {f"member-P{i:02}.save": campaign(name) for i, name in enumerate(names, 1)}
    with root(state, accounts) as save:
        for step in (("create", "Frost", "2023-11-14", "2023-12-14"), ("reward", 1, "character_xp", 1, 3, "Frost Crown", 13),
                     ("prepare", 1), ("activate", 1)):
            host(app, save, NOW, *step)
        with clock(NOW), party.server(app, save, RESUME, names, names) as live:
            for name in names:
                Seat(live, name).turn("season-join", rev=1, name="New_" + name)
        joined = files(save)
    with root(later(joined, len(names), 1), accounts) as save:
        host(app, save, MONDAY, "list")
        playing = files(save)
    due = later(playing, len(names), 2)
    with root(due, accounts) as save:
        for step in (("end", 1), ("evaluate", 1)):
            host(app, save, END, *step)
        return playing, due, files(save)


def measure(app, n):
    names = tuple(f"Player_{i:02}" for i in range(1, n + 1))
    accounts = party.enrolled(party.world(names=names))
    playing, due, over = seasoned(app, accounts, names)
    samples = {mode: [] for mode in ("start", "seasons", "board", "switch", "week", "merge")}
    ends = None
    for _ in range(REPEATS):
        with root(playing, accounts) as save:
            samples["start"].append(timed(start, app, save, MONDAY)[1])
            with clock(MONDAY), party.server(app, save, RESUME, names, names) as live:
                seat = Seat(live, names[0])
                for mode, path, text in (("seasons", "/seasons", b"Playing now"),
                                         ("board", "/leaderboard/character_xp/party/top", b"New_" + names[-1].encode())):
                    reply, time = timed(seat.client.request, path)
                    require(text in expect(reply, 200), mode)
                    samples[mode].append(time)
                require(files(save) == playing, "pages that write nothing")
                form = seat.client.fields(1, season=0)
                reply, time = timed(seat.client.request, "/play/season-switch", form)
                require(reply[0] == 303, "the other character")
                samples["switch"].append(time)
            left = [files(save)]
        for mode, state, at, step in (("week", due, MONDAY + WEEK, ("list",)), ("merge", over, END, ("merge", 1))):
            with root(state, accounts) as save:
                samples[mode].append(timed(host, app, save, at, *step)[1])
                left.append(files(save))
        ends = ends or left
        require(left == ends, "the same files each time")
    digest = sha256(b"".join(raw for state in (playing, due, over, *ends) for _, raw in sorted(state.items()))).hexdigest()
    return dict(members=n, record_bytes=len(ends[1][SEASONS]), saves_sha256=digest, samples_ns=samples)


def measured(app):
    digest = checked_binary(app[0])
    sizes = [measure(app, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, sizes=sizes)


if __name__ == "__main__":
    main(measured, __file__)
