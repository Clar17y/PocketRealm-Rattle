"""Time a guild on Linux. Run with python3 -B guild_bench.py BINARY ASSETS.

Everybody in a private group belongs to one guild with a tax of 10%. Each
member opens the guild page and makes one gathering trip. Then the game starts
again and adds these trips to the guild. At last the leader promotes somebody,
which writes them all into the guild file. The same group without a guild shows
how much of a trip and of a start belongs to the guild. Every file must be the
same in each repeat before a number counts. The samples are whole nanoseconds
in the order in which they were taken.
"""
from hashlib import sha256
from time import perf_counter_ns

import friend_restart as party
from friend_restart import expect, require
from journey_bench import checked_binary
from guild_restart import HALL, contents, decode_hall, fields, group, hall, look, main, root

SIZES = (2, 16, 64)
REPEATS = 20
LEVEL = 108  # A guild needs this level for 64 members.
TRIP, TAX = dict(node=0, turns=60), 3


def timed(action, *args):
    began = perf_counter_ns()
    result = action(*args)
    return result, perf_counter_ns() - began


def start(app, save):
    """The game announces its address after it has read and checked all files."""
    with party.process(app, save, ("party",)) as proc:
        require(party.line(proc.stdout).startswith("http://127.0.0.1:"), "the game starts")


def play(app, names, guild, samples):
    """One group's session. Returns its files."""
    own = "" if guild else "plain_"
    with root(group(hall(LEVEL, names=names) if guild else None, names=names)) as save:
        with party.server(app, save, ("party",), names) as live:
            clients = [live.login(name, 2) for name in names]
            for client in clients if guild else ():
                reply, time = timed(client.request, "/guild")
                look(client, reply=reply)
                samples["page"].append(time)
            for client in clients:
                reply, time = timed(client.request, "/play/gather", client.fields(2, **TRIP))
                client.rev += 1
                client.page(reply)
                samples[own+"trip"].append(time)
        samples[own+"start"].append(timed(start, app, save)[1])
        if guild:
            with party.server(app, save, ("party",), names) as live:
                leader = live.login(names[0], 3)
                form = fields(leader, look(leader, "/guild/members"), "promote", target=2)
                reply, time = timed(leader.request, "/play/guild-promote", form)
                expect(reply, 200)
                samples["decision"].append(time)
        files = contents(save)
        if guild:
            state = decode_hall(files[HALL])
            require(state["through"] == len(names) and state["guilds"][0]["treasury"] == TAX*len(names)
                    and state["seats"][1][1] == 2, "every trip and the promotion")
        return files


def measure(app, n):
    names = tuple(f"Runner_{i:02}" for i in range(1, n+1))
    counts = dict(page=REPEATS*n, trip=REPEATS*n, plain_trip=REPEATS*n, decision=REPEATS, start=REPEATS, plain_start=REPEATS)
    samples = {mode: [] for mode in counts}
    digests = set()
    for _ in range(REPEATS):
        digest = sha256()
        for guild in (True, False):
            for name, raw in sorted(play(app, names, guild, samples).items()):
                digest.update(name.encode() + raw)
        digests.add(digest.hexdigest())
    require(len(digests) == 1 and {k: len(v) for k, v in samples.items()} == counts, "the same session each time")
    return dict(members=n, saves_sha256=digests.pop(), counts=counts, samples_ns=samples)


def run(app):
    digest = checked_binary(app[0])
    sizes = [measure(app, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, sizes=sizes)


if __name__ == "__main__":
    main(run, __doc__)
