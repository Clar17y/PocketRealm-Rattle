"""Time shared boss fights on Linux. Run with python3 -B boss_bench.py BINARY ASSETS.

Each game shows a page of ten detailed rounds to every fighter and then takes a
paid sign-up from each. After that the game starts a little later, when nobody
is connected and the next round is due. A round is that whole start, and an
idle start of the same party shows how much of it belongs to the round. Every
file is compared with the forecast before a number counts. The samples are
whole nanoseconds in the order in which they were taken.
"""
from hashlib import sha256
from time import perf_counter_ns

import friend_restart as party
from friend_restart import NOW, expect, require
from journey_bench import checked_binary
from mail_restart import verify
from boss_restart import JOIN, RESUME, clock, root, start
from boss_saves import MINUTE, Original, Party, deadline, fought, hunter, main, remembered


SIZES = (1, 8, 32)
SHOWN, REPEATS = 10, 20


def timed(action, *args):
    began = perf_counter_ns()
    result = action(*args)
    return result, perf_counter_ns() - began


def forecast(source, n):
    """A fight with ten rounds behind it in which everyone signs up for one more."""
    people = [hunter(f"Hunter_{i:02}", level=30, stats=(20, 5, 5, 5, 5, 5), style=i % 3, turns=20_000)
              for i in range(1, max(n, 2) + 1)]
    fighters = range(1, n+1)
    f = fought(1, 2, NOW + MINUTE, [(300*n - i, dict.fromkeys(fighters, 7)) for i in range(SHOWN)])
    p = Party(source, people, remembered(people, [f]))
    now, revs = deadline(f) - MINUTE, [save.base[0] for save in people]
    for actor in fighters:
        require(p.join(actor, 1, now) is None, "sign-up")
    p.settle(deadline(f))
    require(f["round"] == SHOWN + 1 and f["past"][-1]["alive"] == len(f["queue"]) == n, "everyone goes on")
    return p, now, revs


def measure(app, source, n):
    p, now, revs = forecast(source, n)
    signed, fight = p.steps[-1].before, p.steps[-1]
    counts = dict(page=REPEATS*n, signup=REPEATS*n, round=REPEATS, idle_start=REPEATS)
    samples = {mode: [] for mode in counts}
    for _ in range(REPEATS):
        with root(p.steps[0].before) as save:
            with clock(now), party.server(app, save, RESUME, p.names) as server:
                clients = [server.login(name, rev) for name, rev in zip(p.names, revs[:n])]
                for client in clients:
                    reply, time = timed(client.request, "/bosses")
                    require(expect(reply, 200).count(b" dmg | Players dealt ") == SHOWN, "a full page")
                    samples["page"].append(time)
                verify(save, p.steps[0].before)
                for client in clients:
                    reply, time = timed(client.request, JOIN, client.fields(rev=SHOWN+1, fight=1, row=0, auto=1))
                    expect(reply, 200)
                    samples["signup"].append(time)
                verify(save, signed)
            samples["round"].append(timed(start, app, save, fight.at)[1])
            verify(save, p.announced())
            samples["idle_start"].append(timed(start, app, save, fight.at)[1])
            verify(save, p.announced())
    digest = sha256(b"".join(raw for _, raw in sorted(fight.after.items()))).hexdigest()
    return dict(fighters=n, saves_sha256=digest, counts=counts, samples_ns=samples)


def run(app):
    digest = checked_binary(app[0])
    with Original() as source:
        sizes = [measure(app, source, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, rounds_shown=SHOWN, sizes=sizes)


if __name__ == "__main__":
    main(run)
