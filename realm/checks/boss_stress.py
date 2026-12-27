"""Linux stress check of shared boss fights. Run with python3 -B boss_stress.py BINARY ASSETS.

Threads, slow senders and kills make every run different. The files must still
always hold what the pinned original says about the decisions that were taken,
each of them once, and none lost after its answer. Everything printed was
counted, but only what is the same on every run. Games are synthetic, in
private directories.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPException, HTTPResponse
from random import Random
import socket
from threading import Barrier, Timer
from time import perf_counter, sleep, time_ns
from urllib.parse import urlencode

import friend_restart as party
from friend_restart import NOW, expect, guard, require
from lifecycle import FORM
from mail_restart import verify
from boss_restart import GUARD, JOIN, RESUME, clock, place, playing, root, start
from chat_records import CHAT, announcements
from boss_saves import (BOSS_FILE, FIRST_WAIT, MINUTE, PEOPLE, Original, Party, deadline, decode, fought, hunter, main,
                        member_file, remembered)


FIGHTERS = range(1, 9)
WATCHER = 9
ROUNDS, STORMS, CHANGES = 5, 4, 6
# For a sign-up and for each round, so many games must die between two files, and some before and after.
# On a busy machine few kills hit that moment, and 500 were once too few.
CAUGHT, TRIES = 6, 5000
# An idle game looks once a second. The rest is room for a busy computer.
LATE = 5000


def hardy():
    """Eight members who hit softly and do not fall, and one who only watches."""
    return [*(hunter(name, level=60, stats=(30, 0, 0, 0, 0, 0), style=0, nodes=(56, 57, 54, 59, 60), rotation=GUARD,
                     turns=20_000) for name in PEOPLE), hunter("Iris", 1)]


def again(app, save, now, kills):
    """Start the game after so many kills. It finishes what was decided and removes the file it was writing."""
    def unfinished():
        return len(list(save.parent.glob(".realm.save.tmp.*")))

    require(unfinished() <= kills, "one file for each kill")
    start(app, save, now)
    require(not unfinished(), "nothing is left behind")


def attempt(client, fields, killed=True, path=JOIN):
    """The answer to one form, or None if the game was killed before it came."""
    try:
        return client.request(path, client.fields(**fields))
    except (OSError, HTTPException):
        if not killed:
            raise
        return None


def choice(f, now, then, edits=0):
    """The form of a member who has the first place and wants the second. Places are numbered as in the form."""
    return dict(rev=f["round"] + 1, fight=f["id"], row=2 + edits if edits else now) | (dict(auto=1) if then == 2 else {})


def storm(f, clients, killed):
    """Everyone signs up on three connections at once and then changes their mind again and again.

    Returns each member's answered choices in order. Only a killed game may leave something unanswered.
    """
    taken = {actor: [] for actor in FIGHTERS}
    jobs = [(actor, then) for actor in FIGHTERS if not place(f, actor) for then in (1, 2, 2)]
    gate = Barrier(max(1, len(jobs)), timeout=10)

    def sign(job):
        gate.wait()
        return attempt(clients[job[0]], choice(f, 0, job[1]), killed)

    def waver(actor):
        now = [place(f, actor), *taken[actor]][-1]
        edits = f.get("edits", {}).get(actor, 0)
        for i in range(CHANGES if now else 0):
            reply = attempt(clients[actor], choice(f, now, 3 - now, edits + i), killed)
            if not reply:
                break
            expect(reply, 200)
            now = 3 - now
            taken[actor].append(now)

    def watch(_):
        pages = set()
        try:
            for _ in range(CHANGES):
                pages.add(expect(clients[WATCHER].request("/bosses"), 200))
        except (OSError, HTTPException):
            if not killed:
                raise
        return pages
    with ThreadPoolExecutor(32) as pool:
        for (actor, then), reply in zip(jobs, pool.map(sign, jobs)):
            if reply and reply[0] == 200:
                require(not taken[actor], "one place for each member")
                taken[actor] = [then]
            elif reply:
                expect(reply, 409, "STALE_FORM")
        views = [pool.submit(watch, i) for i in range(2)]
        list(pool.map(waver, FIGHTERS))
        pages = set().union(*(view.result() for view in views))
        require(len(pages) == 1 or killed and not pages, "choices stay private")
    return taken


def replay(game, taken, now):
    """Take the same decisions in the model. The files tell their order and what an unanswered request did."""
    p = game.party
    f, record = p.fight(), decode(game.save.with_name(BOSS_FILE).read_bytes())[0]
    left = {}
    for actor, answered in taken.items():
        then, last = place(record["fights"][-1], actor), [place(f, actor), *answered][-1]
        require(then or not last, "an answered place is kept")
        left[actor] = answered + ([then] if then != last else [])

    def take(actor):
        require(p.join(actor, left[actor].pop(0) - 1, now) is None, "the original agrees")
    marks = {actor: record["standings"][actor-1][0] for actor in left if left[actor] and not place(f, actor)}
    for actor in sorted(marks, key=marks.get):
        # Free choices in between only need to come from somebody who has a place.
        while p.record["revision"] + 1 < marks[actor]:
            take(next(a for a in left if left[a] and place(f, a)))
        take(actor)
    for actor in left:
        while left[actor]:
            take(actor)
    p.steps[:] = [step for step in p.steps if step.news]
    game.check()


def siege(app, source, rng):
    """One fight through several rounds, with kills among all the requests and while rounds are resolved."""
    people = hardy()
    f = fought(1, 2, NOW + MINUTE)
    with playing(app, source, people, remembered(people, [f])) as game:
        span, aim, storms, steps = 0, Aim(rng), 0, []
        for _ in range(ROUNDS):
            now = deadline(f) - MINUTE
            # The first storm of the first round only shows how long one takes.
            for last in [True]*(not span) + [False]*STORMS + [True]:
                with clock(now), party.server(app, game.save, RESUME, game.party.names) as server:
                    clients = {actor: game.enter(server, actor) for actor in (*FIGHTERS, WATCHER)}
                    began = perf_counter()
                    with dying(server.proc, None if last else rng.random() * span):
                        taken = storm(f, clients, not last)
                    if last:
                        require(all(taken.values()), "everyone is answered")
                        span = perf_counter() - began
                again(app, game.save, now, not last)
                replay(game, taken, now)
                storms += 1
            now = deadline(f)
            game.party.settle(now)
            step = game.party.steps[-1]
            require(f["past"][-1]["alive"] == len(FIGHTERS), "nobody falls")
            steps.append(step)
            start(app, game.save, now)
            game.check()
        # Some rounds change no member. Then only the file of the bosses is written, and nothing lies between two files.
        several = [step for step in steps if step.changed]
        for i in range(ROUNDS):
            stopped(app, several[i % len(several)], aim)
        last = decode(game.save.with_name(BOSS_FILE).read_bytes())[0]["fights"][-1]
        return dict(fighters=len(last["sides"]), rounds=last["round"], storms=storms, kills_between_files=aim.hits)


@contextmanager
def dying(proc, delay):
    """Kill this game after a delay, whatever it is doing, or let it live."""
    if delay is None:
        yield
        return
    killer = Timer(delay, proc.kill)
    killer.start()
    yield
    killer.join()
    # A killed game ends only after the disk has answered it, and a busy disk takes seconds.
    proc.wait(timeout=party.SLOW)


class Aim:
    """Kill times that close in on the moment between two files, however short it is on this disk."""
    def __init__(self, rng):
        self.rng, self.span, self.seen, self.hits = rng, .01, Counter(), 0

    def missing(self):
        """Whether some kind of kill has not come yet."""
        require(sum(self.seen.values()) < TRIES, "every kind of kill")
        return self.seen["between"] < CAUGHT or len(self.seen) < 3

    def delay(self):
        return self.span * self.rng.uniform(.5, 1.5)

    def learn(self, save, step):
        """See what the first kill left."""
        raw = save.with_name(BOSS_FILE).read_bytes()
        self.saw("between" if decode(raw)[1] else "before" if raw == step.before[BOSS_FILE] else "after")

    def saw(self, kind):
        """Kill later until one comes after the decision, then close in on its start."""
        self.seen[kind] += 1
        # How many more it takes until all kinds have come differs from run to run.
        self.hits += kind == "between" and self.seen[kind] <= CAUGHT
        self.span *= 1.5 if kind == "before" or not self.seen["after"] else 1/1.5


def stopped(app, step, aim):
    """Kill a game while it starts with a due round, and again while it recovers. The round happens once."""
    aim.seen.clear()
    while aim.missing():
        with root(step.before) as save:
            for first in (True, False):
                with clock(step.at), party.process(app, save, RESUME) as proc, dying(proc, aim.delay()):
                    pass
                if first:
                    aim.learn(save, step)
            again(app, save, step.at, 2)
            # A kill can lose the optional announcement, never the round.
            expected = announcements(step.news, step.record["names"]) if save.with_name(CHAT).exists() else {}
            verify(save, step.after | expected)


def cut(app, source, rng):
    """Kill the game while it writes one sign-up. It happened or it did not, and an answer is a promise."""
    people, now, aim = hardy(), NOW + 2*MINUTE, Aim(rng)
    model = Party(source, people, remembered(people, [fought(1, 2, NOW + MINUTE)]))
    rev = people[0].base[0]
    require(model.join(1, 1, now) is None, "sign-up")
    step = model.steps[-1]
    while aim.missing():
        with root(step.before) as save:
            with clock(now), party.server(app, save, RESUME, model.names) as server:
                client = server.login(model.names[0], rev)
                with dying(server.proc, aim.delay()):
                    reply = attempt(client, dict(rev=1, fight=1, row=0, auto=1))
            aim.learn(save, step)
            again(app, save, now, 1)
            done = save.with_name(member_file(1)).read_bytes() == step.after[member_file(1)]
            verify(save, step.after if done else step.before)
            require(done or not reply, "an answer is a promise")
    return dict(kills_between_files=aim.hits)


def wire(client, fields):
    """A sign-up's bytes as a browser sends them."""
    body = urlencode(client.fields(**fields))
    host = f"127.0.0.1:{client.port}"
    head = (f"POST {client.base}{JOIN} HTTP/1.1", f"Host: {host}", f"Origin: http://{host}", f"Cookie: {client.cookie}",
            f"Content-Type: {FORM}", f"Content-Length: {len(body)}", "Connection: close")
    return ("\r\n".join(head) + "\r\n\r\n" + body).encode("ascii")


def deliver(port, *pieces, pause=.0005):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        for i, piece in enumerate(pieces):
            # A zero pause sends one byte at a time without yielding the CPU between bytes.
            if i and pause:
                sleep(pause)
            sock.sendall(piece)
        with HTTPResponse(sock) as response:
            response.begin()
            return response.status, response.headers, response.read()


def pieces(app, source):
    """A request means the same however it is cut, and a connection carries only one."""
    people = hardy()
    now = NOW + 2*MINUTE
    with playing(app, source, people, remembered(people, [fought(1, 2, NOW + MINUTE)])) as game, game.at(now):
        game.sign(1)
        client, f = game.client(1), game.party.fight()

        def toggle(send):
            then = 3 - place(f, 1)
            send(wire(client, choice(f, place(f, 1), then, f.get("edits", {}).get(1, 0))))
            require(game.party.join(1, then - 1, now) is None, "a free choice")
        size = len(wire(client, choice(f, 1, 2)))
        for end in range(1, size - len("&auto=1")):
            toggle(lambda raw: expect(deliver(client.port, raw[:end], raw[end:]), 200))
        toggle(lambda raw: expect(deliver(client.port, *(raw[i:i+1] for i in range(len(raw))), pause=0), 200))
        game.check()
        # Two at once are refused as one malformed request.
        one = wire(client, choice(f, place(f, 1), 3 - place(f, 1), f["edits"][1]))
        two = wire(client, choice(f, 3 - place(f, 1), place(f, 1), f["edits"][1] + 1))
        with guard(game.save):
            expect(deliver(client.port, one + two), 400)
            expect(deliver(client.port, one + b"GET / HTTP/1.1\r\n\r\n"), 400)

        def followed(raw):
            """The second request comes when the first is already being served."""
            with socket.create_connection(("127.0.0.1", client.port), timeout=5) as sock:
                sock.sendall(raw)
                sleep(.05)
                try:
                    sock.sendall(two)
                except OSError:
                    pass
        toggle(followed)
        toggle(lambda raw: client.request(JOIN, client.fields(**choice(f, place(f, 1), 3 - place(f, 1), f["edits"][1])), abandon=True))
        client.request("/bosses")


def crowded(app, source):
    """An overdue fight starts with the first sign-up. Whoever comes a moment later is asked again."""
    people = hardy()
    f = fought(1, 2, NOW + MINUTE)
    with playing(app, source, people, remembered(people, [f])) as game, game.at(deadline(f) + MINUTE):
        gate = Barrier(len(FIGHTERS), timeout=10)
        clients = [game.client(actor) for actor in FIGHTERS]

        def sign(client):
            gate.wait()
            return client.request(JOIN, client.fields(**choice(f, 0, 2)))
        with ThreadPoolExecutor(len(FIGHTERS)) as pool:
            replies = list(pool.map(sign, clients))
        codes = [reply[0] for reply in replies]
        require(sorted(codes) == [200] + [409]*7, "one of eight is first")
        winner = codes.index(200) + 1
        require(game.party.join(winner, 1, game.now) is None and game.party.round(game.now), "a round of one")
        clients[0].request("/bosses")
    return dict(competitors=len(codes), too_late=codes.count(409))


def check_announced(game, end):
    """The fight is written first. Give its notice the remainder of the same deadline."""
    while not game.save.with_name(CHAT).exists():
        require(time_ns() // 1_000_000 < end, "the round is announced")
        sleep(.02)
    game.check()


def unattended(app, source):
    """On the real clock a round starts by itself, whoever is connected and however slowly they send."""
    def idle(client, wait):
        """Nobody asks for anything."""

    def unfinished(client, wait):
        """A request that never ends."""
        with socket.create_connection(("127.0.0.1", client.port), timeout=10) as sock:
            sock.sendall(wire(client, choice(f, 0, 1))[:-1])
            sock.recv(1)

    def tardy(client, wait):
        """A sign-up for this round that is complete only after it."""
        raw = wire(client, choice(f, 0, 1))
        expect(deliver(client.port, raw[:100], raw[100:], pause=wait() + .2), 409, "STALE_FORM")
    rounds = 0
    for act in (idle, unfinished, tardy):
        people = hardy()
        due = time_ns() // 1_000_000 + 2000
        f = fought(1, 2, due - FIRST_WAIT, queue=[[actor, 1, 100, 1, 100.0, 100.0, 0] for actor in (2, 5, 3)])
        with playing(app, source, people, remembered(people, [f])) as game, clock("live"), \
                party.server(app, game.save, RESUME, game.party.names) as server:
            act(game.enter(server, 1), lambda: max(0, due - time_ns() // 1_000_000) / 1000)
            before, file = game.party.files()[BOSS_FILE], game.save.with_name(BOSS_FILE)
            while (raw := file.read_bytes()) == before or decode(raw)[1]:
                require(time_ns() // 1_000_000 < due + 2*LATE, "the round starts")
                sleep(.02)
            record = decode(raw)[0]
            require(due <= record["updated"] < due + LATE, "in time")
            require(game.party.round(record["updated"]) is not None, "due for the original")
            check_announced(game, due + 2*LATE)
            rounds += record["fights"][-1]["round"]
    return dict(real_time_rounds=rounds)


def run(app):
    rng, counted = Random(1), Counter()
    with Original() as source:
        pieces(app, source)
        for found in (crowded(app, source), cut(app, source, rng), siege(app, source, rng), unattended(app, source)):
            counted.update(found)
    return dict(counted)


if __name__ == "__main__":
    main(run)
