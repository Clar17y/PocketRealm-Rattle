"""Linux stress check of the open connections. Run with python3 -B connection_stress.py BINARY ASSETS [--answers | --times].

Crowds of clients that send nothing, send slowly, stop halfway, never read their answer
or break off and come back all the time stand beside ordinary players of synthetic games.
Whoever behaves must not notice them. Every request happens once and in its order, the
rounds of a world boss stay on time, a killed game keeps what it has answered, and a game
without work sleeps. Everything printed was counted, but only what is the same on every
run.

--answers only prints the digest of a program and a digest of every byte of many answers.
answers.json keeps both for two programs. --times prints how long the page of an ordinary
player takes beside each crowd, how often a player who hesitates loses the place, how late
a round starts, and what an idle game costs. These numbers differ from run to run.
"""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from heapq import heappop, heappush
from itertools import count as numbers
import json
from os import sysconf
from pathlib import Path
from random import Random
import re
import select
import selectors
import socket
from statistics import median
from struct import pack
import subprocess
import sys
from time import monotonic, perf_counter, sleep, time_ns
from traceback import extract_tb
from unittest.mock import patch as replaced
from urllib.parse import urlencode

import friend_restart as party
from friend_restart import NOW, require
from boss_restart import RESUME, clock, playing
from boss_saves import BOSS_FILE, FIRST_WAIT, MINUTE, Original, deadline, decode, fought, remembered
from boss_stress import FIGHTERS, WATCHER, again, check_announced, dying, hardy, replay, storm
from compare import BROWSER, canonical, instance, server as solo
from journey_bench import checked_binary
from lifecycle import FORM, RECOVER, fixture

KINDS = ("silent", "slow", "half", "deaf", "hasty")
# More than the places of the program, so that every crowd also fills them.
CROWD, PLACES, PAGES = 150, 128, 25
# So often a player asks at most when the crowd takes the place before the request is there.
TRIES = 20
PATIENCE = 3
# A page or a round that waits for somebody else takes three seconds. This leaves room for a busy machine.
SOON = 1.5
REFUSED = re.compile(rb"HTTP/1\.1 400 Bad Request\r\n[^\0]+\r\n\r\nRequest refused")
SIZES, SAMPLES, SPENT, NEVER = (0, 1, 10, 60, 120, 400), 30, 20, 60
# Milliseconds between a connection and its request.
GAPS = (0, 5, 20, 50, 200)


# ---- A crowd is a process of its own, so that it takes no time from the client that measures.

def crowd(kind, size, port, path):
    """Keep this many connections open in the way of this kind. Whoever loses one comes back."""
    start = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n".encode("ascii")
    words = dict(silent=b"", slow=start, half=start[:-5], deaf=start + b"\r\n", hasty=b"")[kind]
    watch, seen, timers, serial = selectors.DefaultSelector(), Counter(came=0, refused=0, lost=0, odd=0), [], numbers()

    def later(seconds, sock=None):
        heappush(timers, (monotonic() + seconds, next(serial), sock))

    def enter():
        sock = socket.socket()
        sock.setblocking(False)
        if kind == "deaf":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2048)
        sock.connect_ex(("127.0.0.1", port))
        watch.register(sock, selectors.EVENT_WRITE, bytearray())

    def leave(sock):
        if sock.fileno() in watch.get_map():
            watch.unregister(sock)
        sock.close()

    def arrive(sock):
        if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR):
            # Nobody listens, because the game was killed.
            seen["lost"] += 1
            leave(sock)
            return later(.05)
        seen["came"] += 1
        sock.send(words)
        if kind == "hasty":
            # Every second one breaks its connection in the middle of a request.
            if seen["came"] % 2:
                sock.send(start[:-5])
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, pack("ii", 1, 0))
            leave(sock)
            return enter()
        if kind == "half":
            sock.shutdown(socket.SHUT_WR)
        if kind == "deaf":
            watch.unregister(sock)
            return later(1, sock)
        watch.modify(sock, selectors.EVENT_READ, bytearray())
        if kind == "slow":
            later(.1, sock)

    def hear(sock, got):
        try:
            data = sock.recv(4096)
        except OSError:
            data = b""
        if data:
            return got.extend(data)
        seen["refused" if REFUSED.fullmatch(got) else "odd" if got else "lost"] += 1
        leave(sock)
        enter()

    def tick(sock):
        if sock is None:
            enter()
        elif kind == "deaf":
            leave(sock)
            enter()
        elif sock.fileno() >= 0:
            try:
                sock.send(b"X")
            except OSError:
                return
            later(.1, sock)

    watch.register(sys.stdin, selectors.EVENT_READ)
    for _ in range(size):
        enter()
    began, told = monotonic(), False
    while True:
        # A program that serves one connection after the other never takes all of them in.
        if not told and (seen["came"] >= size or monotonic() > began + 1):
            print("ready", flush=True)
            told = True
        for key, _ in watch.select(.02):
            if key.fileobj is sys.stdin:
                return print(json.dumps(seen))
            try:
                if key.events == selectors.EVENT_WRITE:
                    arrive(key.fileobj)
                else:
                    hear(key.fileobj, key.data)
            except OSError:
                seen["lost"] += 1
                leave(key.fileobj)
                later(.05)
        while timers and timers[0][0] <= monotonic():
            tick(heappop(timers)[2])


@contextmanager
def beside(kind, size, port, app):
    """Do something while this crowd is there. Whoever is refused gets exactly the usual text.

    A crowd that comes back all the time also takes the place of a player who sends too long after connecting.
    Nothing has happened then, and the player asks again. An answer may take its time on a busy machine.
    """
    seen, frame = dict(again=0), party.frame
    if not size:
        yield seen
        return

    def insist(*args, **options):
        for _ in range(TRIES):
            status, headers, body = frame(*args, **{"timeout": NEVER, **options})
            if (status, body) != (400, b"Request refused"):
                break
            seen["again"] += 1
        return status, headers, body

    proc = subprocess.Popen([sys.executable, "-B", __file__, "--crowd", kind, str(size), str(port), picture(app)],
                            env={}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        require(proc.stdout.readline() == "ready\n", "the crowd is there")
        with replaced.object(party, "frame", insist):
            yield seen
    finally:
        try:
            seen.update(json.loads(proc.communicate(timeout=30)[0]))
        except subprocess.TimeoutExpired:
            proc.kill()
            raise
    require(seen["came"] and not seen["odd"], "the usual refusal")


def picture(app):
    """The largest picture, which is the longest answer that nobody has to sign in for."""
    largest = max(app[1].rglob("*.webp"), key=lambda p: (p.stat().st_size, p.name))
    return "/" + largest.relative_to(app[1]).as_posix()


# ---- One connection at a time

def connect(port, words=b""):
    sock = socket.create_connection(("127.0.0.1", port), timeout=2*PATIENCE)
    sock.sendall(words)
    return sock


def rest(sock):
    """Everything that this connection still brings."""
    data = bytearray()
    try:
        while part := sock.recv(1 << 16):
            data += part
    except ConnectionResetError:
        pass
    sock.close()
    return bytes(data)


def head(port, method, path, *headers):
    return "\r\n".join([f"{method} {path} HTTP/1.1", f"Host: 127.0.0.1:{port}", *headers, "", ""]).encode("ascii")


def form(port, path, *headers, body=b"", length=None, origin=None, media=FORM):
    return head(port, "POST", path, f"Origin: {origin or f'http://127.0.0.1:{port}'}", f"Content-Type: {media}",
                f"Content-Length: {len(body) if length is None else length}", *headers) + body


def questions(port, app):
    """Requests of a character without a session, and one for every reason to refuse one."""
    get = lambda path, *headers: head(port, "GET", path, *headers)
    for path in ("/", "/rest", "/characters", "/settings", "/api/v1/hp", "/api/v1/turns", "/style.css", picture(app),
                 "/nothing", "/nothing.webp", "/api/v1/nothing", "/play/rest", "/%2e%2e/realm.save"):
        yield get(path, *(f"{k}: {v}" for k, v in BROWSER.items()))
    yield get("/", f"Origin: http://127.0.0.1:{port}", "Cookie: anything", "Authorization: x", "Content-Length: 0")
    for method in ("PUT", "HEAD", "OPTIONS", "get", "G T", ""):
        yield head(port, method, "/")
    for path in ("", "*", "x", "//", "/a//b", "/#", "/\\", "/ x", "http://127.0.0.1/"):
        yield get(path)
    for headers in (["Host: 127.0.0.1"], ["Origin: null"], ["Origin: http://localhost"], ["Transfer-Encoding: chunked"],
                    ["Content-Length: 1"], ["Content-Length: x"], ["Content-Length: 0", "Content-Length: 0"], ["no colon"],
                    [": empty"], ["Tab\t: x"], ["Referer: a", "Referer: b"], ["X: \x01"], [f"X: {'y' * 16_400}"],
                    [f"X{i}: y" for i in range(63)], [f"X{i}: y" for i in range(64)]):
        yield get("/", *headers)
    yield get("/").replace(b"127.0.0.1", b"localhost")
    yield get("/").replace(b"Host", b"Most")
    yield get("/").replace(b"HTTP/1.1", b"HTTP/1.0")
    yield get("/").replace(b"\r\n", b"\n") + b"\r\n\r\n"
    yield get("/") + b"GET"
    rested = urlencode(dict(rev=0, pool=0, turns=1)).encode()
    yield form(port, "/play/rest", body=rested)
    yield form(port, "/play/rest", body=b"\xff")
    yield form(port, "/play/nothing", body=rested)
    yield form(port, "/play/rest", body=b"a" * 4096)
    for options in (dict(length=4097), dict(length=99_999_999_999), dict(origin="null"), dict(media="text/plain"),
                    dict(media=FORM + "; charset=utf-8"), dict(media=FORM + "; charset=latin-1"), dict(body=rested + b"&"),
                    dict(body=rested, length=len(rested) - 1)):
        yield form(port, "/play/rest", **options)
    yield form(port, "/play/rest", "Content-Encoding: gzip", body=rested)
    yield head(port, "POST", "/play/rest", f"Origin: http://127.0.0.1:{port}", f"Content-Type: {FORM}")
    yield head(port, "POST", "/play/rest", f"Content-Type: {FORM}", "Content-Length: 1") + b"a"


def answers(app):
    """Every byte of many answers, on a fixed clock. Only the port differs from run to run."""
    digest, codes = sha256(), Counter()
    with fixture() as save, solo(*app, save.parent, NOW) as port:
        for raw in questions(port, app):
            sock = connect(port, raw)
            said = rest(sock).replace(str(port).encode(), b"PORT")
            require(re.match(rb"HTTP/1\.1 [1-5]\d\d ", said), "a complete answer")
            codes[said[9:12].decode()] += 1
            digest.update(len(said).to_bytes(4, "big") + said)
    return dict(answers=sum(codes.values()), statuses=dict(sorted(codes.items())), sha256=digest.hexdigest(),
                binary_sha256=sha256(app[0].read_bytes()).hexdigest())


def refusals(socks, until):
    """When each of these connections was refused, in seconds from now, while something else goes on."""
    began, times, open_ = monotonic(), {}, dict(enumerate(socks))
    while open_ and monotonic() < began + until:
        yield times
        for sock in select.select(list(open_.values()), [], [], .02)[0]:
            i = next(i for i, s in open_.items() if s is sock)
            times[i] = monotonic() - began
            require(REFUSED.fullmatch(rest(open_.pop(i))), "the usual refusal")
    require(not open_, "everybody is refused in the end")
    yield times


def patience(app):
    """Three seconds for everybody, whether they send nothing, half of a request or a little at a time."""
    with fixture() as save, solo(*app, save.parent, NOW) as port:
        socks = [connect(port), connect(port, head(port, "GET", "/")[:-3]), connect(port, b"GET /")]
        pages = 0
        for times in refusals(socks, 2*PATIENCE):
            if 2 not in times:
                try:
                    socks[2].send(b"x")
                except OSError:
                    pass
            began = perf_counter()
            require(rest(connect(port, head(port, "GET", "/"))).startswith(b"HTTP/1.1 200 OK\r\n"), "an ordinary page")
            require(perf_counter() - began < SOON, "a page beside them")
            pages += 1
            sleep(.05)
        require(len(times) == 3 and all(PATIENCE - .1 < t < PATIENCE + SOON for t in times.values()), "three seconds")
        require(pages > 10, "pages all the time")
        return dict(patient=len(times))


def order(app):
    """Whoever is complete first is first, whoever came first. The other one has an old form."""
    with fixture() as save, solo(*app, save.parent, NOW) as port:
        raw = form(port, RECOVER, body=b"rev=0")
        slow = connect(port, raw[:-1])
        sleep(.2)
        require(b"HTTP/1.1 200 OK\r\n" in rest(connect(port, raw)), "the first complete form")
        slow.sendall(raw[-1:])
        require(b"<small>STALE_FORM</small>" in rest(slow), "the second complete form")
        # A connection that ends right after its request still counts, and only once.
        connect(port, form(port, "/play/rest", body=b"rev=1&pool=0&turns=1")).close()
        require(b"<small>STALE_FORM</small>" in rest(connect(port, form(port, "/play/rest", body=b"rev=1&pool=0&turns=1"))), "once")
        require(b"<span>Save 2</span>" in rest(connect(port, head(port, "GET", "/rest"))), "two changes")
    return dict(ordered=2)


def places(app):
    """More silent clients than places. The first ones make room for the later ones, and the last ones have their time."""
    with fixture() as save, solo(*app, save.parent, NOW) as port:
        socks = [connect(port) for _ in range(300)]
        early = {}
        for times in refusals(socks, 2*PATIENCE):
            early = {i for i, t in times.items() if t < PATIENCE - 1}
        require(early == set(range(300 - PLACES)), "the longest waiting ones made room")
        require(all(PATIENCE - .5 < times[i] < PATIENCE + SOON for i in range(300 - PLACES, 300)), "their whole time")
    return dict(made_room=len(early), stayed=300 - len(early))


# ---- Beside a crowd

def pages(app):
    """An ordinary member of a group opens pages and changes something beside every crowd."""
    count = 0

    def look(client):
        nonlocal count
        began = perf_counter()
        client.page(client.request("/"))
        require(perf_counter() - began < SOON, "a page beside a crowd")
        count += 1

    for kind in KINDS:
        with party.fixture() as save, party.server(app, save) as live, beside(kind, CROWD, live.port, app):
            client = live.login(party.A)
            for _ in range(PAGES):
                look(client)
            for rev in range(5):
                party.expect(client.request("/play/allocate", client.fields(1 + rev, attribute=1, points=1)), 200)
                client.rev += 1
                look(client)
    return dict(pages=count)


def besieged(app, source, rng):
    """Eight members sign up and change their minds at once beside a crowd, and the game is killed in the middle of it."""
    storms = 0
    for kind in KINDS:
        people = hardy()
        f = fought(1, 2, NOW + MINUTE)
        with playing(app, source, people, remembered(people, [f])) as game:
            now, span = deadline(f) - MINUTE, 0
            # The first storm shows how long one takes.
            for last in (True, False, False, False, True):
                with clock(now), party.server(app, game.save, RESUME, game.party.names) as live, \
                        beside(kind, CROWD, live.port, app):
                    clients = {actor: game.enter(live, actor) for actor in (*FIGHTERS, WATCHER)}
                    began = perf_counter()
                    with dying(live.proc, None if last else rng.random() * span):
                        taken = storm(f, clients, not last)
                    if last:
                        require(all(taken.values()), "everyone is answered")
                        span = perf_counter() - began
                again(app, game.save, now, not last)
                replay(game, taken, now)
                storms += 1
    return dict(storms=storms, kills=storms * 3 // 5)


def late(app, source, kind, size):
    """How many milliseconds after its time a round starts by itself on the real clock beside a crowd."""
    people = hardy()
    due = time_ns() // 1_000_000 + 2500
    f = fought(1, 2, due - FIRST_WAIT, queue=[[actor, 1, 100, 1, 100.0, 100.0, 0] for actor in (2, 5, 3)])
    with playing(app, source, people, remembered(people, [f])) as game, clock("live"), \
            party.server(app, game.save, RESUME, game.party.names) as live, beside(kind, size, live.port, app):
        before, file = game.party.files()[BOSS_FILE], game.save.with_name(BOSS_FILE)
        while (raw := file.read_bytes()) == before or decode(raw)[1]:
            require(time_ns() // 1_000_000 < due + 60_000, "the round starts")
            sleep(.01)
        record = decode(raw)[0]
        require(game.party.round(record["updated"]) is not None, "due for the original")
        check_announced(game, due + 60_000)
        return record["updated"] - due


def rounds(app, source):
    for kind in KINDS:
        # An idle game looks at the clock once a second.
        require(0 <= late(app, source, kind, CROWD) < 1000 * (1 + SOON), "a round on time")
    return dict(rounds=len(KINDS))


# ---- Nothing to do

def cost(pid, seconds):
    """Processor time in seconds, and how often this process woke up."""
    def now():
        fields = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
        woke = re.search(r"^voluntary_ctxt_switches:\s+(\d+)", Path(f"/proc/{pid}/status").read_text(), re.M)
        return (int(fields[11]) + int(fields[12])) / sysconf("SC_CLK_TCK"), int(woke[1])
    time, woke = now()
    sleep(seconds)
    return tuple(after - before for before, after in zip((time, woke), now()))


def idle(app):
    """A game that waits for its clients sleeps. Alone it never wakes, and a group looks once a second."""
    with fixture() as save, instance(*app, save.parent, NOW) as (port, proc):
        guests = [connect(port) for _ in range(100)]
        sleep(.3)
        alone = cost(proc.pid, 2)
        require(alone[0] <= .02 and alone[1] <= 1, "nothing happens")
        for guest in guests:
            guest.close()
    with party.fixture() as save, party.server(app, save) as live:
        sleep(.3)
        group = cost(live.proc.pid, 3)
        require(group[0] <= .05 and group[1] <= 5, "one look each second")
    return dict(idle=True)


def run(app):
    found = answers(app)
    # Later releases change their pages.
    del found["sha256"], found["binary_sha256"]
    for check in (patience, order, places, pages, idle):
        found |= check(app)
    with Original() as source:
        found |= besieged(app, source, Random(1)) | rounds(app, source)
    return found


# ---- Times, in whole milliseconds

def page_times(client):
    """Pages of an ordinary player, one after the other. A page that takes a minute is given up."""
    samples, began = [], monotonic()
    while len(samples) < SAMPLES and (not samples or monotonic() < began + SPENT):
        start = perf_counter()
        try:
            client.page(client.request("/", timeout=NEVER))
        except (TimeoutError, OSError):
            return None
        samples.append(1000 * (perf_counter() - start))
    return samples


def hesitant(app):
    """How many pages get no answer when their request comes so long after its connection, beside the crowd that changes fastest."""
    found = {}
    with fixture() as save, solo(*app, save.parent, NOW) as port, beside("hasty", CROWD, port, app):
        for gap in GAPS:
            found[gap] = 0
            for _ in range(SAMPLES):
                sock = connect(port)
                sleep(gap / 1000)
                sock.sendall(head(port, "GET", "/"))
                found[gap] += not rest(sock).startswith(b"HTTP/1.1 200 OK\r\n")
    return found


def times(app):
    digest = checked_binary(app[0])
    found = dict(binary_sha256=digest, crowds={}, late_rounds={})
    for kind in KINDS:
        table = found["crowds"][kind] = {}
        for size in SIZES:
            with party.fixture() as save, party.server(app, save) as live:
                client = live.login(party.A)
                with beside(kind, size, live.port, app) as seen:
                    samples = page_times(client)
            table[size] = dict(median=round(median(samples), 1), longest=round(max(samples), 1), pages=len(samples),
                               refused=seen["again"], connections=seen.get("came", 0)) if samples else f"over {NEVER} s"
            # A larger crowd only takes longer.
            if not samples or samples[0] > 1000 * SPENT:
                break
    found["refused_after_ms"] = hesitant(app)
    with Original() as source:
        for kind, size in ((KINDS[0], 0), *((kind, 60) for kind in KINDS)):
            found["late_rounds"][f"{size} {kind}"] = late(app, source, kind, size)
    with party.fixture() as save, party.server(app, save) as live:
        for size in (0, 100):
            guests = [connect(live.port) for _ in range(size)]
            time, woke = cost(live.proc.pid, 2.5)
            found[f"idle_beside_{size}"] = dict(processor_ms_per_second=round(400*time, 1), wakes_per_second=round(woke/2.5, 1))
            for guest in guests:
                guest.close()
        for kind in KINDS:
            with beside(kind, 400, live.port, app):
                sleep(3.5)
        memory = Path(f"/proc/{live.proc.pid}/status").read_text()
        found["largest_memory_kib"] = int(re.search(r"^VmHWM:\s+(\d+)", memory, re.M)[1])
    require(checked_binary(app[0]) == digest, "changed executable")
    return found


def main(args):
    modes = {"--answers": answers, "--times": times}
    if len(args) not in (2, 3) or len(args) == 3 and args[2] not in modes:
        sys.exit("usage: connection_stress.py BINARY ASSETS [--answers | --times]")
    try:
        print(canonical(modes.get(args[-1], run)(tuple(Path(arg).resolve(strict=True) for arg in args[:2]))))
    except Exception as exc:
        # Only lines of the checks, since a message could hold a page or a save.
        lines = [(Path(f.filename).resolve(), f.lineno) for f in extract_tb(exc.__traceback__)]
        lines = [f"{file.stem}:{line}" for file, line in lines if file.parent == Path(__file__).resolve().parent]
        sys.exit(f"{type(exc).__name__} at {', '.join(lines)}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--crowd"]:
        crowd(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        main(sys.argv[1:])
