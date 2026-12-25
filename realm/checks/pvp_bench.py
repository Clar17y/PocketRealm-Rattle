"""Time the Arena on Linux. Run with python3 -B pvp_bench.py BINARY ASSETS.

Groups of 2, 8 and 32 members challenge each other until the shared record is
full, with a hundred fights of each. Then the game starts, which computes every
kept fight again. One member opens the ladder, the history and a replay and
challenges once more. Each repetition begins with the same files and has to
leave the same files. The samples are whole nanoseconds in the order in which
they were taken.
"""
from collections import deque
from hashlib import sha256
from pathlib import Path
from struct import calcsize, unpack_from
import sys

from boss_bench import timed
from boss_restart import RESUME, clock, root, start
from compare import canonical
import friend_restart as party
from friend_restart import NOW, expect, require
from journey_bench import checked_binary
from pvp_restart import ARENA, GROUP, HOUR, PLAY, STANDING, trained
from rotations_restart import library, record, slot

SIZES = (2, 8, 32)
REPEATS = 20
# So many of its newest fights stay for each side.
KEPT = 100
# Ten steps without a talent. Every third one has a condition.
STEPS = [slot(i % 4) if i % 3 else slot(i % 4, 2, 1, 40, then=3) for i in range(10)]


def files(save):
    return {path.name: entry[2] for path, entry in party.saves(save).items()}


def fights(raw, names):
    """The number of fights in the shared record. Behind the members' lines it is the second of four lengths."""
    head = calcsize("<4sQB") + sum(1 + len(name) for name in names) + calcsize("<BIIIQ")
    return unpack_from("<4I", raw, head + len(names) * calcsize(STANDING))[1]


def season(app, names):
    """Everybody attacks two others every six hours, each time the next ones."""
    n, at = len(names), NOW
    state = {GROUP: party.world(names=names)}
    for actor, name in enumerate(names, 1):
        state[f"member-P{actor:02}.save"] = library(2, 1, record(1, "Arena", *STEPS)) + trained(name)
    own, revs, mark, step = [deque(maxlen=KEPT) for _ in names], [2] * n, 0, 0
    with root(state) as save:
        with clock(at), party.server(app, save, RESUME, names) as live:
            for i, name in enumerate(names):
                client = live.login(name, revs[i])
                expect(client.request("/play/travel", client.fields(revs[i], destination=0)), 200)
                revs[i] += 1
        while min(map(len, own)) < KEPT:
            at += 6 * HOUR
            with clock(at), party.server(app, save, RESUME, names) as live:
                clients = [live.login(name, rev) for name, rev in zip(names, revs)]
                for _ in range(min(2, n - 1)):
                    step = step % (n - 1) + 1
                    for a in range(n):
                        b = (a + step) % n
                        reply = clients[a].request(PLAY + "fight", clients[a].fields(revs[a], target=b + 1))
                        if reply[0] != 200:
                            expect(reply, 400, "OUT_OF_BRACKET")
                            continue
                        mark += 1
                        for side in (a, b):
                            own[side].append(mark)
                            revs[side] += 1
        # Six hours later everybody may be attacked again. What the world does at that time is done before the first sample.
        at += 6 * HOUR
        start(app, save, at)
        state = files(save)
    require(fights(state[ARENA], names) == len(set().union(*own)), "a full record")
    return state, at, revs[0], own[0][-1]


def measure(app, n):
    names = tuple(f"Player_{i:02}" for i in range(1, n + 1))
    before, at, rev, newest = season(app, names)
    pages = dict(ladder=("/arena", b"<h2>Ladder</h2>"), history=("/arena/history", b"<span>1 / 10</span>"),
                 replay=(f"/arena/fight/{newest}", b"Arena Replay"))
    samples = {mode: [] for mode in ("start", *pages, "challenge")}
    after = None
    for _ in range(REPEATS):
        with root(before) as save:
            samples["start"].append(timed(start, app, save, at)[1])
            with clock(at), party.server(app, save, RESUME, names) as live:
                client = live.login(names[0], rev)
                for mode, (path, text) in pages.items():
                    reply, time = timed(client.request, path)
                    require(text in expect(reply, 200), mode)
                    samples[mode].append(time)
                require(files(save) == before, "a page that writes nothing")
                reply, time = timed(client.request, PLAY + "fight", client.fields(rev, target=2))
                require(b"Arena Replay" in expect(reply, 200), "a challenge")
                samples["challenge"].append(time)
            after = after or files(save)
            require(files(save) == after != before, "the same challenge")
    digest = sha256(b"".join(raw for state in (before, after) for _, raw in sorted(state.items()))).hexdigest()
    return dict(members=n, fights=fights(before[ARENA], names), record_bytes=len(before[ARENA]), saves_sha256=digest,
                samples_ns=samples)


def run(app):
    digest = checked_binary(app[0])
    sizes = [measure(app, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, sizes=sizes)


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
        sys.exit(f"pvp_bench failed at lines {', '.join(lines)}")
