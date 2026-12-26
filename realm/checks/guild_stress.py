"""Linux stress check of guilds. Run with python3 -B guild_stress.py BINARY ASSETS.

Everybody presses buttons at once and the game is killed at any moment, so
every run is different. An answered action must stay, nothing may count twice,
and the guild must own exactly the tax of the turns that its members' own files
have spent. Only what is the same on every run is printed. Games are
synthetic, in private directories.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from random import Random
import re
from time import perf_counter

import friend_restart as party
from friend_restart import expect, guard, require
from boss_stress import dying
from build_restart import player
from hunt_restart import patch
from guild_restart import (BRIAR, CROWD as NAMES, ENTRIES, FILES, HALL, contents, decode_hall, facts, fields, group,
                           hall, look, main, play, root)

LEADER, OFFICER = 0, 1  # The leader promotes and demotes the second member. Everybody else crafts.
# Six ingots take 12 ores and 30 turns. With a tax of 10% they cost 34, and 3 of them reach the treasury.
BATCH, PRICE, TAX = dict(recipe=0, quantity=6), 34, 3
ORES = 10_000
STORMS, PRESSES = 24, 6
# So many games have to die between the two files, and some before and after them.
CAUGHT, TRIES = 6, 500
MOVES = 8, 9  # A promotion and a demotion in the history of a guild.


def crowd():
    """A guild of everybody, all of them in town with more ore than they can use."""
    records = group(hall(names=NAMES), names=NAMES)
    for file in FILES:
        outer, base = player(records[file])
        records[file] = outer + patch(base, {17: 0, 18: 1, 42: ORES})
    return records


def tidy(save):
    """A killed game leaves at most the file that it was writing."""
    unfinished = list(save.parent.glob(".realm.save.tmp.*"))
    require(len(unfinished) <= 1, "nothing else is left behind")
    for path in unfinished:
        path.unlink()


def revisions(records):
    return [int(player(records[file])[1].split()[1]) for file in FILES]


def batches(records):
    """How often everybody has crafted and paid, by their own files."""
    words = [player(records[file])[1].split() for file in FILES]
    count = [int(w[1]) - 2 for w in words]
    require([(int(w[2]), int(w[43])) for w in words] == [(64_800 - PRICE*n, ORES - 12*n) for n in count],
            "paid once for each batch")
    return count


def audit(save, clients):
    """Everybody sees the guild that all these files make together."""
    records = contents(save)
    count = batches(records)
    for client in clients:
        rows = re.findall(r"<h3>(\w+) <span>[^/]*</span></h3><p>Level 20 · Contributed ([\d,]+) turns", look(client, "/guild/members").html)
        require({name: int(n.replace(",", "")) for name, n in rows} == {name: TAX*n for name, n in zip(NAMES, count)}, "own parts")
        require(facts(client)["treasury"] == TAX*sum(count), "all taxes once")
    return count, decode_hall(records[HALL])["seats"][OFFICER][1]


def attempt(client, path, form, killed=True):
    """The answer, or None if the game was killed before it came."""
    try:
        return client.request(path, form)
    except (OSError, HTTPException):
        require(killed, "every request is answered")
        return None


def craft(client, killed):
    """The same batch pressed in two tabs, again and again. Returns how many of them certainly happened."""
    done = 0
    with ThreadPoolExecutor(2) as pool:
        for _ in range(PRESSES):
            form = client.fields(client.rev, **BATCH)
            replies = [r for r in pool.map(lambda _: attempt(client, "/play/craft", form, killed), range(2)) if r]
            codes = sorted(reply[0] for reply in replies)
            require(codes in ([200, 409], [200], [409], []), "one of both counts")
            # Whoever is told that the page is old learns that the other press has counted.
            done += bool(codes)
            client.rev += 1
            if len(codes) < 2:
                break
    return done


def lead(client, role, killed):
    """Change one role back and forth. Returns how many changes were answered."""
    for done in range(PRESSES):
        action = "demote" if role == 2 else "promote"
        # A guild file that was written for another reason makes this page old.
        while True:
            try:
                form = fields(client, look(client, "/guild/members"), action, target=OFFICER+1)
            except (OSError, HTTPException):
                require(killed, "every page is answered")
                return done
            reply = attempt(client, "/play/guild-"+action, form, killed)
            if not reply:
                return done
            if reply[0] == 200:
                break
            expect(reply, 409, "STALE_FORM")
        role = 3 - role
    return PRESSES


def watch(client, killed):
    """The treasury never holds a part of a tax and never shrinks."""
    seen = [0]
    try:
        for _ in range(4*PRESSES):
            seen.append(facts(client)["treasury"])
    except (OSError, HTTPException):
        require(killed, "every page is answered")
    require(seen == sorted(seen) and all(n % TAX == 0 for n in seen), "whole taxes")


def siege(app, rng):
    """Storms of requests from everybody, most of them on a game that dies."""
    with root(crowd()) as save:
        before, role, moved, span = [0]*len(NAMES), 1, 0, 0
        # The first storm only shows how long one takes.
        for last in [True] + [False]*STORMS + [True]:
            with party.server(app, save, ("party",), NAMES) as live:
                with guard(save):
                    clients = [live.login(name, rev) for name, rev in zip(NAMES, revisions(contents(save)))]
                    require(audit(save, clients[:2]) == (before, role), "a start changes nothing")
                began = perf_counter()
                with dying(live.proc, None if last else rng.random() * span), ThreadPoolExecutor(len(NAMES)) as pool:
                    leading = pool.submit(lead, clients[LEADER], role, not last)
                    watching = pool.submit(watch, clients[OFFICER], not last)
                    done = [0, 0, *pool.map(lambda client: craft(client, not last), clients[2:])]
                    answered = leading.result()
                    watching.result()
                span = span or perf_counter() - began
            tidy(save)
            records = contents(save)
            count, state = batches(records), decode_hall(records[HALL])
            now, moves = state["seats"][OFFICER][1], sum(line[1] in MOVES for line in state["guilds"][0]["log"])
            require(all(old+n <= new <= old+n+(not last) for old, n, new in zip(before, done, count)), "an answer is a promise")
            # The history has one line for each change of the role.
            require(answered <= moves-moved <= answered+(not last), "an answered role is stored")
            require(now == (3-role if (moves-moved) % 2 else role), "the role after the last change")
            before, role, moved = count, now, moves
        with guard(save), party.server(app, save, ("party",), NAMES) as live:
            clients = [live.login(name, rev) for name, rev in zip(NAMES, revisions(contents(save)))]
            require(audit(save, clients) == (before, role), "the same guild for everybody")


def cut(app, rng):
    """A campaign that has no room for one more act writes the guild file first. Kill the game around both writes."""
    with root(crowd()) as save:
        with party.server(app, save, ("party",), NAMES) as live:
            client = live.login(NAMES[1], 2)
            for _ in range(ENTRIES):
                require(play(client, "craft", **BATCH) == PRICE, "one batch")
        full = contents(save)
    # The kill times close in on the moment between both files, however short it is on this disk.
    seen, span = Counter(), .01
    while seen["between"] < CAUGHT or len(seen) < 3:
        require(sum(seen.values()) < TRIES, "every kind of kill")
        with root(full) as save:
            with party.server(app, save, ("party",), NAMES) as live:
                client = live.login(NAMES[1], ENTRIES+2)
                with dying(live.proc, span * rng.uniform(.5, 1.5)):
                    reply = attempt(client, "/play/craft", client.fields(client.rev, **BATCH))
            tidy(save)
            records = contents(save)
            kind = "after" if records[BRIAR] != full[BRIAR] else "between" if records[HALL] != full[HALL] else "before"
            seen[kind] += 1
            span *= 1.5 if kind == "before" or not seen["after"] else 1/1.5
            require(kind == "after" or not reply, "an answer is a promise")
            with guard(save), party.server(app, save, ("party",), NAMES) as live:
                count, _ = audit(save, [live.login(NAMES[0], 2)])
                require(count == [0, ENTRIES + (kind == "after"), *[0]*6], "no act is lost or doubled")


def run(app):
    rng = Random(1)
    siege(app, rng)
    cut(app, rng)
    # Two storms run to their end.
    return dict(members=len(NAMES), storms=STORMS+2, double_presses=2*PRESSES*(len(NAMES)-2), kills_between_files=CAUGHT)


if __name__ == "__main__":
    main(run, __doc__)
