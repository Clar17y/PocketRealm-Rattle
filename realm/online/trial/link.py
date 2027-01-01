"""The connection to the Redis of a shared world, with a small Redis that can have every bad day.

    link.py SERVER [NAME...]

Only for the closed box. bin/link_trial says single commands through the connections of the server.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from fnmatch import fnmatchcase
import json
import os
import queue
import re
import resource
import socket
import ssl
import subprocess
import threading
import time

import rows
from check import DATABASE, SECRET, eventually, newcomer, player, polling, port, put, run_tests, said, server, signed_in, standstill
from outside import certified

PASSWORD = "private-marker"
# The original removes its locks in the same way.
RELEASE = "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end"
INFO = "# Server\r\nredis_version:{}\r\nredis_mode:standalone\r\n"


def bulk(text):
    if text is None:
        return b"$-1\r\n"
    data = text if isinstance(text, bytes) else str(text).encode(errors="surrogateescape")
    return b"$%d\r\n%s\r\n" % (len(data), data)


def listed(*items):
    return b"*%d\r\n" % len(items) + b"".join(item if item[:1] in (b":", b"*") else bulk(item) for item in items)


class Redis:
    """As much of a Redis as the server needs. `plan` gives the steps of the next answer to one command:
    bytes, a number of seconds to wait, 'usual' for the right answer, 'close', or 'silence'."""

    def __init__(self, password=None, version="7.2.4", context=None):
        self.password, self.version, self.context = password, version, context
        self.lock, self.awake = threading.RLock(), threading.Event()
        self.awake.set()
        self.keys, self.plans, self.said, self.count = {}, {}, [], 0
        self.ears = {}
        self.port = 0
        self.open()

    def open(self):
        self.listener = socket.create_server(("127.0.0.1", self.port), backlog=64)
        self.port = self.listener.getsockname()[1]
        self.lines = {}
        threading.Thread(target=self.accept, args=(self.listener,), daemon=True).start()

    def close(self):
        # A thread that waits in accept() would keep the port.
        self.cut(self.listener)
        with self.lock:
            lines, self.lines = self.lines, {}
        for line in lines.values():
            self.cut(line)

    @staticmethod
    def cut(line):
        try:
            line.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        line.close()

    @property
    def url(self):
        login = "" if self.password is None else f":{self.password}@"
        return f"rediss://{login}localhost:{self.port}" if self.context else f"redis://{login}127.0.0.1:{self.port}"

    def plan(self, name, *steps):
        with self.lock:
            self.plans.setdefault(name, []).append(steps)

    def heard(self, name=None):
        with self.lock:
            return [words for _, words in self.said if name in (None, words[0])]

    def accept(self, listener):
        while True:
            try:
                line, _ = listener.accept()
            except OSError:
                return
            with self.lock:
                self.count += 1
                number = self.count
                self.lines[number] = line
            threading.Thread(target=self.serve, args=(number, line), daemon=True).start()

    def serve(self, number, line):
        try:
            self.awake.wait()
            if self.context:
                line = self.context.wrap_socket(line, server_side=True)
                with self.lock:
                    self.lines[number] = line
            file, known = line.makefile("rb"), self.password is None
            while head := file.readline():
                words = []
                for _ in range(int(head[1:])):
                    size = int(file.readline()[1:])
                    # Live messages are no text. This way their bytes come out again as they came in.
                    words.append(file.read(size + 2)[:-2].decode(errors="surrogateescape"))
                self.awake.wait()
                with self.lock:
                    self.said.append((number, words))
                    steps = self.plans[words[0]].pop(0) if self.plans.get(words[0]) else None
                    if steps is None:
                        if words[0] == "AUTH" and self.password is None:
                            steps = [b"-ERR AUTH <password> called without any password configured for the default user.\r\n"]
                        elif words[0] == "AUTH":
                            known = words[1:] == [self.password]
                            steps = [b"+OK\r\n" if known else b"-WRONGPASS invalid password " + words[1].encode() + b"\r\n"]
                        else:
                            steps = [self.answer(words, number, line) if known else b"-NOAUTH Authentication required.\r\n"]
                for step in steps:
                    if step == "usual":
                        with self.lock:
                            step = self.answer(words, number, line)
                    if step == "close":
                        return
                    if step == "silence":
                        self.asleep.wait()
                    elif isinstance(step, bytes):
                        line.sendall(step)
                    else:
                        time.sleep(step)
        except (OSError, ValueError):
            pass
        finally:
            with self.lock:
                self.lines.pop(number, None)
                self.ears.pop(number, None)
            self.cut(line)

    def publish(self, channel, body):
        """What another server says. The number of those who hear it."""
        data = body if isinstance(body, bytes) else body.encode(errors="surrogateescape")
        with self.lock:
            heard = [(line, name) for line, names in self.ears.values() for name in names
                     if channel == name or name.endswith("*") and channel.startswith(name[:-1])]
            for line, name in heard:
                line.sendall(listed("message", channel, data) if channel == name else listed("pmessage", name, channel, data))
        return len(heard)

    def answer(self, words, number, line):
        name, *rest = words
        if name in ("SUBSCRIBE", "PSUBSCRIBE"):
            names = self.ears.setdefault(number, (line, []))[1]
            confirmed = b""
            for one in rest:
                names.append(one)
                confirmed += listed(name.lower(), one, b":%d\r\n" % len(names))
            return confirmed
        if name == "PING" and number in self.ears:
            return listed("pong", "")
        if name == "PING":
            return b"+PONG\r\n"
        if name == "INFO":
            return bulk(INFO.format(self.version))
        if name == "GET":
            return bulk(self.keys.get(rest[0]))
        if name == "SET":
            if "NX" in rest and rest[0] in self.keys:
                return bulk(None)
            self.keys[rest[0]] = rest[1]
            return b"+OK\r\n"
        if name == "DEL":
            return b":%d\r\n" % sum(self.keys.pop(key, None) is not None for key in rest)
        if name == "EVAL" and rest[:2] == [RELEASE, "1"]:
            key, token = rest[2:]
            return b":%d\r\n" % (self.keys.get(key) == token and self.keys.pop(key) == token)
        if name == "PUBLISH":
            return b":%d\r\n" % self.publish(*rest)
        if name == "PUBSUB" and rest[0] == "CHANNELS":
            names = {one for _, names in self.ears.values() for one in names if not one.endswith("*")}
            return listed(*sorted(one for one in names if fnmatchcase(one, rest[1])))
        if name == "MGET":
            return listed(*[self.keys.get(key) or "" for key in rest])
        return b"-ERR unknown command '" + name.encode() + b"', with args beginning with: " + repr(rest).encode() + b"\r\n"

    asleep = threading.Event()


@contextmanager
def redis(**options):
    one = Redis(**options)
    try:
        yield one
    finally:
        one.awake.set()
        one.close()


class Link:
    """bin/link_trial, and what it says on stderr."""

    def __init__(self, url, **env):
        # faults.py names the deliberate fault to show, or none. The copy that has all of them is a program of its own.
        fault = {name: value for name, value in os.environ.items() if name == "TRIAL_FAULT"}
        self.process = subprocess.Popen(["./bin/faulty_link" if fault else "./bin/link_trial"], env={"REDIS_URL": url, **fault, **env}, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.answers, self.notes, self.heard = queue.Queue(), [], []
        threading.Thread(target=self.read, daemon=True).start()
        threading.Thread(target=lambda: self.notes.extend(self.process.stderr), daemon=True).start()
        assert self.answers.get(timeout=15) == "started", self.notes

    def read(self):
        for line in self.process.stdout:
            line = line.rstrip("\n")
            if line.startswith("> "):
                self.heard.append(line[2:])
            else:
                self.answers.put(line)

    def say(self, line):
        """The milliseconds and the answer."""
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()
        taken, answer = self.answers.get(timeout=30).split(" ", 1)
        return int(taken), answer

    def __call__(self, line):
        return self.say(line)[1]

    def noted(self, *lines):
        """These are all of its notes. They take a way of their own, so they can come a moment after the answer."""
        try:
            eventually(lambda: self.notes == [*lines], 2)
        except AssertionError:
            raise AssertionError(self.notes) from None


@contextmanager
def linked(url, **env):
    one = Link(url, **env)
    try:
        yield one
        one.process.stdin.close()
        assert one.process.wait(10) == 0
    finally:
        one.process.kill()
        one.process.wait(10)


def shared(box, **more):
    """The settings of a server that shares its world through this Redis."""
    return dict(SHARED_WORLD="1", REDIS_URL=box if isinstance(box, str) else box.url, ALLOW_INSECURE_REDIS="1") | more


def run(program, *words, before=None, **settings):
    """A program that ends by itself. None leaves a setting out."""
    env = {"PATH": "/usr/bin:/bin", "DATABASE_URL": DATABASE, "JWT_SECRET": SECRET, "PORT": "0", "ONLINE_TRIAL": "1", **settings}
    done = subprocess.run([program, *words], env={name: str(value) for name, value in env.items() if value is not None},
                          capture_output=True, text=True, timeout=30, preexec_fn=before)
    assert PASSWORD not in done.stdout + done.stderr, "a password in the log"
    return done


def rejected(program, expected, **settings):
    start = time.monotonic()
    done = run(program, **settings)
    assert done.returncode == 2 and expected in done.stderr and not done.stdout, (expected, done)
    return time.monotonic() - start


def settings(program):
    """A wrong setting is named, but its value isn't shown."""
    for value in ("", "yes", "2", " 1"):
        rejected(program, "SHARED_WORLD needs 0 or 1.", SHARED_WORLD=value)
    for url in (None, "", PASSWORD, f"http://{PASSWORD}", f"redis://{PASSWORD}@localhost", f"redis://game:{PASSWORD}@localhost",
                f"redis://:{PASSWORD}@localhost/1", f"rediss://:{PASSWORD}@localhost?x=1"):
        rejected(program, "REDIS_URL needs the form", **shared("", REDIS_URL=url))
    plain = f"redis://:{PASSWORD}@localhost"
    for allowed in (None, "0"):
        rejected(program, "REDIS_URL requires TLS", **shared(plain, ALLOW_INSECURE_REDIS=allowed))
    rejected(program, "ALLOW_INSECURE_REDIS needs 0 or 1.", **shared(plain, ALLOW_INSECURE_REDIS=PASSWORD))
    for name in ("SHARED_WORL", "SHARED_WORLDS", "SHAREDWORLD", "ALLOW_INSECURE_REDI"):
        rejected(program, "Unknown server setting.", **{name: PASSWORD})
    for name in ("REDIS_UR", "REDIS_URI", "ERDIS_URL", "redis_url"):
        rejected(program, "Unknown server setting.", SHARED_WORLD="1", **{name: PASSWORD})
    rejected(program, "No certificate can be for its host.", **shared("rediss://cache.1"))
    rejected(program, "Cannot read the trusted authorities", **shared("rediss://localhost", SSL_CERT_FILE="/nonexistent"))


def threads(app):
    return len(os.listdir(f"/proc/{app.process.pid}/task"))


def alone(program):
    """Without SHARED_WORLD=1 there is no connection and no thread, whatever the other settings say."""
    counts = []
    with redis() as box:
        for more in ({}, {"SHARED_WORLD": "0"}, {"REDIS_URL": box.url}, shared(box, SHARED_WORLD="0"),
                     {"REDIS_URI": box.url}, dict(SHARED_WORLD="0", REDIS_UR=box.url, redis_url=box.url),
                     dict(SHARED_WORLD="0", REDIS_URL="nonsense", ALLOW_INSECURE_REDIS="nonsense"), shared(box)):
            with server(program, log=subprocess.DEVNULL, **more) as app:
                put(player(1), 100)
                assert app.spend(player(1), 10)[0] == 200
                counts.append((threads(app), box.count))
    assert len(set(counts[:-1])) == 1 and counts[0][1] == 0 and counts[-1][0] > counts[0][0] and counts[-1][1] > 0, counts
    # The program that plays the recorded steps follows the same settings.
    with redis() as box, server(standstill(program), log=subprocess.DEVNULL, **shared(box)):
        assert box.heard("INFO")


def starting(program):
    """The start fails within ten seconds and says why."""
    def slow(url, expected):
        assert 9 < rejected(program, expected, **shared(url)) < 12

    def silent():
        with redis() as box:
            box.awake.clear()
            assert 9 < rejected(program, "There was no answer in time.", **shared(box)) < 12

    with ThreadPoolExecutor() as pool:
        # Without a name server the system looks for this name much longer than the start waits.
        waiting = [pool.submit(slow, f"redis://:{PASSWORD}@127.0.0.1:{port()}", "Nobody answers at its host and port"),
                   pool.submit(slow, f"redis://:{PASSWORD}@unknown.invalid", "Cannot use the Redis of REDIS_URL. "), pool.submit(silent)]
        for one in waiting:
            one.result()
    with redis(password="other") as box:
        # More patience would not help here.
        assert rejected(program, "It refuses the password with the code WRONGPASS.", **shared(box.url.replace("other", PASSWORD))) < 5
        rejected(program, "It wants a password.", **shared(box.url.replace(":other@", "")))
        for word in (b"+YES\r\n", b":1\r\n", b"$-1\r\n"):
            box.plan("AUTH", word)
            rejected(program, "The connection broke, or its host and port don't answer as Redis does.", **shared(box))
        assert {words[0] for words in box.heard()} == {"AUTH", "PING"}
    # Every thread that can ask needs a file more than in a server that is alone, and eight are for the rest.
    few = lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (45, 45))
    for more, needed in (({}, 50), (shared("redis://localhost"), 68)):
        rejected(program, f"The system allows too few open files. The server needs {needed}.", before=few, **more)
    with redis() as box:
        rejected(program, "It refuses the password with the code ERR.", **shared(box.url.replace("//", f"//default:{PASSWORD}@")))
        for name, word in (("PING", b"+OK\r\n"), ("PING", b"HTTP/1.1 400 Bad Request\r\n\r\n"), ("INFO", b"+OK\r\n"), ("INFO", bulk("no version"))):
            box.plan(name, word)
            rejected(program, "The connection broke, or its host and port don't answer as Redis does.", **shared(box))
        box.plan("INFO", f"-NOPERM {PASSWORD}\r\n".encode())
        rejected(program, "It refuses with the code NOPERM.", **shared(box))
        for version, shown in (("6.0.16", "6.0"), ("5.0.7", "5.0"), ("6.1.99", "6.1")):
            box.version = version
            rejected(program, f"It has version {shown}. The server needs 6.2 or newer.", **shared(box))
        # One that is just reading its data, and one that begins a moment later than the server.
        box.version = "6.2.0"
        for _ in range(2):
            box.plan("PING", b"-LOADING Redis is loading the dataset in memory\r\n")
        with server(program, log=subprocess.DEVNULL, **shared(box)):
            assert len(box.heard("PING")) >= 3
        box.close()
        threading.Timer(2, box.open).start()
        with server(program, log=subprocess.DEVNULL, **shared(box)):
            pass


def encrypted(path, certificate="valid", newest=ssl.TLSVersion.TLSv1_3):
    one = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    one.maximum_version = newest
    one.load_cert_chain(path / (certificate + ".crt"), path / "host.key")
    return one


def secure(program):
    """The password goes only to a server that proves its name with TLS 1.3."""
    with certified() as path:
        trusted = dict(ALLOW_INSECURE_REDIS="0", SSL_CERT_FILE=path / "issuer.crt")
        with redis(password=PASSWORD, context=encrypted(path)) as box:
            with server(program, log=subprocess.DEVNULL, **shared(box, **trusted)):
                assert [PASSWORD] in [words[1:] for words in box.heard("AUTH")]
            with linked(box.url, SSL_CERT_FILE=str(path / "issuer.crt")) as link:
                box.keys.update(a="A" * 100_000, b="B")
                before = box.count
                for _ in range(3):
                    assert link("ask 500 GET a") == "'" + "A" * 100_000 + "'" and link("ask 500 GET b") == "'B'"
                assert box.count == before
                box.plan("GET", bulk("A") + bulk("X"))
                assert link("ask 500 GET a") == "'A'" and link("ask 500 GET b") == "'B'" and box.count == before + 1
                box.close()
                box.open()
                assert link("ask 500 GET b") == "'B'" and not link.notes, link.notes
                box.plan("GET", .4, bulk("A"))
                taken, answer = link.say("ask 200 GET a")
                assert answer == "away" and 200 <= taken < 350, (answer, taken)
                time.sleep(1.1)
                assert link("ask 500 GET b") == "'B'"
        for certificate, newest, trust in (("other", ssl.TLSVersion.TLSv1_3, "issuer"), ("expired", ssl.TLSVersion.TLSv1_3, "issuer"),
                                           ("valid", ssl.TLSVersion.TLSv1_3, "other-ca"), ("valid", ssl.TLSVersion.TLSv1_2, "issuer")):
            with redis(password=PASSWORD, context=encrypted(path, certificate, newest)) as box:
                rejected(program, "The encryption failed.", **shared(box, **trusted | dict(SSL_CERT_FILE=path / (trust + ".crt"))))
                assert not box.heard(), (certificate, box.heard())
        with redis(password=PASSWORD) as box:
            rejected(program, "The encryption failed.", **shared(box.url.replace("redis://", "rediss://"), **trusted))


def checked(program):
    """`online check` also says whether Redis answers, and only in a shared world."""
    rows.load(rows.tables())
    passed = "Database check passed.\n"

    def check(**more):
        return run(program, "check", ALLOW_INSECURE_DATABASE="1", **more)

    with redis() as box:
        for more, first in (({}, ""), ({"REDIS_URL": box.url}, ""), (shared(box), "Redis 7.2 answers.\n")):
            done = check(**more)
            assert (done.returncode, done.stdout, done.stderr) == (0, first + passed, ""), done
        assert box.count == 1
        box.close()
        # Both results are shown, but only one of them is good.
        lost = check(**shared(box))
        assert (lost.returncode, lost.stdout) == (2, passed) and "Nobody answers at its host and port" in lost.stderr, lost


def playing(program):
    """A Redis that is away harms no ordinary action, and the server stops as usual."""
    with redis() as box:
        for away in (box.awake.clear, box.close):
            with server(program, log=subprocess.DEVNULL, **shared(box)) as app:
                away()
                for _ in range(3):
                    put(player(1), 100)
                    status, _, taken = app.spend(player(1), 10)
                    assert status == 200 and taken < 1, (status, taken)
                assert app.ask("GET", "/health/ready")[0] == 200
            box.awake.set()


def answers(_):
    """Every kind of answer, over one connection for one thread."""
    with redis() as box, linked(box.url) as link:
        assert link("ask 500 GET k") == "nothing"
        assert link("ask 500 SET k v") == "'OK'"
        assert link("ask 500 GET k") == "'v'"
        assert link("ask 500 MGET k k") == "['v', 'v']"
        assert link("ask 500 DEL k") == "1"
        assert box.count == 1, box.count


def locks(_):
    with redis() as box, linked(box.url) as first, linked(box.url) as second:
        assert first("lock boss_resolve:1 30") == "held" and second("lock boss_resolve:1 30") == "taken"
        name, key, token, *rest = box.heard("SET")[0]
        assert (key, rest) == ("boss_resolve:1", ["EX", "30", "NX"]) and re.fullmatch("[0-9a-f]{64}", token)
        assert first("unlock") == "free" and second("lock boss_resolve:1 30") == "held"
        assert box.heard("SET")[-1][2] != token and first("token") != first("token")


def notices(_):
    with redis() as box, linked(box.url) as link:
        sent = [f"PUBLISH a {i}" for i in range(200)] + ["DEL k", "PUBLISH b end"]
        for line in sent:
            assert link.say("send " + line)[0] < 100
        eventually(lambda: len(box.heard("PUBLISH")) == 201)
        assert [" ".join(words) for words in box.heard() if words[0] in ("PUBLISH", "DEL")] == sent


def late(_):
    """An answer after the limit must not count for the next command, neither before that one goes out nor while it waits."""
    for delay in (.4, 1.6):
        with redis() as box, linked(box.url) as link:
            box.keys.update(a="A", b="B")
            box.plan("GET", delay, "usual")
            taken, answer = link.say("ask 200 GET a")
            assert answer == "away" and 200 <= taken < 350, (answer, taken)
            # The first second after a failure costs nobody any time.
            taken, answer = link.say("ask 500 GET b")
            assert answer == "away" and taken < 50 and len(box.heard("GET")) == 1, (answer, taken)
            time.sleep(1.1)
            assert link("ask 1000 GET b") == "'B'"
            link.noted("Redis is away. There was no answer in time.\n", "Redis is back.\n")
    # Whoever had hardly any time says nothing about Redis, so nobody else has to rest.
    with redis() as box, linked(box.url) as link:
        box.keys["b"] = "B"
        box.plan("GET", .3, "usual")
        assert link("ask 50 GET a") == "away"
        answer = link("ask 500 GET b")
        assert answer == "'B'", f"a short question sent everybody to rest: {answer}"
        link.noted()


def halves(_):
    """Whatever is no complete answer of a Redis ends the connection. Only what may still become one costs time."""
    huge = b"$%d\r\n" % (1 << 20) + b"x" * (1 << 20) + b"\r\n"
    waits = dict(silent=("silence",), half=(b"$5\r\nhe", "silence"), slow=(b"$9\r\n", *[b"h", .1] * 9, b"\r\n"))
    ends = dict(cut=(b"$5\r\nhe", "close"), closed=("close",), strange=(b"HTTP/1.1 400 Bad Request\r\n\r\n",), newer=(b"_\r\n",),
                wrong=(b"$2\r\nhello\r\n",), large=(b"$1048577\r\n",), long=(b"*3\r\n", huge, huge, huge), many=(b"*10001\r\n",),
                deep=(b"*1\r\n" * 9,), endless=(b"+" + b"x" * 20000,))
    for name, steps in (waits | ends).items():
        with redis() as box, linked(box.url) as link:
            box.keys["b"] = "B"
            box.plan("GET", *steps)
            taken, answer = link.say("ask 500 GET a")
            assert answer == "away" and (450 < taken < 700 if name in waits else taken < 200), (name, answer, taken)
            time.sleep(1.1)
            assert link("ask 500 GET b") == "'B'" and box.count == 2, (name, box.count)
    with redis() as box, linked(box.url) as link:
        box.keys["a"] = "x" * (1 << 20)
        assert link("ask 2000 GET a") == "'" + box.keys["a"] + "'"


def greeting(program):
    """An extra OK at sign-in cannot grant a lock."""
    with redis(password=PASSWORD) as box, linked(box.url) as link:
        box.close()
        box.open()
        box.plan("AUTH", b"+OK\r\n+OK\r\n")
        assert link("lock boss_resolve:1 30") == "away", "a surplus OK granted a lock"
        assert not box.heard("SET")
    with redis() as box:
        box.plan("PING", b"+PONG\r\n" + bulk(INFO.format(box.version)))
        rejected(program, "The connection broke", **shared(box))
        assert not box.heard("INFO")


def surplus(_):
    """Redis says something more. The next command gets a new connection and not this answer."""
    for more in ([bulk("A") + bulk("X")], [bulk("A"), .05, bulk("X")], [bulk("A") + b"$1"]):
        with redis() as box, linked(box.url) as link:
            box.keys["b"] = "B"
            box.plan("GET", *more)
            assert link("ask 500 GET a") == "'A'"
            time.sleep(.2)
            assert link("ask 500 GET b") == "'B'" and box.count == 2, more


def refused(_):
    """Redis refuses one command. That is no outage, and nothing of what it repeats gets into the log."""
    with redis() as box, linked(box.url) as link:
        box.keys["b"] = "B"
        for _ in range(3):
            assert link("ask 500 WRITE private-key private-value") == "away"
            assert link("ask 500 GET b") == "'B'"
        link.noted("A command to Redis failed. It refuses with the code ERR.\n")


def unsaved(_):
    """A Redis that cannot save refuses to delete, but it still passes messages on. They don't wait for the keys."""
    no = b"-MISCONF Redis is configured to save RDB snapshots, but it's currently unable to persist to disk.\r\n"
    note = "A command to Redis failed. It refuses with the code MISCONF.\n"
    said = lambda box: [words[2] for words in box.heard("PUBLISH")]
    with redis() as box, linked(box.url) as link:
        # While the first message is on its way, the next three commands wait and then go out together.
        box.plan("PUBLISH", .3, "usual")
        for _ in range(2):
            box.plan("DEL", no)
        for line in ("PUBLISH a 1", "PUBLISH a 2", "DEL k", "PUBLISH a 3"):
            link("send " + line)
        eventually(lambda: said(box) == ["1", "2", "3"], 1)
        link("send DEL l")
        link("send PUBLISH a 4")
        try:
            eventually(lambda: said(box) == ["1", "2", "3", "4"], .5)
        except AssertionError:
            raise AssertionError("a message waits for refused keys", box.heard()) from None
        # The keys are tried again after 1 and 2 seconds, and nothing got lost.
        eventually(lambda: len(box.heard("DEL")) == 3, 5)
        assert box.heard("DEL") == [["DEL", "k"], ["DEL", "k", "l"], ["DEL", "k", "l"]], box.heard("DEL")
        link("send PUBLISH a 5")
        eventually(lambda: said(box) == ["1", "2", "3", "4", "5"], .5)
        link.noted(note)
    # Whoever stops tries the keys once more, but they don't keep it.
    with redis() as box, linked(box.url) as link:
        for _ in range(9):
            box.plan("DEL", no)
        link("send DEL k")
        eventually(lambda: box.heard("DEL"))
        time.sleep(.1)
        link("send PUBLISH a last")
        assert link.say("stop")[0] < 300 and said(box) == ["last"] and 2 <= len(box.heard("DEL")) <= 3, box.heard()


def restart(_):
    """A connection that ended while nobody used it costs nobody anything."""
    with redis() as box, linked(box.url) as link:
        box.keys["b"] = "B"
        assert link("together 4 500 GET b") == "'B' 'B' 'B' 'B'"
        box.close()
        box.open()
        assert link("together 4 500 GET b") == "'B' 'B' 'B' 'B'" and not link.notes, link.notes


def patience(_):
    """A refused connection, a silent Redis, and many who ask at once."""
    with redis() as box, linked(box.url) as link:
        box.awake.clear()
        for number in (1, 4):
            taken, answer = link.say(f"together {number} 500 GET b")
            assert set(answer.split(" ")) == {"away"} and 450 < taken < 700, (answer, taken)
            assert link.say("ask 500 GET b") == (0, "away")
            time.sleep(1.1)
        box.awake.set()
        assert link("ask 500 GET b") == "nothing"
        box.close()
        taken, answer = link.say("ask 500 GET b")
        assert answer == "away" and taken < 100, (answer, taken)
        link.noted("Redis is away. There was no answer in time.\n", "Redis is back.\n",
                   "Redis is away. Nobody answers at its host and port, or nobody knows the name of the host.\n")
    # A server that logs less says nothing about it.
    with redis() as box, linked(box.url, QUIET="1") as link:
        box.plan("GET", "close")
        assert link("ask 500 GET b") == "away" and not link.notes, link.notes


def outage(_):
    """Messages wait five seconds for Redis. Keys to delete wait longer, and each goes out once and first."""
    with redis() as box, linked(box.url) as link:
        box.close()
        link("send PUBLISH a old")
        link("send DEL k l")
        time.sleep(5.5)
        for line in ("PUBLISH a new", "DEL m k", "PUBLISH b new"):
            link("send " + line)
        box.said.clear()
        box.open()
        eventually(lambda: len(box.heard("PUBLISH")) == 2, 6)
        time.sleep(.3)
        assert box.heard() == [["DEL", "k", "l", "m"], ["PUBLISH", "a", "new"], ["PUBLISH", "b", "new"]], box.heard()
        # Nobody knows whether Redis has passed on the first of these.
        box.plan("PUBLISH", "close")
        link("send PUBLISH a once")
        link("send DEL k")
        eventually(lambda: ["DEL", "k"] in box.heard(), 4)
        assert box.heard("PUBLISH").count(["PUBLISH", "a", "once"]) == 1, box.heard()
        eventually(lambda: link.notes.count("Redis is back.\n") == 2)
        eventually(lambda: link.notes.count("1 live messages may be missing on the other servers.\n") == 2)


def farewell(_):
    """When the server stops, it listens to nobody any more, and what waits gets one second."""
    with redis() as box, linked(box.url) as link, ThreadPoolExecutor() as pool:
        link("listen room#* chat")
        eventually(lambda: link.heard == ["joined"])
        for i in range(3):
            box.plan("PUBLISH", .2, "usual")
            link(f"send PUBLISH a {i}")
        stopping = pool.submit(link.say, "stop")
        # An original waits for the answer of everybody who listens.
        eventually(lambda: not box.ears, .15)
        assert len(box.heard("PUBLISH")) < 3
        taken, _ = stopping.result()
        assert len(box.heard("PUBLISH")) == 3 and 300 < taken < 900, (taken, box.heard())
        time.sleep(.5)
        assert not box.ears and not link.notes, link.notes
    with redis() as box, linked(box.url) as link:
        assert link.say("stop")[0] < 100
    with redis() as box, linked(box.url) as link:
        box.awake.clear()
        link("send PUBLISH a 1")
        assert 900 < link.say("stop")[0] < 1200
    # Redis has come back while the sending thread rests.
    with redis() as box, linked(box.url) as link:
        box.close()
        link("send DEL k")
        time.sleep(1.5)
        box.open()
        time.sleep(.8)
        assert not box.heard("DEL") and link.say("stop")[0] < 100 and box.heard("DEL") == [["DEL", "k"]], box.heard()
    # Redis is well again, but everybody still rests after a failure. The last try doesn't.
    with redis() as box, linked(box.url) as link:
        box.plan("GET", "close")
        assert link("ask 500 GET b") == "away"
        link("send PUBLISH a early")
        time.sleep(.3)
        link("send PUBLISH a late")
        assert not box.heard("PUBLISH"), box.heard()
        taken, _ = link.say("stop")
        assert taken < 300 and box.heard("PUBLISH") == [["PUBLISH", "a", "early"], ["PUBLISH", "a", "late"]], \
            ("no last try during the rest", taken, box.heard())
    # The server stops during a try that fails. Only a try that begins after that is the last one.
    with redis() as box, linked(box.url) as link:
        box.plan("DEL", .3, "close")
        link("send DEL k")
        eventually(lambda: box.heard("DEL"))
        taken, _ = link.say("stop")
        assert taken < 600 and box.heard("DEL") == [["DEL", "k"]] * 2, ("no try after the stop", taken, box.heard())


def rejoining(_):
    """Nobody may begin to listen while the server stops."""
    with redis() as box, linked(box.url) as link:
        box.plan("PSUBSCRIBE", "close")
        link("listen room#* chat")
        eventually(lambda: link.notes)
        link("stop")
        time.sleep(.4)
        assert len(box.heard("PSUBSCRIBE")) == 1, "subscribed after stop"


def joining(_):
    """A listener already counts while the last confirmation is missing."""
    with redis() as box, linked(box.url) as link:
        box.plan("SUBSCRIBE", b"")
        link("listen room#* chat")
        eventually(lambda: box.heard("SUBSCRIBE"))
        assert box.ears and not link.heard
        link("stop")
        time.sleep(.2)
        assert not box.ears, "still listening during stop"


def stopping_chat(program, writing):
    """The answer from another website arrives during shutdown, in time to check its member."""
    with redis() as box, newcomer(program, "LastChat", **shared(box)) as (app, who, _, _):
        seat = signed_in(app, who)
        question = queue.Queue()
        publish = box.publish

        def peer(channel, body):
            count = publish(channel, body)
            if channel == "socket.io-request#/#" and "chat:zone:home" in body:
                question.put(json.loads(body))
                return count + 1
            return count

        box.publish = peer
        if writing:
            box.plan("SET", .3, "usual")
        assert polling(app, seat, said("chat:send", channelType="zone", channelId="zone:home", message="Farewell")) == "ok"
        if writing:
            eventually(lambda: any(key.startswith("chat:rl:") for _, key, *_ in box.heard("SET")))
            app.process.terminate()
        asked = question.get(timeout=4)
        if not writing:
            app.process.terminate()
        time.sleep(.15)
        answer = dict(requestId=asked["requestId"], sockets=[
            dict(id="other", rooms=["chat:zone:home"], data=dict(playerId=who)),
            dict(id="gone", rooms=["chat:zone:home"], data=dict(playerId="missing")),
        ])
        publish("socket.io-response#/#", json.dumps(answer))
        assert app.process.wait(10) == 0
        sent = [body for _, channel, body in box.heard("PUBLISH") if channel == "socket.io#/#other#"]
        assert len(sent) == 1 and "Farewell" in sent[0], "last chat lost during shutdown"
        assert not any(channel == "socket.io#/#gone#" for _, channel, _ in box.heard("PUBLISH"))


def last_chat(program):
    stopping_chat(program, False)
    stopping_chat(program, True)


def signs_out(channel, body):
    """Whether this notice ends the sessions of a player."""
    return "session:revoked" in body or (channel == "socket.io-request#/#" and json.loads(body)["type"] == 4)


def logout(program):
    """With healthy Redis both publications finish before logout succeeds."""
    with redis() as box, newcomer(program, "LastToken", **shared(box)) as (app, who, refresh, _):
        publish = box.publish
        acknowledged = []

        def peer(channel, body):
            if signs_out(channel, body):
                time.sleep(.1)
                acknowledged.append(channel)
            return publish(channel, body)

        box.publish = peer
        assert app.ask("POST", "/api/v1/auth/logout", body=refresh)[0] == 200
        assert acknowledged == [f"socket.io#/#{who}#", "socket.io-request#/#"], "early logout reply"
        # A retry has no refresh row and must not send another pair.
        assert app.ask("POST", "/api/v1/auth/logout", body=refresh)[0] == 200
        assert app.stop() == 0
        assert len(acknowledged) == 2, "duplicate logout"


def stalled_logout(program):
    """A rest delays both notices. A lost reply to the first delays only the second."""
    for command, delay in (("DEL", .3), ("PUBLISH", .6)):
        with redis() as box, newcomer(program, "SlowToken", **shared(box)) as (app, who, refresh, _):
            expected = [f"socket.io#/#{who}#", "socket.io-request#/#"]

            def orders():
                return [channel for _, channel, body in box.heard("PUBLISH") if signs_out(channel, body)]

            box.plan(command, delay, "usual")
            status, _, taken = app.ask("POST", "/api/v1/auth/logout", body=refresh)
            assert status == 200 and taken < 1, (status, taken)
            eventually(lambda: len(orders()) >= 2, message="lost logout during Redis rest")
            assert app.stop() == 0
            assert orders() == expected, "repeated logout after lost reply"


def hearing(_):
    """The listening thread hands on what others say, and comes back after every break."""
    with redis() as box, linked(box.url) as link:
        # What somebody says before all names are confirmed was said too early.
        box.plan("SUBSCRIBE", .5, "usual")
        link("listen room#* questions,chat")
        eventually(lambda: box.publish("room#1", "early"))
        box.publish("room#1", "early")
        time.sleep(.1)
        assert not link.heard, link.heard
        eventually(lambda: link.heard == ["joined"])
        assert box.heard("PSUBSCRIBE") == [["PSUBSCRIBE", "room#*"]] and box.heard("SUBSCRIBE") == [["SUBSCRIBE", "questions", "chat"]]
        for channel, body in (("room#1", "a"), ("chat", "b"), ("room#", ""), ("other", "x"), ("questions", "c"), ("room#1", "d")):
            link(f"send PUBLISH {channel} {body}")
        said = ["room#1 a", "chat b", "room# ", "questions c", "room#1 d"]
        eventually(lambda: link.heard[1:] == said)
        box.publish("chat", "x" * (8 << 20))
        eventually(lambda: link.heard[-1] == "chat " + "x" * (8 << 20))
        # Redis begins anew, says something strange, or something too long.
        for number, bad in enumerate((None, b"+OK\r\n", listed("message", "chat"), listed("message", "chat", "x" * (8 << 20) + "x")), 2):
            if bad is None:
                box.close()
                time.sleep(.5)
                box.open()
            else:
                box.said.clear()
                for line, _ in list(box.ears.values()):
                    try:
                        line.sendall(bad)
                    except OSError:
                        pass  # Nobody reads to the end of something that is too long.
            eventually(lambda: link.heard.count("joined") == number, 8)
            box.publish("room#2", str(number))
            eventually(lambda: link.heard[-1] == f"room#2 {number}")
        eventually(lambda: link.notes[-2:] == ["No messages come from Redis. The connection broke, or its host and port don't answer as Redis does.\n",
                                               "Messages come from Redis again.\n"])
    # An original waits for everybody who listens, so a connection that was given up must end before the next one works.
    with redis(password=PASSWORD) as box, linked(box.url) as link:
        link("listen room#* chat")
        eventually(lambda: link.heard == ["joined"])
        # Interrupt reconnects before registering a new socket could close the old handle for us.
        greetings = len(box.heard("AUTH"))
        for _ in range(9):
            box.plan("AUTH", "close")
        for line, _ in list(box.ears.values()):
            line.sendall(b"+OK\r\n")
        eventually(lambda: len(box.heard("AUTH")) > greetings)
        assert not box.ears, "a connection that was given up still listens"


def alive(_):
    """After 30 silent seconds every answer to a PING is a sign of life, also a refusal and also inside TLS."""
    no, long = b"-MISCONF Redis is unable to persist to disk.\r\n", "x" * 100_000
    first, second = listed("message", "chat", "first"), listed("message", "chat", long)

    def quiet(expected, *steps, **options):
        env = {"SSL_CERT_FILE": str(path / "issuer.crt")} if options else {}
        with redis(**options) as box, linked(box.url, **env) as link:
            link("listen room#* chat")
            eventually(lambda: link.heard == ["joined"])
            box.said.clear()
            box.plan("PING", *steps)
            # Linux can end such a long wait of a socket more than two seconds late.
            eventually(lambda: box.heard("PING"), 40)
            time.sleep(1.5)
            assert link.heard == ["joined", *expected] and not link.notes and len(box.ears) == 1, \
                ("the listener gave up a living connection", [line[:20] for line in link.heard], link.notes)

    with certified() as path, ThreadPoolExecutor() as pool:
        secret = dict(context=encrypted(path))
        waiting = [pool.submit(quiet, ["chat " + long], no, .3, second), pool.submit(quiet, ["chat first", "chat " + long], .3, first, no, .3, second),
                   pool.submit(quiet, ["chat first", "chat " + long], .3, first, "usual", .3, second, **secret),
                   pool.submit(quiet, ["chat " + long], no, .3, second, **secret)]
        for one in waiting:
            one.result()


def changed(_):
    """A password that no longer fits is no reason to ask for it with every request."""
    with redis(password="old") as box, linked(box.url) as link:
        box.password = "new"
        box.close()
        box.open()
        for _ in range(10):
            assert link("ask 500 GET b") == "away"
        assert len(box.heard("AUTH")) == 2, box.heard()
        link.noted("Redis is away. It refuses the password with the code WRONGPASS.\n")


def idle(_):
    """A minute in which nobody says anything costs two commands, and a connection that nobody uses ends."""
    with redis() as box, linked(box.url) as link:
        link("listen room#* chat")
        assert link("ask 500 GET b") == "nothing"
        eventually(lambda: link.heard == ["joined"])
        box.said.clear()
        time.sleep(55)
        assert len(box.lines) == 2, box.lines
        time.sleep(20)
        assert [words for number, words in box.said if number in box.ears] == [["PING"]] * 2 == box.heard(), box.said
        assert set(box.lines) == set(box.ears), (box.lines, box.ears)
        # Redis no longer answers there.
        box.said.clear()
        box.plan("PING", "silence")
        eventually(lambda: box.heard("PING"), 32)
        start = time.monotonic()
        eventually(lambda: link.heard == ["joined"] * 2, 8)
        assert 4 < time.monotonic() - start and link.notes[0] == "No messages come from Redis. There was no answer in time.\n", link.notes


def stubborn(_):
    """A Redis that ends every connection is asked again and again, but less and less often."""
    with redis() as box, linked(box.url) as link:
        for _ in range(9):
            box.plan("PSUBSCRIBE", "close")
        link("listen room#* chat")
        # After 0, 0.2, 0.6, 1.4 and 3 seconds.
        time.sleep(4)
        assert len(box.heard("PSUBSCRIBE")) == 5 and len(link.notes) == 1, (box.heard(), link.notes)
        box.plans.clear()
        eventually(lambda: link.heard == ["joined"], 4)
        # It has listened for a while, so the next break counts as the first one.
        time.sleep(5.2)
        box.close()
        box.open()
        eventually(lambda: link.heard == ["joined"] * 2, 1)


# The check command needs other rows than the trials before it.
TESTS = (settings, alone, starting, secure, playing, answers, locks, notices, late, halves, surplus, refused, unsaved, restart, patience,
         greeting, changed, outage, farewell, rejoining, joining, last_chat, logout, stalled_logout, hearing, stubborn, alive, idle, checked)


if __name__ == "__main__":
    run_tests(TESTS)
