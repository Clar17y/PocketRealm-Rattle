"""The connection to the Redis of a shared world, with a small Redis that can have every bad day.

    link.py SERVER [NAME...]

Only for the closed box. bin/link_trial says single commands through the connections of the server.
"""
from contextlib import contextmanager
import queue
import re
import socket
import subprocess
import threading
import time

from check import eventually, run_tests

PASSWORD = "private-marker"
INFO = "# Server\r\nredis_version:{}\r\nredis_mode:standalone\r\n"


def bulk(text):
    if text is None:
        return b"$-1\r\n"
    data = text if isinstance(text, bytes) else str(text).encode()
    return b"$%d\r\n%s\r\n" % (len(data), data)


def listed(*items):
    return b"*%d\r\n" % len(items) + b"".join(item if item[:1] in (b":", b"*") else bulk(item) for item in items)


class Redis:
    """As much of a Redis as the server needs. `plan` gives the answers to the next commands of one name:
    bytes, a number of seconds to wait before what follows, 'close', or 'silence'."""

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
        return f"redis://127.0.0.1:{self.port}" if self.password is None else f"redis://:{self.password}@127.0.0.1:{self.port}"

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
                    words.append(file.read(size + 2)[:-2].decode())
                self.awake.wait()
                with self.lock:
                    self.said.append((number, words))
                    steps = self.plans[words[0]].pop(0) if self.plans.get(words[0]) else None
                    if steps is None:
                        if words[0] == "AUTH":
                            known = words[1:] == [self.password]
                            steps = [b"+OK\r\n" if known else b"-WRONGPASS invalid password " + words[1].encode() + b"\r\n"]
                        else:
                            steps = [self.answer(words, number, line) if known else b"-NOAUTH Authentication required.\r\n"]
                for step in steps:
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
        data = body if isinstance(body, bytes) else body.encode()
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
        if name == "EVAL":
            script, _, key, token = rest
            assert "GET" in script and "DEL" in script, script
            return b":%d\r\n" % (self.keys.get(key) == token and self.keys.pop(key) == token)
        if name == "PUBLISH":
            return b":%d\r\n" % self.publish(*rest)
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

    def __init__(self, url):
        self.process = subprocess.Popen(["./bin/link_trial"], env={"REDIS_URL": url}, stdin=subprocess.PIPE,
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


@contextmanager
def linked(url):
    one = Link(url)
    try:
        yield one
        one.process.stdin.close()
        assert one.process.wait(10) == 0
    finally:
        one.process.kill()
        one.process.wait(10)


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
    """An answer after the limit must not count for the next command."""
    with redis() as box, linked(box.url) as link:
        box.keys.update(a="A", b="B")
        box.plan("GET", .4, bulk("A"))
        taken, answer = link.say("ask 200 GET a")
        assert answer == "away" and 200 <= taken < 350, (answer, taken)
        # The first second after a failure costs nobody any time.
        taken, answer = link.say("ask 500 GET b")
        assert answer == "away" and taken < 50 and len(box.heard("GET")) == 1, (answer, taken)
        time.sleep(1.1)
        assert link("ask 500 GET b") == "'B'"
        assert link.notes == ["Redis is away. There was no answer in time.\n", "Redis is back.\n"], link.notes


def halves(_):
    """Whatever is no complete answer of a Redis ends the connection."""
    huge = b"$%d\r\n" % (1 << 20) + b"x" * (1 << 20) + b"\r\n"
    for name, steps in dict(half=(b"$5\r\nhe", "silence"), slow=(b"$5\r\n", *[b"h", .15] * 5), cut=(b"$5\r\nhe", "close"), closed=("close",),
                            strange=(b"HTTP/1.1 400 Bad Request\r\n\r\n",), newer=(b"_\r\n",), wrong=(b"$2\r\nhello\r\n",),
                            large=(b"$1048577\r\n",), long=(b"*3\r\n", huge, huge, huge), many=(b"*10001\r\n",),
                            deep=(b"*1\r\n" * 9 + b":1\r\n",), endless=(b"+" + b"x" * 20000,)).items():
        with redis() as box, linked(box.url) as link:
            box.keys["b"] = "B"
            box.plan("GET", *steps)
            taken, answer = link.say("ask 500 GET a")
            assert answer == "away" and taken < 700, (name, answer, taken)
            time.sleep(1.1)
            assert link("ask 500 GET b") == "'B'" and box.count == 2, (name, box.count)
    with redis() as box, linked(box.url) as link:
        box.keys["a"] = "x" * (1 << 20)
        assert link("ask 2000 GET a") == "'" + box.keys["a"] + "'"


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
        assert link.notes == ["A command to Redis failed. It refuses with the code ERR.\n"], link.notes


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
        assert "2 live messages may be missing" in "".join(link.notes) or link.notes.count("1 live messages may be missing on the other servers.\n") == 2, link.notes


def farewell(_):
    """What waits when the server stops gets one second."""
    with redis() as box, linked(box.url) as link:
        for i in range(3):
            box.plan("PUBLISH", .2, b":0\r\n")
            link(f"send PUBLISH a {i}")
        taken, _ = link.say("stop")
        assert len(box.heard("PUBLISH")) == 3 and 300 < taken < 900, (taken, box.heard())
    with redis() as box, linked(box.url) as link:
        assert link.say("stop")[0] < 100
    with redis() as box, linked(box.url) as link:
        box.awake.clear()
        link("send PUBLISH a 1")
        assert 900 < link.say("stop")[0] < 1200


def hearing(_):
    """The listening thread hands on what others say, and comes back after every break."""
    with redis() as box, linked(box.url) as link:
        link("listen room#* questions,chat")
        eventually(lambda: link.heard == ["joined"])
        assert box.heard("PSUBSCRIBE") == [["PSUBSCRIBE", "room#*"]] and box.heard("SUBSCRIBE") == [["SUBSCRIBE", "questions", "chat"]]
        for channel, body in (("room#1", "a"), ("chat", "b"), ("room#", ""), ("other", "x"), ("questions", "c"), ("room#1", "d")):
            link(f"send PUBLISH {channel} {body}")
        said = ["room#1 a", "chat b", "room# ", "questions c", "room#1 d"]
        eventually(lambda: link.heard[1:] == said)
        box.publish("chat", "x" * (1 << 20))
        eventually(lambda: link.heard[-1] == "chat " + "x" * (1 << 20))
        # Redis begins anew, says something strange, or something too long.
        for number, bad in enumerate((None, b"+OK\r\n", listed("message", "chat"), listed("message", "chat", "x" * (1 << 20) + "x")), 2):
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
        assert link.notes[-2:] == ["The other servers can't be heard. The connection broke, or its host and port don't answer as Redis does.\n",
                                   "The other servers are heard again.\n"], link.notes


TESTS = (answers, locks, notices, late, halves, surplus, refused, restart, patience, outage, farewell, hearing)


if __name__ == "__main__":
    run_tests(TESTS)
