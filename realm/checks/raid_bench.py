"""Time guild expeditions on Linux. Run with python3 -B raid_bench.py BINARY ASSETS.

Everybody in a private group belongs to one guild and goes on its expeditions.
They only defend and never win, until the shared record holds as much as it
ever keeps. From there the game starts, all members open the page and sign up,
and the leader plays a round, opens the log of an earlier attempt and calls
the expedition back, which writes the campaign of everybody. Every file must
be the same in each repeat before a number counts. The samples are whole
nanoseconds in the order in which they were taken.
"""
from hashlib import sha256
import re
from unittest.mock import patch

import friend_restart as party
from friend_restart import NOW, expect, require, world
from journey_bench import checked_binary
from mail_restart import GROUP, root
from boss_saves import Save, hunter, member_file
from guild_bench import start, timed
from guild_restart import HALL, contents, decode_hall, encode_hall, hall
from raid_restart import ABANDON, JOIN, LAUNCH, RAIDS, RESUMED, ROUND, START, SWEEP, main
from rotations_restart import library, record, slot

SIZES = (5, 16, 64)
REPEATS = 20
LEVEL = 108  # A guild needs this level for 64 members.
PRICE = 50_000
WEEK = 604_800_000
BEGUN = 1 << 31  # In the place of a form while the expedition is under way.
GUARD = library(2, 1, record(1, "Guard", slot(3)))


def everybody(live, save, names):
    return [live.login(name, Save(save.with_name(member_file(i)).read_bytes()).base[0]) for i, name in enumerate(names, 1)]


def ask(client, path, form=None):
    """An order can write a file for each member, one after the other. On a busy disk that takes a while."""
    return expect(client.request(path, form, timeout=party.SLOW), 200)


def supply(save):
    """While the game is off, the guild gets the turns for one more launch."""
    state = decode_hall(save.with_name(HALL).read_bytes())
    state["guilds"][0]["treasury"] += PRICE
    save.with_name(HALL).write_bytes(encode_hall(state))


def filled(app, names):
    """The files of a game with a full record, the time, and the numbers of the last expedition that ended and of the one just launched."""
    group = world(0, names=names)
    people = [hunter(name, level=100, stats=(100, 0, 0, 0, 0, 0), rotation=GUARD) for name in names]
    files = {GROUP: group, "accounts.save": party.enrolled(group), HALL: encode_hall(hall(LEVEL, names=names))}
    files |= {member_file(i): save.encode() for i, save in enumerate(people, 1)}
    with root(files) as save:
        now, runs = NOW, [0]
        while True:
            supply(save)
            with patch.object(party, "NOW", now), party.server(app, save, RESUMED, names) as live:
                leader, *others = everybody(live, save, names)
                page = ask(leader, LAUNCH, leader.fields(runs[-1], guild=1, tier=1, confirm=1))
                runs.append(int(re.search(rb'name="run" value="([0-9]+)"', page)[1]))
                # The oldest rounds lose their moves first, and then they are gone.
                if b"no longer kept" in expect(leader.request(f"/expeditions/{runs[1]}/1"), (200, 404)):
                    return contents(save), now, runs[-2:]
                for attempt in range(3):
                    place = attempt << 29
                    for client in (leader, *others):
                        ask(client, JOIN, client.fields(place, run=runs[-1]))
                    for order, begun in ((START, 0), (SWEEP, BEGUN)):
                        ask(leader, order, leader.fields(begun | place, run=runs[-1], confirm=1))
            now += WEEK


def measure(app, n):
    names = tuple(f"Raider_{i:02}" for i in range(1, n+1))
    before, now, (last, run) = filled(app, names)
    counts = dict(start=REPEATS, page=REPEATS*n, signup=REPEATS*n, round=REPEATS, log=REPEATS, recall=REPEATS)
    samples = {mode: [] for mode in counts}
    digests = set()
    for _ in range(REPEATS):
        with root(before) as save, patch.object(party, "NOW", now):
            samples["start"].append(timed(start, app, save)[1])
            with party.server(app, save, RESUMED, names) as live:
                clients = everybody(live, save, names)

                def order(mode, client, path, form=None):
                    body, time = timed(ask, client, path, form)
                    samples[mode].append(time)
                    return body

                for client in clients:
                    require(b"Sign Up (300 turns)" in order("page", client, "/expeditions"), "a choice to make")
                for client in clients:
                    order("signup", client, JOIN, client.fields(0, run=run))
                leader = clients[0]
                ask(leader, START, leader.fields(0, run=run, confirm=1))
                order("round", leader, ROUND, leader.fields(BEGUN, run=run))
                require(order("log", leader, f"/expeditions/{last}/3").count(b"</details>") == 10, "a full page")
                order("recall", leader, ABANDON, leader.fields(BEGUN | 1, run=run, confirm=1))
            digest = sha256()
            for name, raw in sorted(contents(save).items()):
                digest.update(name.encode() + raw)
            digests.add(digest.hexdigest())
    require(len(digests) == 1 and {k: len(v) for k, v in samples.items()} == counts, "the same session each time")
    return dict(members=n, record_bytes=len(before[RAIDS]), saves_sha256=digests.pop(), counts=counts, samples_ns=samples)


def run(app):
    digest = checked_binary(app[0])
    sizes = [measure(app, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, sizes=sizes)


if __name__ == "__main__":
    main(run)
