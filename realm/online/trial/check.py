"""Ask the running server what many players at once would ask, and the database what became of it.

    check.py SERVER [NAME...]

Only for the closed box: DATABASE_URL names a PostgreSQL that nobody needs, with the original's tables,
`receipts.sql` and `players.sql`. PSQL is the command for its shell. SERVER is the program.
"""
from __future__ import annotations

import base64
import gzip
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import random
import select
import shlex
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit, urlunsplit

SECRET = "reference-fixture-only-do-not-use-outside-lab"
DATABASE = os.environ["DATABASE_URL"]
PSQL = [*shlex.split(os.environ.get("PSQL", "psql")), "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-d", DATABASE]


RECORDINGS = Path.cwd().parent / "tree/online/reference/recordings"


def standstill(program: str) -> str:
    return str(Path(program).absolute().with_name("standstill"))


def logs(log):
    return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode()


def eventually(test, seconds=6, *, interval=.02, message='condition timed out'):
    end = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < end, message
        time.sleep(interval)


def port():
    with socket.create_server(("127.0.0.1", 0)) as reserve:
        return reserve.getsockname()[1]


def recording(name):
    with gzip.open(RECORDINGS / (name + ".json.gz")) as file:
        return json.load(file)


def until(suite, name):
    changes = []
    for step in recording(suite)["steps"]:
        changes.extend(step.get("setup", []))
        if step["name"] == name:
            return changes, step
        changes.extend(step["rows"])
    raise ValueError(f"missing {suite}/{name}")


def player(i: int) -> str:
    return f"49b2bb4e-beef-4000-8000-{i:012}"


def dice(seed: int):
    """The draws of a request whose number ends with this seed. `standstill` and the yardstick deal them."""
    while True:
        seed = (seed * 1664525 + 1013904223) % 2**32
        yield seed / 2**32


def seeded(seed: int) -> str:
    """The number of a request that gets these draws."""
    return f"49b2bb4e-beef-4000-8000-0000{seed:08x}"


def token(who: str, secret: str = SECRET, **more) -> str:
    def part(value) -> str:
        raw = value if isinstance(value, bytes) else json.dumps(value, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    text = part({"alg": "HS256", "typ": "JWT"}) + "." + part({
        "accountId": "account", "playerId": who, "username": "Trial", "seasonId": None, "role": "player",
        "iat": 1_781_697_600, "exp": 4_000_000_000, **more})
    return text + "." + part(hmac.new(secret.encode(), text.encode(), hashlib.sha256).digest())


def sql(text: str) -> list[list[str]]:
    # No error shows the command, which has the password.
    try:
        done = subprocess.run([*PSQL, "-F", "\t"], input=text.encode(), capture_output=True, timeout=60)
    except subprocess.TimeoutExpired as late:
        raise subprocess.TimeoutExpired("psql", late.timeout) from None
    if done.returncode:
        raise RuntimeError(done.stderr.decode())
    return [line.split("\t") for line in done.stdout.decode().splitlines()]


class Session:
    """A connection of somebody else, who can hold rows."""

    def __init__(self):
        self.shell = subprocess.Popen([*PSQL], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)

    def send(self, text: str) -> None:
        self.shell.stdin.write(text + "\n")
        self.shell.stdin.flush()

    def ask(self, text: str) -> list[str]:
        self.send(text + "\n\\echo .")
        lines = []
        while (line := self.shell.stdout.readline().rstrip("\n")) != ".":
            if not line and self.shell.poll() is not None:
                raise RuntimeError(lines)
            lines.append(line)
        return lines

    def blocks(self) -> None:
        """Until somebody waits for a lock of this session."""
        pid, = self.ask("SELECT pg_backend_pid();")
        soon(f"SELECT count(*) FROM pg_stat_activity WHERE {int(pid)}=ANY(pg_blocking_pids(pid))", [["1"]])

    def close(self) -> None:
        self.shell.stdin.close()
        self.shell.wait(10)


class Proxy:
    """Stands between the server and the database and cuts one connection at its COMMIT, or all of them.

    After `saved` and `unsaved` the other connections stay, and nobody gets a new one to ask how it ended.
    `(PLAYER, N)` cuts the connection of this player's next action with its packet N. The database still gets it."""

    def __init__(self):
        self.to = urlsplit(DATABASE)
        self.listener = socket.create_server(("127.0.0.1", 0), backlog=64)
        self.plan, self.open = None, []
        self.probes = 0
        self.lock = threading.Lock()
        threading.Thread(target=self.enter, daemon=True).start()

    @property
    def url(self) -> str:
        port = self.listener.getsockname()[1]
        return urlunsplit(self.to._replace(netloc=f"{self.to.username}:{self.to.password}@127.0.0.1:{port}"))

    def enter(self) -> None:
        while True:
            near, _ = self.listener.accept()
            if self.plan == "closed":
                near.close()
                continue
            far = socket.create_connection((self.to.hostname, self.to.port))
            with self.lock:
                self.open += [near, far]
            threading.Thread(target=self.up, args=(near, far), daemon=True).start()
            threading.Thread(target=self.down, args=(far, near), daemon=True).start()

    def up(self, near, far) -> None:
        packet, first = 0, b""
        while data := self.read(near):
            plan = None
            packet += 1
            if b"BEGIN ISOLATION LEVEL READ COMMITTED" in data:
                # This packet also names the players that the action locks.
                packet, first = 1, data
            if b"ON CONFLICT(action) DO NOTHING RETURNING" in data:
                self.probes += 1
            if b"COMMIT\0" in data:
                with self.lock:
                    if self.plan in ("before", "after", "late", "gone", "saved", "unsaved"):
                        plan, self.plan = self.plan, "closed" if self.plan in ("gone", "saved", "unsaved") else None
            if isinstance(self.plan, tuple) and packet == self.plan[1] and self.plan[0].encode() in first:
                plan, self.plan = self.plan, None
            if b"COMMIT\0" in data or b"ROLLBACK\0" in data:
                first = b""
            if not plan:
                self.write(far, data)
                continue
            self.cut(near)
            if plan == "late":
                time.sleep(1.5)
            if plan not in ("before", "unsaved"):
                self.write(far, data)
                time.sleep(0.3)
            if plan == "gone":
                self.cut(*self.open)
            break
        self.cut(near, far)

    def down(self, far, near) -> None:
        while data := self.read(far):
            self.write(near, data)
        self.cut(near, far)

    @staticmethod
    def read(stream) -> bytes:
        try:
            return stream.recv(65536)
        except OSError:
            return b""

    @staticmethod
    def write(stream, data) -> None:
        try:
            stream.sendall(data)
        except OSError:
            pass

    @staticmethod
    def cut(*streams) -> None:
        for stream in streams:
            try:
                stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Server:
    def __init__(self, program: str, url: str = DATABASE, log=None, **settings):
        env = {"PATH": "/usr/bin:/bin", "DATABASE_URL": url, "JWT_SECRET": SECRET, "PORT": "0", "ONLINE_TRIAL": "1", **{k: str(v) for k, v in settings.items()}}
        if program in ("./bin/faulty", standstill("./bin/faulty")):
            env["TRIAL_FAULT"] = os.environ["TRIAL_FAULT"]
        # The server gets its own place in the file. Otherwise a trial that reads from the start moves where it writes.
        own = open(f"/proc/self/fd/{log.fileno()}", "ab") if hasattr(log, "fileno") else None
        self.process = subprocess.Popen([program], env=env, stdout=subprocess.PIPE, stderr=own or log, text=True)
        if own:
            own.close()
        # Quiet levels omit the listener line. The caller supplies a port in that case.
        self.port = int(env["PORT"])
        if not self.port:
            if not select.select([self.process.stdout], [], [], 30)[0]:
                self.process.kill()
                self.process.wait(10)
                raise AssertionError("missing listener line")
            self.port = int(self.process.stdout.readline().rsplit(":", 1)[1].rstrip(".\n"))
        self.tokens = {}

    def send(self, method: str, path: str, who: str | None = None, body=None, timeout: float = 60, headers=()):
        start = time.monotonic()
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        sent = dict(headers)
        if who:
            sent["authorization"] = "Bearer " + self.tokens.setdefault(who, token(who))
        if body is not None:
            sent["content-type"] = "application/json"
        connection.request(method, path, None if body is None else json.dumps(body), sent)
        return connection, start

    def answer(self, connection, start: float):
        answer = connection.getresponse()
        text = answer.read()
        self.headers = answer.headers
        connection.close()
        body = text.decode() if text.startswith(b"<!DOCTYPE") else json.loads(text) if text else None
        return answer.status, body, time.monotonic() - start

    def ask(self, method: str, path: str, *more, **options):
        """The status, the JSON and the seconds that it took."""
        return self.answer(*self.send(method, path, *more, **options))

    def arrive(self, pool, *what):
        """Sends a request and comes back when it waits on the board. One thread of the server reads all requests
        in the order of their arrival, so it has passed this one on before it answers the next."""
        sent = self.send(*what)
        assert self.ask("GET", "/health/live")[0] == 200
        return pool.submit(self.answer, *sent)

    def spend(self, who: str, amount: int, **more):
        return self.ask("POST", "/api/v1/turns/spend", who, {"amount": amount}, **more)

    def ready(self, wanted: int = 200, seconds: float = 15) -> float:
        start = time.monotonic()
        while time.monotonic() < start + seconds:
            try:
                if self.ask("GET", "/health/ready")[0] == wanted:
                    return time.monotonic() - start
            except ConnectionRefusedError:
                if self.process.poll() is not None:
                    raise
            time.sleep(0.02)
        raise AssertionError(f"/health/ready is not {wanted}")

    def stop(self) -> int:
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
        return self.process.wait(40)


def reset(conn):
    """Close a connection so that its server can no longer answer. After an ordinary close it still could."""
    conn.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    conn.close()


@contextmanager
def started(program: str, url: str = DATABASE, **settings):
    """A server that is gone afterwards, whatever becomes of the trial."""
    one = Server(program, url, **settings)
    try:
        one.ready()
        yield one
    finally:
        if one.process.poll() is None:
            one.process.kill()
            one.process.wait(10)


@contextmanager
def server(program: str, url: str = DATABASE, **settings):
    with started(program, url, **settings) as one:
        yield one
        assert one.stop() == 0, "the server did not stop cleanly"


def ids(players):
    return ",".join("'" + who.replace("'", "''") + "'" for who in players)


def put_many(players, turns: int, progress: int = 0, last: str = "now() AT TIME ZONE 'UTC'") -> None:
    changed = sql(f"""UPDATE turn_banks SET current_turns = {turns}, regen_progress = {progress}, last_regen_at = {last}
                     WHERE player_id IN ({ids(players)}) RETURNING player_id;""")
    assert sorted(row[0] for row in changed) == sorted(players)


def put(who: str, turns: int, progress: int = 0, last: str = "now() AT TIME ZONE 'UTC'") -> None:
    put_many([who], turns, progress, last)


def turns_many(players):
    rows = sql(f"SELECT player_id,current_turns FROM turn_banks WHERE player_id IN ({ids(players)});")
    assert sorted(who for who, _ in rows) == sorted(players)
    return {who: int(value) for who, value in rows}


def turns(who: str) -> int:
    return turns_many([who])[who]


def receipts() -> int:
    return int(sql("SELECT count(*) FROM rattle.receipts;")[0][0])


def waits(who_waits: int = 1) -> None:
    """Until so many sessions wait for a lock."""
    for _ in range(500):
        if int(sql("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock';")[0][0]) >= who_waits:
            return
        time.sleep(0.01)
    raise AssertionError("nobody waits")


@contextmanager
def held(rows_of):
    """Somebody else keeps these rows during the block."""
    holder = Session()
    try:
        holder.ask(f"BEGIN; SELECT 1 FROM {rows_of} FOR NO KEY UPDATE;")
        yield
    finally:
        holder.ask("ROLLBACK;")
        holder.close()


def contend(lock, first, second):
    """Hold the resource until both requests are waiting, directly or behind each other."""
    with ThreadPoolExecutor(2) as pool:
        with closing(Session()) as holder:
            holder.ask(f"BEGIN; {lock};")
            pid, = holder.ask("SELECT pg_backend_pid();")
            jobs = pool.submit(first), pool.submit(second)
            soon(f"""WITH RECURSIVE blocked(pid) AS (
                        SELECT {int(pid)} UNION
                        SELECT a.pid FROM pg_stat_activity a JOIN blocked b ON b.pid = ANY(pg_blocking_pids(a.pid))
                        WHERE a.datname=current_database() AND a.wait_event_type='Lock'
                     ) SELECT count(*)-1 FROM blocked""", [["2"]], seconds=5)
            assert not any(job.done() for job in jobs)
            holder.ask("ROLLBACK;")
        return tuple(job.result() for job in jobs)


# The original's rule, written again from its TypeScript.
def snapshot(stored, progress, elapsed_ms, rate, cap):
    if stored >= cap:
        return cap, 0
    total = min(stored * 100 + progress + elapsed_ms // 1000 * rate, cap * 100)
    whole = total // 100
    return whole, 0 if whole >= cap else total - whole * 100


def left(current, rate, cap, progress):
    return None if current >= cap else -(-(cap * 100 - current * 100 - progress) // rate) * 1000


def health(program):
    with server(program) as s:
        assert s.ask("GET", "/health/live")[:2] == (200, {"status": "ok"})
        assert s.ask("GET", "/health/ready")[:2] == (200, {"status": "ok"})
        status, page, _ = s.ask("GET", "/nothing?test=a")
        assert status == 404 and "<pre>Cannot GET /nothing</pre>" in page
        assert s.headers["content-type"] == "text/html; charset=utf-8" and s.headers["etag"] is None
        assert s.headers["content-security-policy"] == "default-src 'none'"
        status, body, _ = s.ask("GET", "/api/v1/turns", headers={"x-request-id": "00000000-0000-4000-8000-0000000000ab"})
        assert (status, body["error"]["code"], body["error"]["requestId"]) == (401, "UNAUTHORIZED", "00000000-0000-4000-8000-0000000000ab")
        for bad in (token(player(1), "x" * 40), token(player(1), exp=1), "a.b.c", ""):
            assert s.ask("GET", "/api/v1/turns", headers={"authorization": "Bearer " + bad})[1]["error"]["code"] in ("INVALID_TOKEN", "UNAUTHORIZED")
        assert s.ask("GET", "/api/v1/turns", "nobody")[1]["error"]["code"] == "NOT_FOUND"
        assert s.spend("nobody", 1)[1]["error"]["code"] == "NOT_FOUND"
        for bad in ({}, {"amount": 1.5}, {"amount": "1"}, {"amount": -1}, []):
            assert s.ask("POST", "/api/v1/turns/spend", player(1), bad)[1]["error"]["code"] == "VALIDATION_ERROR"
        # Without the payment and Discord settings the server hides these routes.
        for route in json.loads((RECORDINGS / "routes.json").read_text())["excluded"]:
            method, path = route.split(" ")
            assert s.ask(method, path, player(1))[:2] == (404, page.replace("GET /nothing", route)), route


def database_check(program):
    """What `online check` says about the rows, line by line, and how it ends."""
    run = subprocess.run([program, "check"], env=dict(os.environ, DATABASE_URL=DATABASE, ALLOW_INSECURE_DATABASE="1"),
                         capture_output=True, text=True, timeout=60)
    return run.returncode, run.stdout.splitlines()


def rules(program):
    """The answers and the rows are those of the original's rule, with a clock that stands still."""
    now, chance = 1_781_697_600_000, random.Random(7)
    program = standstill(program)
    # Nobody can start it by accident where people play.
    elsewhere = urlunsplit(urlsplit(DATABASE)._replace(path="/postgres"))
    refused = subprocess.run([program], env={"DATABASE_URL": elsewhere, "JWT_SECRET": SECRET, "PORT": "0"}, capture_output=True, timeout=10)
    assert refused.returncode == 2 and b"database of this name" in refused.stderr, refused
    with server(program) as s:
        for round_ in range(300):
            i = chance.randrange(1, 1001)
            rate, cap = (110, 95_040) if i % 2 == 0 else (100, 64_800)
            stored = chance.choice([0, 9, chance.randrange(cap), cap - 1, cap, cap + 1, 95_040, 200_000])
            progress = chance.choice([0, 99, chance.randrange(100)])
            elapsed = chance.choice([0, 999, 1_000, chance.randrange(90_000_000), 31_536_001_000, chance.randrange(10 ** 12)])
            put(player(i), stored, progress, f"TIMESTAMP 'epoch' + {now - elapsed} * INTERVAL '1 ms'")
            current, part = snapshot(stored, progress, elapsed, rate, cap)
            status, body, _ = s.ask("GET", "/api/v1/turns", player(i), headers={"x-forwarded-for": f"10.0.{i // 256}.{i % 256}"})
            assert status == 200 and (body["currentTurns"], body["timeToCapMs"]) == (current, left(current, rate, cap, part)), (stored, progress, elapsed, body)
            amount = chance.choice([1, 100, current, current + 1, 10 ** 9, chance.randrange(1, 70_000)]) or 1
            status, body, _ = s.spend(player(i), amount)
            after = sql(f"SELECT current_turns, regen_progress, (extract(epoch FROM last_regen_at) * 1000)::bigint FROM turn_banks WHERE player_id = '{player(i)}';")[0]
            if amount > current:
                assert (status, body["error"]["code"]) == (400, "INSUFFICIENT_TURNS")
                assert after == [str(stored), str(progress), str(now - elapsed)]
                continue
            free = snapshot(0, progress, elapsed, rate, 2 ** 53)[1]
            assert status == 200 and body == {"previousTurns": current, "spent": amount, "currentTurns": current - amount,
                                              "lastRegenAt": "2026-06-17T12:00:00.000Z", "timeToCapMs": left(current - amount, rate, cap, free)}, body
            assert after == [str(current - amount), str(free), str(now)], (after, free)


def strangers(program):
    """Nobody waits for another player, not even if that one sends more requests than there are workers."""
    a, b = player(11), player(13)
    put_many([a, b], 1000)
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(32) as pool:
        holder = Session()
        holder.ask(f"BEGIN; SELECT 1 FROM players WHERE id = '{a}' FOR NO KEY UPDATE;")
        blocked = [pool.submit(s.spend, a, 1) for _ in range(20)]
        waits()
        time.sleep(0.2)
        others = [s.spend(b, 1) for _ in range(50)]
        slowest = max(seconds for _, _, seconds in others)
        assert all(status == 200 for status, _, _ in others) and slowest < 1, slowest
        assert not any(one.done() for one in blocked)
        reads = s.ask("GET", "/api/v1/turns", b)[2]
        holder.ask("COMMIT;")
        assert [one.result()[0] for one in blocked] == [200] * 20
        assert max(one.result()[2] for one in blocked) > 0.2
        holder.close()
        print(f"  while one player waited, 50 actions of another took at most {slowest * 1000:.0f} ms, a read {reads * 1000:.0f} ms")
    assert turns(a) in range(980, 990) and turns(b) in range(950, 960)


def alone(program):
    """Two actions of one player follow each other, also through two servers."""
    a = player(21)
    with server(program) as s, server(program) as t, ThreadPoolExecutor(32) as pool:
        for round_ in range(40):
            put(a, 9, 0, "now() AT TIME ZONE 'UTC' + INTERVAL '1 hour'")
            both = [pool.submit(one.spend, a, 7) for one in ((s, s), (s, t))[round_ % 2]]
            answers = sorted(one.result()[0] for one in both)
            assert answers == [200, 400], answers
            assert turns(a) == 2
        # Nobody gets turns back while the last change lies in the future.
        put(a, 5000, 0, "now() AT TIME ZONE 'UTC' + INTERVAL '1 hour'")
        before = receipts()
        many = [pool.submit((s, t)[i % 2].spend, a, 1 + i % 3) for i in range(300)]
        spent = sum(one.result()[1]["spent"] for one in many)
        # The first action has set the clock back to the present. Since then there is one turn for each second.
        assert 5000 - spent <= turns(a) <= 5000 - spent + 60, (spent, turns(a))
        assert receipts() == before + 300
        totals = sorted((one.result()[1]["previousTurns"], one.result()[1]["currentTurns"]) for one in many)
        assert all(low[0] >= low[1] for low in totals) and len({low[0] for low in totals}) > 250


def lost(program):
    """The connection breaks at the COMMIT: before it arrives, after it, and long before it is over."""
    a, proxy = player(31), Proxy()
    with server(program, proxy.url, WORKERS=2) as s:
        for plan in ("before", "after", "late"):
            for amount in (3, 5):
                put(a, 1000)
                before = receipts()
                proxy.plan = plan
                status, body, seconds = s.spend(a, amount)
                assert proxy.plan is None, "no connection was cut"
                assert status == 200 and body["spent"] == amount, body
                assert body["currentTurns"] == body["previousTurns"] - amount
                assert 1000 - amount <= turns(a) <= 1000 - amount + 5 and receipts() == before + 1, (plan, turns(a), receipts() - before)
            print(f"  cut {plan} the COMMIT: one action, one receipt, {seconds * 1000:.0f} ms")


def killed(program):
    """The database ends the connection while it works on the COMMIT, which then has never happened."""
    a = player(41)
    sql("""CREATE FUNCTION rattle.slow() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_sleep(1.5); RETURN NULL; END $$;
        CREATE CONSTRAINT TRIGGER slow AFTER UPDATE ON turn_banks DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
        WHEN (NEW.player_id = '49b2bb4e-beef-4000-8000-000000000041' AND NEW.current_turns < 900) EXECUTE FUNCTION rattle.slow();""")
    try:
        with server(program, WORKERS=2) as s, ThreadPoolExecutor(2) as pool:
            put(a, 1000)
            before = receipts()
            answer = pool.submit(s.spend, a, 200)
            for _ in range(500):
                found = sql("SELECT pid FROM pg_stat_activity WHERE query = 'COMMIT' AND wait_event = 'PgSleep';")
                if found:
                    break
                time.sleep(0.01)
            assert sql(f"SELECT pg_terminate_backend({found[0][0]});") == [["t"]]
            status, body, seconds = answer.result()
            assert status == 200 and body["spent"] == 200, body
            assert 800 <= turns(a) <= 805 and receipts() == before + 1
            print(f"  killed inside the COMMIT: undone, done again, {seconds * 1000:.0f} ms")
    finally:
        sql("DROP TRIGGER slow ON turn_banks; DROP FUNCTION rattle.slow();")


def gone(program):
    """The database vanishes at the COMMIT and comes back. Nobody is told anything wrong."""
    a, proxy = player(51), Proxy()
    with server(program, proxy.url, WORKERS=2) as s, ThreadPoolExecutor(2) as pool:
        put(a, 1000)
        proxy.plan = "gone"
        answer = pool.submit(s.spend, a, 10)
        time.sleep(1.5)
        assert not answer.done()
        proxy.plan = None
        status, body, seconds = answer.result()
        assert status == 200 and body["spent"] == 10 and 990 <= turns(a) <= 995
        print(f"  away for 1.5 s: found the receipt after {seconds * 1000:.0f} ms")
        proxy.plan = "gone"
        status, body, seconds = s.spend(a, 10)
        assert (status, body["error"]["code"]) == (500, "RESULT_UNKNOWN") and seconds > 14, (status, body, seconds)
        print(f"  away for good: the answer after {seconds:.0f} s is that the result is unknown")
        s.ready(503)
        proxy.plan = None
        print(f"  ready again {s.ready() * 1000:.0f} ms after it came back")


def outage(program):
    """All connections end five times while many play. Actions that had not begun wait for the new connections."""
    workers, players = 4, [player(i) for i in range(100, 140)]
    with server(program, WORKERS=workers) as s, ThreadPoolExecutor(40) as pool:
        put_many(players, 1000)
        before, done, ended, over = receipts(), [], [], threading.Event()

        def play(who):
            n = 0
            # They play on until the last cut, so each one meets actions in progress.
            while n < 25 or not over.is_set():
                status, body, _ = s.spend(who, 1)
                done.append((who, status, None if status == 200 else body["error"]["code"]))
                n += 1
        running = [pool.submit(play, who) for who in players]
        try:
            for _ in range(5):
                time.sleep(0.1)
                ended.append(len(sql("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                                     "WHERE pid <> pg_backend_pid() AND backend_type = 'client backend';")))
        finally:
            over.set()
        for one in running:
            one.result()
        assert all(ended), ended
        failed = [answer for answer in done if answer[1] != 200]
        # An action gives up after three attempts, and one cut ends at most one attempt of each worker.
        assert all(answer[1:] == (503, "BUSY") for answer in failed) and len(failed) <= workers * (len(ended) // 3), failed
        good = len(done) - len(failed)
        assert receipts() == before + good, (receipts() - before, good)
        balances = turns_many(players)
        for who in players:
            mine = sum(answer[:2] == (who, 200) for answer in done)
            assert 1000 - mine <= balances[who] <= 1000 - mine + 30, (who, mine, balances[who])
        print(f"  {sum(ended)} connections ended, {good} of {len(done)} actions saved and all counted right")


def limits(program):
    """A row that is held for too long, and more actions than there are places."""
    a, b = player(61), player(63)
    put_many([a, b], 1000)
    with server(program, WORKERS=1, PLACES=4) as s, ThreadPoolExecutor(16) as pool:
        holder = Session()
        holder.ask(f"BEGIN; SELECT 1 FROM players WHERE id = '{a}' FOR NO KEY UPDATE;")
        first = pool.submit(s.spend, a, 1)
        waits()
        more = [pool.submit(s.spend, b, 1) for _ in range(12)]
        status, body, seconds = first.result()
        assert (status, body["error"]["code"]) == (503, "BUSY") and 2.9 < seconds < 4, (status, body, seconds)
        answers = [one.result() for one in more]
        assert sorted(one[0] for one in answers) == [200] * 4 + [503] * 8, answers
        assert max(one[2] for one in answers if one[0] == 503) < 1
        holder.ask("COMMIT;")
        holder.close()
        assert s.spend(a, 1)[0] == 200


def circle(program):
    """Two transactions wait for each other. The database undoes one, and the server does it again."""
    a = player(71)
    with server(program) as s, ThreadPoolExecutor(2) as pool:
        for attempt in range(4):
            put(a, 1000, 0, "now() AT TIME ZONE 'UTC' + INTERVAL '1 hour'")
            before = receipts()
            other = Session()
            try:
                other.ask(f"BEGIN; SET LOCAL deadlock_timeout = '2s'; UPDATE turn_banks SET current_turns = current_turns WHERE player_id = '{a}';")
                answer = pool.submit(s.spend, a, 1)
                waits()
                client_aborted = False
                try:
                    other.ask(f"SELECT 1 FROM players WHERE id = '{a}' FOR UPDATE;")
                    other.ask("COMMIT;")
                except RuntimeError as error:
                    if "deadlock detected" not in str(error):
                        raise
                    client_aborted = True
                status, body, seconds = answer.result()
                assert status == 200 and body["previousTurns"] == 1000 and body["currentTurns"] == 999, (status, body, seconds)
                assert turns(a) == 999 and receipts() == before + 1
                if client_aborted:
                    continue
                assert seconds > 0.9, seconds
                print(f"  server retried a deadlock after {seconds * 1000:.0f} ms")
                return
            finally:
                other.close()
        raise AssertionError("only the test session was chosen as the victim in four attempts")


def mixed(program):
    """The original's own server changes a turn bank without the player's row. Neither change gets lost."""
    a = player(91)
    with server(program) as s, ThreadPoolExecutor(1) as pool:
        for amount in (100, 300):
            put(a, 1000)
            original = Session()
            original.ask(f"BEGIN; UPDATE turn_banks SET current_turns = current_turns - {amount} WHERE player_id = '{a}' AND current_turns = 1000;")
            answer = pool.submit(s.spend, a, 5)
            waits()
            original.ask("COMMIT;")
            status, body, _ = answer.result()
            original.close()
            assert status == 200 and 0 <= body["previousTurns"] - (1000 - amount) <= 5, body
            assert turns(a) == body["currentTurns"] == body["previousTurns"] - 5


def farewell(program):
    """After the signal to stop everybody who has asked still gets the answer."""
    last_answers(program, 2, [player(i) for i in range(200, 240)], 10)
    # Most workers have nothing to do, and one action waits for another one of the same player.
    last_answers(program, 4, [player(200)] * 2, 5)
    last_words(program)
    last_orders(program)


def last_answers(program, workers, asking, seconds):
    put_many(set(asking), 1000)
    before = receipts()
    with server(program, WORKERS=workers) as s, ThreadPoolExecutor(40) as pool, closing(Session()) as holder:
        holder.ask(f"BEGIN; SELECT 1 FROM players WHERE id = '{asking[0]}' FOR NO KEY UPDATE;")
        asked = [pool.submit(s.spend, who, 1) for who in asking]
        waits()
        time.sleep(0.2)
        s.process.send_signal(signal.SIGTERM)
        time.sleep(0.3)
        try:
            s.ask("GET", "/health/ready")
            raise AssertionError("somebody new came in")
        except ConnectionRefusedError:
            pass
        holder.ask("COMMIT;")
        assert [one.result()[0] for one in asked] == [200] * len(asking)
        assert s.process.wait(seconds) == 0 and receipts() == before + len(asking)


def last_words(program):
    """Whoever listens hears at once that it ends. A request between its checks is still answered."""
    who = player(240)
    sql("""INSERT INTO seasons(id, name, status, starts_at, ends_at)
           VALUES ('trial', 'Trial', 'active', TIMESTAMP '2026-05-01', TIMESTAMP '2027-06-01');""")
    try:
        with server(program, WORKERS=4) as s, ThreadPoolExecutor(2) as pool, closing(Session()) as holder:
            sid = signed_in(s, who, accountId="account-240", seasonId="trial")
            while "presence" not in polling(s, sid):
                pass
            holder.ask("BEGIN; LOCK TABLE seasons IN ACCESS EXCLUSIVE MODE;")
            with socket.create_connection(("127.0.0.1", s.port), 5) as stream:
                stream.sendall(b"GET /socket.io/?EIO=4&transport=websocket HTTP/1.1\r\nHost: trial\r\nConnection: Upgrade\r\n"
                               b"Upgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n")
                assert stream.recv(4096).startswith(b"HTTP/1.1 101")
                listens = pool.submit(polling, s, sid)
                asks = pool.submit(s.ask, "POST", "/api/v1/casino/exchange", who, {})
                waits()
                s.process.send_signal(signal.SIGTERM)
                assert listens.result(2) == "1"
                # The last frame says that the server goes away.
                with stream.makefile("rb") as incoming:
                    assert incoming.read().endswith(b"\x88\x02\x03\xe9")
                holder.ask("COMMIT;")
                assert asks.result()[1]["error"]["code"] == "VALIDATION_ERROR"
            assert s.process.wait(5) == 0
    finally:
        sql("DELETE FROM seasons WHERE id = 'trial';")


def last_orders(program):
    """The database is away when the server has to stop. What waits is saved when it comes back, even if the player has left."""
    who, proxy = player(241), Proxy()
    put(who, 1000)
    before = receipts()
    with server(program, proxy.url, WORKERS=1) as s:
        proxy.plan = "closed"
        with proxy.lock:
            proxy.cut(*proxy.open)
        # Only this one shows the worker that its connection is gone.
        assert s.spend(who, 1)[0] == 503
        left, _ = s.send("POST", "/api/v1/turns/spend", who, {"amount": 1})
        assert s.ask("GET", "/health/live")[0] == 200
        # The stop waits for answers to open connections, so this one has to be gone.
        reset(left)
        s.process.send_signal(signal.SIGTERM)
        # The worker tries again after two seconds at most.
        time.sleep(3)
        proxy.plan = None
        assert s.process.wait(10) == 0
    assert receipts() == before + 1, "what waited for the database is lost"


def crash(program):
    """The server vanishes while many play. Whatever a player was told is saved, and nothing is saved by halves."""
    players = [player(i) for i in range(300, 340)]
    put_many(players, 1000)
    before, told = receipts(), []
    with ThreadPoolExecutor(40) as pool, started(program, WORKERS=4) as s:
        def play(who):
            try:
                while s.spend(who, 1)[0] == 200:
                    told.append(who)
            except (OSError, http.client.HTTPException):
                pass
        running = [pool.submit(play, who) for who in players]
        time.sleep(1)
        s.process.kill()
        for one in running:
            one.result()
    soon("SELECT count(*) FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND backend_type = 'client backend';", [["0"]])
    saved = receipts() - before
    # Each player can have had one action whose answer never came. A worker doesn't wait until an answer is written.
    assert told and len(told) <= saved <= len(told) + 40, (len(told), saved)
    spent = sum(1000 - value for value in turns_many(players).values())
    # Everybody gets about a turn for each second.
    assert saved - 40 * 4 <= spent <= saved, (saved, spent)
    with server(program) as again:
        assert again.spend(players[0], 1)[0] == 200
    print(f"  killed in the middle: {len(told)} answers, {saved} actions saved")


def order(_program):
    """Why the rows are locked first and read by the next statement. No server takes part in this and the next two."""
    a = player(81)
    joined = f"SELECT t.current_turns FROM players p JOIN turn_banks t ON t.player_id = p.id WHERE p.id = '{a}' FOR NO KEY UPDATE OF p;"
    alone_ = f"SELECT 1 FROM players WHERE id = '{a}' FOR NO KEY UPDATE; SELECT current_turns FROM turn_banks WHERE player_id = '{a}';"
    seen = []
    for text in (joined, alone_):
        put(a, 9)
        first, second = Session(), Session()
        first.ask(f"BEGIN; SELECT 1 FROM players WHERE id = '{a}' FOR NO KEY UPDATE; UPDATE turn_banks SET current_turns = 2 WHERE player_id = '{a}';")
        second.send("BEGIN;\n" + text + "\n\\echo .")
        waits()
        first.ask("COMMIT;")
        lines = []
        while (line := second.shell.stdout.readline().rstrip("\n")) != ".":
            lines.append(line)
        seen.append(lines[-1])
        second.ask("ROLLBACK;")
        first.close(), second.close()
    # One statement for both would spend the same turns twice.
    assert seen == ["9", "2"], seen
    print("  after waiting, a joined statement still sees 9 turns, and a second statement sees the 2 that are left")


def names(_program):
    """FOR NO KEY UPDATE lets others write rows that name the player. FOR UPDATE makes them wait."""
    a = player(83)
    took = {}
    for kind in ("FOR NO KEY UPDATE", "FOR UPDATE"):
        holder = Session()
        holder.ask(f"BEGIN; SELECT 1 FROM players WHERE id = '{a}' {kind};")
        with ThreadPoolExecutor(1) as pool:
            other = pool.submit(sql, f"INSERT INTO activity_logs (id, player_id, activity_type, turns_spent, result) VALUES ('{kind}', '{a}', 'trial', 0, 'null');")
            time.sleep(0.5)
            took[kind] = other.done()
            holder.ask("COMMIT;")
            other.result()
        holder.close()
    sql("DELETE FROM activity_logs;")
    assert took == {"FOR NO KEY UPDATE": True, "FOR UPDATE": False}, took
    print("  a new row that names a held player waits only behind FOR UPDATE")


def rounds(_program):
    """Work by the clock: whoever takes a due round moves it on in the same transaction, so nobody else finds it."""
    sql("""SET session_replication_role = replica;
        INSERT INTO boss_encounters (id, event_id, mob_template_id, current_hp, max_hp, base_hp, status, round_number, next_round_at)
        SELECT 'boss-' || i, 'event-' || i, 'mob', 1000, 1000, 1000, 'in_progress', 0, TIMESTAMP '2026-06-17 12:00' FROM generate_series(1, 3) i;""")
    take = """WITH due AS (SELECT id FROM boss_encounters WHERE status = 'in_progress' AND next_round_at <= TIMESTAMP '2026-06-17 12:00'
            ORDER BY next_round_at, id LIMIT 1 FOR NO KEY UPDATE SKIP LOCKED)
        UPDATE boss_encounters b SET round_number = round_number + 1, current_hp = current_hp - 10, next_round_at = next_round_at + INTERVAL '5 min'
        FROM due WHERE b.id = due.id RETURNING b.id;"""
    try:
        # One takes a round and dies before its COMMIT.
        victim = Session()
        victim.ask("BEGIN;")
        mine = victim.ask(take)
        others = Session()
        found = [others.ask(take) for _ in range(3)]
        assert mine == ["boss-1"] and found == [["boss-2"], ["boss-3"], []], (mine, found)
        victim.shell.kill()
        victim.shell.wait()
        deadline = time.monotonic() + 10
        while (again := others.ask(take)) == [] and time.monotonic() < deadline:
            time.sleep(0.05)
        assert again == ["boss-1"], again
        others.close()
        sql("UPDATE boss_encounters SET next_round_at = TIMESTAMP '2026-06-17 11:00', round_number = 0, current_hp = 1000;")
        # Eight at once, until nothing is due.
        def work(_):
            session, n = Session(), 0
            for _ in range(20):
                n += len(session.ask(take))
            session.close()
            return n
        with ThreadPoolExecutor(8) as pool:
            done = sum(pool.map(work, range(8)))
        rows = sql("SELECT round_number, current_hp, next_round_at FROM boss_encounters ORDER BY id;")
        # 11:00 to 12:00 are thirteen rounds of five minutes for each of the three.
        assert done == 39 and rows == [["13", "870", "2026-06-17 12:05:00"]] * 3, (done, rows)
        print("  8 workers did the 39 due rounds of 3 bosses once each, and one that died gave its round back")
    finally:
        sql("DELETE FROM boss_encounters;")


def probes(program):
    """A real outage and recovery, then the two isolated replay conditions."""
    proxy = Proxy()
    with server(program, proxy.url, REFERENCE_DEGRADED=1, REFERENCE_DRAINING=1) as s:
        proxy.plan = "closed"
        with proxy.lock:
            proxy.cut(*proxy.open)
        s.ready(503)
        assert s.ask("GET", "/health/live")[:2] == (200, {"status": "ok"})
        assert s.ask("GET", "/health/ready")[:2] == (503, {"status": "error"})
        assert s.ask("GET", "/health")[:2] == (200, {"status": "degraded"})
        proxy.plan = None
        s.ready()
    fixed = standstill(program)
    s = Server(fixed, REFERENCE_DEGRADED=1)
    try:
        assert s.ask("GET", "/health/live")[:2] == (200, {"status": "ok"})
        assert s.ask("GET", "/health/ready")[:2] == (503, {"status": "error"})
        assert s.ask("GET", "/health")[:2] == (200, {"status": "degraded"})
        assert s.ask("GET", "/api/v1/turns", player(1))[0] == 503
    finally:
        assert s.stop() == 0
    s = Server(fixed, REFERENCE_DRAINING=1)
    try:
        deadline = time.monotonic() + 10
        while s.ask("GET", "/health")[1] != {"status": "ok"}:
            assert time.monotonic() < deadline
            time.sleep(0.05)
        assert s.ask("GET", "/health/live")[:2] == (200, {"status": "ok"})
        assert s.ask("GET", "/health/ready")[:2] == (503, {"status": "shutting_down"})
    finally:
        assert s.stop() == 0


def input_edges(program):
    with server(program) as s:
        address = ("127.0.0.1", s.port)
        with socket.create_connection(address, 5) as stalled:
            stalled.sendall(b"POST /api/v1/admin/turns/grant HTTP/1.1\r\nHost: test\r\nContent-Length: 5\r\n\r\n{")
            assert s.ask("GET", "/health/live", timeout=3)[0] == 200
            stalled.sendall(b'"x"}')
            response = http.client.HTTPResponse(stalled)
            response.begin()
            assert response.status == 401
            response.read()
        for payload in (b"{", b"[" * 40 + b"]" * 40, b"\xff", b"null"):
            client = http.client.HTTPConnection(*address, timeout=5)
            client.request("POST", "/api/v1/admin/turns/grant", payload,
                           {"content-type": "application/json", "x-request-id": "not-a-uuid"})
            response = client.getresponse()
            body = json.loads(response.read())
            client.close()
            assert response.status == 500 and body["error"]["code"] == "INTERNAL_ERROR"
            assert body["error"]["requestId"] == response.headers["x-request-id"] != "not-a-uuid"
        # The sign-in counts before a query that nobody can decode.
        assert s.ask("GET", "/api/v1/turns?x=%&y=%zz")[0] == 401
        with socket.create_connection(address, 5) as large:
            large.sendall(b"POST /api/v1/admin/turns/grant HTTP/1.1\r\nHost: test\r\n"
                          b"Content-Type: application/json\r\nContent-Length: 102401\r\n\r\n" + b" " * 102401)
            response = http.client.HTTPResponse(large)
            response.begin()
            assert response.status == 500
            response.read()
        assert s.ask("GET", "/health/live")[0] == 200


def grant(program):
    """The recorded admin-turns-grant, including its audit entry and capped refunds."""
    program = standstill(program)
    who, path, number = player(97), "/api/v1/admin/turns/grant", "49b2bb4e-0000-4000-8000-aa9d2d9229a0"
    put(who, 10000, 0, "TIMESTAMP '2026-06-17 12:00'")
    with server(program) as s:
        assert s.ask("POST", path, None, {})[0] == 401
        assert s.ask("POST", path, who, {})[0] == 403
        s.tokens[who] = token(who, accountId="account-97", role="admin")
        assert s.ask("POST", path, who, {"amount": 1})[0] == 403
        s.tokens[who] = token(who, accountId="account-97", role="player")
        assert s.ask("POST", path, who, {"amount": 1})[0] == 403
        sql("UPDATE accounts SET role = 'admin' WHERE id = 'account-97';")
        try:
            for bad in ({}, {"amount": 0}, {"amount": 1.2}, {"amount": 1000001}):
                assert s.ask("POST", path, who, bad)[1]["error"]["code"] == "VALIDATION_ERROR"
            assert turns(who) == 10000
            status, body, _ = s.ask("POST", path, who, {"amount": 500}, headers={"x-request-id": number})
            assert s.headers["x-request-id"] == number
            assert status == 200 and body == {"success": True, "previousTurns": 10000, "refunded": 500, "currentTurns": 10500,
                                             "lastRegenAt": "2026-06-17T12:00:00.000Z", "timeToCapMs": 54300000}, body
            assert turns(who) == 10500
            assert sql(f"""SELECT activity_type, turns_spent, result->>'action', result->>'amount', created_at
                           FROM activity_logs WHERE player_id = '{who}';""") == [
                ["admin_action", "0", "grant_turns", "500", "2026-06-17 12:00:00"]]
            assert sql(f"SELECT last_active_at FROM players WHERE id = '{who}';") == [["2026-06-17 12:00:00"]]
            assert s.ask("GET", "/api/v1/turns", who)[1]["currentTurns"] == 10500
            before = receipts()
            assert s.ask("POST", path, who, {"amount": 1000000})[1]["timeToCapMs"] is None
            assert turns(who) == 64800 and receipts() == before + 1
            # Without an answer from the database nobody is an administrator.
            sql("ALTER TABLE accounts RENAME COLUMN role TO trial_role;")
            try:
                assert s.ask("POST", path, who, {"amount": 1})[1]["error"]["code"] == "INTERNAL_ERROR"
            finally:
                sql("ALTER TABLE accounts RENAME COLUMN trial_role TO role;")
            # An audit failure must undo the bank update too.
            put(who, 10, 0, "TIMESTAMP '2026-06-17 12:00'")
            sql("ALTER TABLE activity_logs ADD CONSTRAINT trial_no_audit CHECK (activity_type <> 'admin_action') NOT VALID;")
            try:
                assert s.ask("POST", path, who, {"amount": 10})[0] == 500
                assert turns(who) == 10 and receipts() == before + 1
            finally:
                sql("ALTER TABLE activity_logs DROP CONSTRAINT trial_no_audit;")
        finally:
            sql("UPDATE accounts SET role = 'player' WHERE id = 'account-97';")
        assert s.ask("POST", path, who, {"amount": 1})[0] == 403
        assert turns(who) == 10
    sql(f"DELETE FROM activity_logs WHERE player_id = '{who}';")


def release(program):
    for settings, expected in [({}, "0.1.0"), ({"APP_VERSION": "  "}, "0.1.0"), ({"APP_VERSION": " 2.3-rc.1 "}, "2.3-rc.1")]:
        with tempfile.TemporaryFile("w+") as log:
            with server(program, log=log, **settings):
                pass
            log.seek(0)
            assert log.readline().strip() == f"PocketRealm {expected}", "wrong release"
    with tempfile.TemporaryFile("w+") as log:
        with server(standstill(program), log=log, APP_VERSION="release\nforged"):
            pass
        log.seek(0)
        assert log.readline().strip() == "PocketRealm release forged"


def abandoned(program):
    """A disconnected client leaves a trace even when the action later succeeds."""
    who = player(91)
    path = "/api/v1/turns/spend"
    put(who, 100, last="TIMESTAMP '2026-06-17 12:00'")
    with tempfile.TemporaryFile("w+") as log:
        with server(standstill(program), log=log) as s:
            for i, hard in enumerate((False, True)):
                number = f"49b2bb4e-0000-4000-8000-00000000910{i}"
                with held(f"players WHERE id='{who}'"):
                    conn, _ = s.send("POST", path + "?note=private-marker", who, {"amount": 5}, headers={"x-request-id": number})
                    waits()
                    if hard:
                        reset(conn)
                    else:
                        conn.close()
                    for _ in range(250):  # The action waits up to 3 seconds for the row.
                        if number in os.pread(log.fileno(), 65536, 0).decode():
                            break
                        time.sleep(0.01)
                    else:
                        raise AssertionError("no trace while the abandoned action waited")
                assert s.ask("GET", "/api/v1/turns", who)[0] == 200
                assert s.spend(who, 1)[0] == 200
        log.seek(0)
        text = log.read()
        lines = [line.split(" ", 1)[1] for line in text.splitlines() if "CLIENT_LEFT" in line]
        assert lines == [f"49b2bb4e-0000-4000-8000-00000000910{i} POST /api/v1/turns 499 CLIENT_LEFT - -" for i in range(2)], lines
        assert "private-marker" not in text and who not in text and s.tokens[who] not in text
    assert turns(who) == 88


def disband_log(program):
    leader, other, proxy = player(92), player(93), Proxy()
    with tempfile.TemporaryFile("w+") as log:
        expected = []
        with server(program, proxy.url, log=log) as s:
            warm_visit(s, leader, other, fixed=False)
            for i, cut in enumerate(("before", "after")):
                gid = f"49b2bb4e-0000-4000-8000-00000000920{i}"
                sql(f"""INSERT INTO guilds(id,name,tag,leader_id) VALUES ('{gid}','PrivateMarker','PMK','{leader}');
                        INSERT INTO guild_members(guild_id,player_id,role,joined_at,last_active_at)
                        VALUES ('{gid}','{leader}','leader',now(),now()), ('{gid}','{other}','member',now(),now());""")
                path = "/api/v1/guild/" + gid
                try:
                    assert s.ask("DELETE", path, other)[0] == 403
                    seen, proxy.plan = proxy.probes, cut
                    assert s.ask("DELETE", path, leader)[0] == 200
                    assert proxy.plan is None and proxy.probes > seen
                    assert not sql(f"SELECT id FROM guilds WHERE id='{gid}'")
                    expected.append(f"Guild disbanded guild={gid} leader={leader}")
                finally:
                    sql(f"DELETE FROM guilds WHERE id='{gid}'")
        log.seek(0)
        lines = log.read().splitlines()
        assert [line for line in lines if line.startswith("Guild disbanded")] == expected, ("disband count", lines)
        assert all("PrivateMarker" not in line and other not in line for line in lines)


def traces(program):
    """One line for each 5xx and each failed action in the background, and nothing in it that a player has sent."""
    who, path, secret = player(98), "/api/v1/turns", "never-in-a-log"
    numbers = [f"49b2bb4e-0000-4000-8000-0000000050{i:02}" for i in range(4)]
    with tempfile.TemporaryFile("w+") as log:
        def lines(number: str, wanted: int) -> list[str]:
            for _ in range(200):
                log.seek(0)
                found = [line.split(" ", 2)[2] for line in log.read().splitlines() if f" {number} " in line]
                if len(found) >= wanted:
                    break
                time.sleep(0.01)
            return found

        with server(program, log=log) as s:
            def ask(number: str, **more) -> int:
                return s.ask("GET", f"{path}?note={secret}", who, headers={"x-request-id": number}, **more)[0]
            # The answer is right, and only the visit fails.
            sql("ALTER TABLE players RENAME COLUMN last_active_at TO trial_gone;")
            try:
                assert ask(numbers[0]) == 200
                found = lines(numbers[0], 1)
                assert len(found) == 1 and found[0].startswith("background visit 500 INTERNAL_ERROR 42703 UPDATE players SET last_active_at"), found
            finally:
                sql("ALTER TABLE players RENAME COLUMN trial_gone TO last_active_at;")
            # The failed visit has given its minute back, so the next request writes the time.
            sql(f"UPDATE players SET last_active_at = NULL WHERE id = '{who}';")
            assert ask(numbers[1]) == 200
            soon(f"SELECT last_active_at IS NOT NULL FROM players WHERE id = '{who}';", [["t"]])
            sql("ALTER TABLE turn_banks RENAME COLUMN regen_progress TO trial_gone;")
            try:
                assert ask(numbers[2]) == 500
                found = lines(numbers[2], 1)
                assert len(found) == 1 and found[0].startswith(f"GET {path} 500 INTERNAL_ERROR 42703 SELECT"), found
            finally:
                sql("ALTER TABLE turn_banks RENAME COLUMN trial_gone TO regen_progress;")
            client = http.client.HTTPConnection("127.0.0.1", s.port, timeout=5)
            client.request("POST", f"{path}?note={secret}", secret, {"content-type": "application/json", "x-request-id": numbers[3]})
            assert client.getresponse().status == 500
            client.close()
            assert lines(numbers[3], 1) == ["door json 500 INTERNAL_ERROR - -"]
        assert lines(numbers[1], 0) == []
        log.seek(0)
        text = log.read()
        assert secret not in text and s.tokens[who] not in text and who not in text and "Stopping." in text


def this_monday() -> int:
    return int(sql("SELECT extract(epoch FROM date_trunc('week',now() AT TIME ZONE 'UTC'))::bigint*1000")[0][0])


def soon(question, rows, seconds=10):
    """Work behind the answer needs no other request."""
    end = time.monotonic() + seconds
    while (found := sql(question)) != rows:
        assert time.monotonic() < end, found
        time.sleep(0.01)


def warm_visit(s, *players, fixed=True):
    """Finish a fresh visit before counting receipts or cutting the next COMMIT."""
    selected = ids(players)
    sql(f"UPDATE players SET last_active_at = NULL WHERE id IN ({selected});")
    for who in players:
        assert s.ask("GET", "/api/v1/turns", who)[0] == 200
    expected = "= TIMESTAMP '2026-06-17 12:00:00'" if fixed else "IS NOT NULL"
    soon(f"SELECT count(*) FROM players WHERE id IN ({selected}) AND last_active_at {expected};", [[str(len(players))]])


def visit_order(program):
    past, missing, future = (player(i) for i in (94, 95, 96))
    sql(f"""UPDATE players SET last_active_at=CASE id
            WHEN '{past}' THEN TIMESTAMP '2026-06-17 11:59' WHEN '{future}' THEN TIMESTAMP '2026-06-17 12:01' END
            WHERE id IN ({ids((past, missing, future))})""")
    with server(standstill(program)) as s:
        for who in (past, missing, future):
            assert s.ask("GET", "/api/v1/turns", who)[0] == 200
    # Graceful stop drains the visit queue.
    visits = sql(f"SELECT last_active_at FROM players WHERE id IN ({ids((past, missing, future))}) ORDER BY id")
    assert visits == [["2026-06-17 12:00:00"], ["2026-06-17 12:00:00"], ["2026-06-17 12:01:00"]], visits


def admission(program):
    who = player(99)
    with server(program) as s:
        s.tokens[who] = token(who, seasonId="missing")
        assert s.ask("POST", "/api/v1/casino/exchange", who, {})[1]["error"]["code"] == "SEASON_STATE_UNAVAILABLE"
        # Whoever is refused has been here all the same.
        soon(f"SELECT last_active_at IS NOT NULL FROM players WHERE id = '{who}';", [["t"]])
        sql("""INSERT INTO seasons(id, name, status, starts_at, ends_at)
               VALUES ('trial', 'Trial', 'ended', TIMESTAMP '2026-05-01', TIMESTAMP '2026-06-01');""")
        try:
            s.tokens[who] = token(who, seasonId="trial")
            assert s.ask("POST", "/api/v1/casino/exchange", who, {})[1]["error"]["code"] == "SEASON_ENDED"
            # An address that nobody can decode counts behind the guards of a whole router and before those of a single route.
            for method, path, code in (("GET", "combat/logs/%zz", "SEASON_ENDED"), ("POST", "boss/%zz/signup", "INTERNAL_ERROR"),
                                       ("POST", "admin/seasons/%zz/end", "FORBIDDEN"), ("POST", "quests/%zz/claim", "SEASON_ENDED"),
                                       ("PATCH", "support/tickets/%zz", "INTERNAL_ERROR")):
                assert s.ask(method, "/api/v1/" + path, who)[1]["error"]["code"] == code, path
                assert s.ask(method, "/api/v1/" + path)[0] == 401, path
            sql("UPDATE seasons SET status = 'archived' WHERE id = 'trial';")
            assert s.ask("POST", "/api/v1/casino/exchange", who, {})[1]["error"]["code"] == "SEASON_STATE_UNAVAILABLE"
            sql("UPDATE seasons SET status = 'active' WHERE id = 'trial';")
            for _ in range(30):
                assert s.ask("POST", "/api/v1/casino/exchange", who, {})[1]["error"]["code"] == "VALIDATION_ERROR"
            assert s.ask("POST", "/api/v1/casino/exchange", who, {})[1]["code"] == "RATE_LIMITED"
            for _ in range(10):
                assert s.ask("GET", "/api/v1/pvp/history/%zz", who)[1]["error"]["code"] == "INTERNAL_ERROR"
            assert s.ask("GET", "/api/v1/pvp/history/%zz", who)[1]["code"] == "RATE_LIMITED"
        finally:
            sql("DELETE FROM seasons WHERE id = 'trial';")


def private(program):
    """Compare the installed fixture to a clean boot and an upgrade with existing data."""
    def structure():
        return sql("""
            SELECT table_name,column_name,ordinal_position,data_type,is_nullable,coalesce(column_default,''),is_identity,
                   coalesce(identity_generation,'') FROM information_schema.columns WHERE table_schema='rattle'
                   ORDER BY table_name,ordinal_position;
            SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='rattle' ORDER BY tablename,indexname;
            SELECT conrelid::regclass,conname,pg_get_constraintdef(oid) FROM pg_constraint
                   WHERE connamespace='rattle'::regnamespace ORDER BY conrelid::regclass::text,conname;
        """)

    expected = structure()
    assert len({row[0] for row in expected if len(row) == 8}) == 11
    sql("ALTER SCHEMA rattle RENAME TO trial_saved;")
    try:
        with server(program):
            assert structure() == expected
        sql("""DROP TABLE rattle.week_jobs, rattle.week_scores, rattle.pending_loot, rattle.season_board, rattle.merge_failures;
               DROP INDEX rattle.receipts_made;
               INSERT INTO rattle.attempts VALUES ('kept',4102444800000,7);""")
        for _ in range(2):
            with server(program):
                assert structure() == expected
                assert sql("SELECT tries FROM rattle.attempts WHERE subject='kept'") == [["7"]]
    finally:
        sql("DROP SCHEMA IF EXISTS rattle CASCADE; ALTER SCHEMA trial_saved RENAME TO rattle;")


def private_keys(program):
    """Removing either key of a table must stop startup, even with every column still present."""
    keys = sql("""SELECT conrelid::regclass,conname,pg_get_constraintdef(oid)
                  FROM pg_constraint WHERE connamespace='rattle'::regnamespace AND contype IN ('p','u')
                  ORDER BY conrelid::regclass::text,conname""")
    assert len(keys) == 13, keys
    accepted = []
    for table, name, definition in keys:
        sql(f'ALTER TABLE {table} DROP CONSTRAINT "{name}"')
        try:
            env = {"DATABASE_URL": DATABASE, "JWT_SECRET": SECRET, "PORT": "0", "ONLINE_TRIAL": "1"}
            with subprocess.Popen([program], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
                try:
                    assert select.select([child.stdout], [], [], 15)[0], name
                    if child.stdout.readline():
                        accepted.append(name)
                        child.terminate()
                    _, err = child.communicate(timeout=15)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
                if name not in accepted:
                    assert child.returncode == 2 and table in err, (name, err)
                    assert SECRET not in err and DATABASE not in err
        finally:
            sql(f'ALTER TABLE {table} ADD CONSTRAINT "{name}" {definition}')
    assert not accepted, accepted
    with server(program):
        pass


def startup(program):
    for table, column in [("rattle.receipts", "action"), ("rattle.attempts", "tries"), ("rattle.cooldowns", "until_ms"),
                          ("rattle.room_fights", "state"), ("rattle.expedition_fights", "room"),
                          ("rattle.roulette_phase", "phase"), ("rattle.season_board", "place"),
                          ("rattle.week_jobs", "job"), ("rattle.week_scores", "bot"),
                          ("rattle.merge_failures", "failed_at"), ("rattle.pending_loot", "items"), ("turn_banks", "regen_progress")]:
        sql(f"ALTER TABLE {table} RENAME COLUMN {column} TO trial_hidden;")
        try:
            env = {"DATABASE_URL": DATABASE, "JWT_SECRET": SECRET, "PORT": "0"}
            run = subprocess.run([program], env=env, capture_output=True, text=True, timeout=10)
            assert run.returncode == 2 and table in run.stderr, run.stderr
            assert SECRET not in run.stderr and DATABASE not in run.stderr
        finally:
            sql(f"ALTER TABLE {table} RENAME COLUMN trial_hidden TO {column};")


def example_program(name):
    """The trials of ./bin/faulty need the program that has the same faults."""
    return f"./bin/faulty_{name}" if sys.argv[1:2] == ["./bin/faulty"] else f"./bin/{name}"


def example(name, saves, proxy=None, **settings):
    """An actual board, with test actions that have no public endpoint."""
    sql("CREATE TABLE rattle.example(id int PRIMARY KEY, n int); INSERT INTO rattle.example VALUES(1, 0);")
    try:
        before = receipts()
        env = {"DATABASE_URL": proxy.url if proxy else DATABASE, "TRIAL_FAULT": os.environ.get("TRIAL_FAULT", ""), **settings}
        run = subprocess.run([example_program("exercise"), name], env=env, text=True, capture_output=True, timeout=25)
        assert run.returncode == 0, (name, run.stderr)
        lines = run.stdout.splitlines()
        assert sql("SELECT n FROM rattle.example WHERE id = 1;") == [[str(saves)]], lines
        assert receipts() - before == saves, lines
        return lines
    finally:
        sql("DROP TABLE rattle.example;")


def empty(_program):
    assert example("empty", 1)[1:] == ["answer 200 empty", "live empty first", "live empty second"]
    assert example("snapshot", 0)[1:] == ["answer 200 snapshot"]
    assert example("bad", 0)[1:] == ["error Broken row UPDATE rattle.example SET n = n + 1 WHERE id = 1"]


def view(_program):
    """Without a write there is no lock and no receipt. The first write starts the action again."""
    lines = example("view", 0)
    assert len(lines) == 2 and lines[1] == "answer 200 view", lines
    lines = example("change", 1)
    assert [line.split()[0] for line in lines] == ["run", "run", "answer", "live", "live"], lines
    first, second = (line.split()[2:] for line in lines[:2])
    assert first[0] != second[0] and first[1:] == second[1:], lines
    holder = Session()
    try:
        # Somebody else keeps the lock for longer than a page waits. It reads again, without a write.
        holder.ask("BEGIN; SELECT pg_advisory_xact_lock(42::bigint);")
        lines = example("kept", 0)
        assert [line.split()[0] for line in lines] == ["run", "run", "answer"], lines
        # Without the time for that the report names the lock.
        lines = example("kept-late", 0)
        assert len(lines) == 2 and lines[1].startswith("error Busy 55P03 SELECT pg_advisory_xact_lock("), lines
        # Any other fault in the second read is reported as it is.
        assert example("kept-bad", 0)[2:] == ["error Broken row SHOW transaction_read_only"]
        # The same if the slow statement could travel with COMMIT.
        lines = example("kept-told", 0)
        assert [line.split()[0] for line in lines] == ["run", "run", "run", "answer"], lines
    finally:
        holder.close()


def unique(_program):
    for plan in ("late", "before"):
        proxy = Proxy()
        proxy.plan = plan
        lines = example("saved", 1, proxy)
        assert proxy.probes == 1 and proxy.plan is None, lines
        assert len(lines) == (4 if plan == "late" else 5), lines
        assert lines[-3:] == ["answer 409 saved", "live saved first", "live saved second"], lines


def refusal(_program):
    assert example("undo", 0)[1:] == ["answer 409 undo"]
    assert example("saved", 1)[1:] == ["answer 409 saved", "live saved first", "live saved second"]


def shared(_program):
    lines = example("pair", 2)
    assert [line.split()[:2] for line in lines] == [
        ["run", "alice"], ["answer", "200"], ["live", "alice"], ["live", "alice"],
        ["run", "bob"], ["answer", "200"], ["live", "bob"], ["live", "bob"]], lines
    assert lines[2:4] == ["live alice first", "live alice second"] and lines[6:] == ["live bob first", "live bob second"]


def roster(_program):
    holder = Session()
    sql(f"""INSERT INTO guilds(id, name, tag, leader_id) VALUES ('trial', 'Trial', 'TR', '{player(1)}');
            INSERT INTO seasons(id, name, starts_at, ends_at) VALUES ('trial', 'Trial', now(), now());""")
    try:
        holder.ask("BEGIN; SELECT pg_advisory_xact_lock(88::bigint);")
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(example, "roster", 1)
            try:
                waits()
                for table, key, ids in [
                    ("seasons", "id", "'trial'"), ("guilds", "id", "'trial'"),
                    ("players", "id", f"'{player(1)}','{player(2)}'"),
                    ("turn_banks", "player_id", f"'{player(1)}','{player(2)}'"),
                ]:
                    assert not sql(f"SELECT 1 FROM {table} WHERE {key} IN ({ids}) FOR NO KEY UPDATE SKIP LOCKED;"), table
            finally:
                holder.ask("ROLLBACK;")
            assert job.result()[1] == "answer 200 roster"
    finally:
        holder.close()
        sql("DELETE FROM guilds WHERE id = 'trial'; DELETE FROM seasons WHERE id = 'trial';")


def repeat(_program):
    for name, saves, attempts in [("retry", 1, 2), ("exhaust", 0, 3)]:
        lines = example(name, saves)
        draws = [line.split()[2:] for line in lines if line.startswith("run ")]
        assert len(draws) == attempts and len(set(row[0] for row in draws)) == attempts, lines
        assert all(row[1:] == ["1196435762", "2"] for row in draws), lines
        assert lines[-1] == ("error Busy replan UPDATE rattle.example SET n = n + 1 WHERE id = 1" if not saves
                             else "live retry second"), lines


def packets(_program):
    """The client alone: random lists of statements say and store the same together as one by one."""
    run = subprocess.run([example_program("packets")], text=True, capture_output=True, timeout=60)
    assert run.returncode == 0, run.stderr.splitlines()[:2]
    print(run.stdout.splitlines()[-1])


def packed(_program):
    """Actions with questions ahead and changes that wait."""
    for settings in ({}, {"KEPT": "3"}, {"ASK_AGAIN": "1"}):
        for name in ("packet", "packet-long"):
            lines = example(name, 1, **settings)
            assert lines[1:] == ["first 0", f"answer 200 {name}"], lines
        # The failure of a change comes out later and names it. Nothing of its packet stays.
        assert example("packet-refused", 0, **settings)[2:] == [
            "error Broken 23505 INSERT INTO rattle.example(id, n) VALUES(1, 0)"]
        lines = example("packet-missed", 0, **settings)
        assert [line.split()[0] for line in lines] == ["run", "first"] * 3 + ["error"] and lines[6:] == [
            "error Busy replan WITH hit AS (UPDATE rattle.example SET n = n + $1::int WHERE id = $2::int RETURNING 1) SELECT 1/(count(*)=1)::int FROM h"
        ], lines
        # Random steps hear and leave the same as with a wait after each statement.
        whole, failed = map(int, example("random", 0, **settings)[0].removeprefix("random ").split())
        assert whole > 50 and failed > 25, (whole, failed)
    # The first change outside of a transaction that writes is refused at once, and the action starts again with its draws.
    lines = example("packet-view", 1)
    assert [line.split()[0] for line in lines] == ["run", "first", "run", "first", "answer"], lines
    assert lines[0].split()[3:] == lines[2].split()[3:], lines
    for name in ("packet", "packet-long"):
        for plan in ("before", "after", "late"):
            proxy = Proxy()
            proxy.plan = plan
            lines = example(name, 1, proxy)
            assert proxy.probes == 1 and proxy.plan is None, lines
            assert lines.count(f"answer 200 {name}") == 1 and len(lines) == (5 if plan == "before" else 3), (name, plan, lines)
    # A question that travels behind the lock sees what its holder has saved meanwhile.
    holder = Session()
    try:
        holder.ask(f"BEGIN; SELECT id FROM players WHERE id = '{player(1)}' FOR NO KEY UPDATE;")
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(example, "packet-wait", 1)
            try:
                waits()
                holder.ask("UPDATE rattle.example SET n = 7 WHERE id = 1;")
            finally:
                holder.ask("COMMIT;")
            assert job.result()[1:] == ["first 7", "answer 200 packet-wait"]
    finally:
        holder.close()
    # The comparison finds an answer that has become untrue behind the back of the rules.
    sql("CREATE FUNCTION rattle.add_one() RETURNS void LANGUAGE plpgsql AS 'BEGIN UPDATE rattle.example SET n = n + 1 WHERE id = 1; END'")
    try:
        assert "old 5" in example("packet-hidden", 1)
        assert example("packet-hidden", 0, ASK_AGAIN="1")[2:] == ["error Broken ahead SELECT n FROM rattle.example WHERE id = $1::int"]
    finally:
        sql("DROP FUNCTION rattle.add_one();")


def timer(_program):
    holder = Session()
    try:
        holder.ask("BEGIN; SELECT pg_advisory_xact_lock(42::bigint);")
        assert example("timer", 0) == ["answer 204 "]
        holder.ask("ROLLBACK;")
        assert example("timer", 1)[1:] == ["answer 200 timer", "live timer first", "live timer second"]
    finally:
        holder.close()


def cleanup(program):
    """Receipts that nobody can ask for any more leave in batches, and younger ones stay."""
    young = "49b2bb4e-0000-4000-8000-00000000c1ea"
    old = "SELECT count(*) FROM rattle.receipts WHERE made < now() - INTERVAL '1 hour';"
    sql(f"""INSERT INTO rattle.receipts(made) SELECT now() - INTERVAL '2 hours' FROM generate_series(1, 25000);
            INSERT INTO rattle.receipts(action, made) VALUES ('{young}', now() - INTERVAL '50 minutes');""")
    try:
        with server(program):
            for _ in range(100):
                if sql(old) == [["0"]]:
                    break
                time.sleep(0.1)
            assert sql(old) == [["0"]] and sql(f"SELECT count(*) FROM rattle.receipts WHERE action = '{young}';") == [["1"]]
    finally:
        sql(f"DELETE FROM rattle.receipts WHERE action = '{young}' OR made < now() - INTERVAL '1 hour';")


@contextmanager
def newcomer(program, name, proxy=None, **settings):
    sql("""INSERT INTO zones(id,name,zone_type,is_starter,travel_cost) VALUES('home','Home','town',true,10);
           INSERT INTO item_templates(id,name,item_type,max_durability)
           VALUES('starter_wayfinder_buckler','Trial buckler','armor',40) ON CONFLICT(id) DO NOTHING;""")
    try:
        with server(program, proxy.url if proxy else DATABASE, **settings) as s:
            credentials = {"username": name, "email": name + "@example.invalid", "password": "Some-Long-Secret-5178"}
            code, result, _ = s.ask("POST", "/api/v1/auth/register", body=credentials)
            assert code == 201, code
            who = result["player"]["id"]
            s.tokens[who] = result["accessToken"]
            assert sql(f"""SELECT count(*) FROM player_skills WHERE player_id = '{who}';
                           SELECT count(*) FROM player_equipment WHERE player_id = '{who}';
                           SELECT count(*) FROM player_equipment WHERE player_id = '{who}' AND item_id IS NOT NULL;""") == [
                               ["15"], ["12"], ["1"]]
            yield s, who, {"refreshToken": result["refreshToken"]}, credentials
    finally:
        sql(f"""DELETE FROM accounts WHERE email = '{name}@example.invalid';
                DELETE FROM zones WHERE id = 'home';""")


def polling(s, sid=None, data=None):
    path = "/socket.io/?EIO=4&transport=polling" + ("&sid=" + sid if sid else "")
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=6)
    try:
        c.request("GET" if data is None else "POST", path, data, {"content-type": "text/plain"})
        r = c.getresponse()
        assert r.status == 200, r.status
        return r.read().decode()
    finally:
        c.close()


def polling_cache(program):
    path = "/socket.io/?EIO=4&transport=polling"
    with server(program) as s:
        def request(method, suffix="", data=None, status=200):
            with closing(http.client.HTTPConnection("127.0.0.1", s.port, timeout=6)) as c:
                c.request(method, path + suffix, data, {"content-type": "text/plain"})
                r = c.getresponse()
                assert r.status == status, r.status
                assert r.headers.get_all("cache-control") == ["no-store"], (method, status, r.getheader("cache-control"))
                return r.read().decode()

        sid = "&sid=" + json.loads(request("GET")[1:])["sid"]
        assert request("POST", sid, "40" + json.dumps({"token": token(player(1))})) == "ok"
        assert request("GET", sid).startswith("40")
        request("GET", "&sid=unknown", status=400)
        request("OPTIONS", status=204)


def session(program):
    """A refused request leaves the same socket usable. Only successful deletion revokes it."""
    with newcomer(program, "SocketOwner") as (s, who, refresh, _):
        sid = json.loads(polling(s)[1:])["sid"]
        assert polling(s, sid, "40" + json.dumps({"token": s.tokens[who]})) == "ok"
        assert polling(s, sid).startswith("40")
        assert s.ask("POST", "/api/v1/auth/refresh", body={"refreshToken": s.tokens[who]})[0] == 401
        assert s.ask("POST", "/api/v1/auth/logout", body={"refreshToken": "invalid"})[0] == 200
        sql(f"UPDATE players SET active_title = 'support_pocketrealm_title' WHERE id = '{who}';")
        payload = {"channelType": "world", "channelId": "world", "message": " Hello "}
        polling(s, sid, "42" + json.dumps(["chat:send", payload]))
        packets = polling(s, sid)
        if "chat:message" not in packets:
            packets = polling(s, sid)
        assert 'chat:message' in packets and '"Hello"' in packets
        assert '"title":"Champion"' in packets and '"titleTier":5' in packets and '"titleStyle":"rainbow"' in packets
        assert sql(f"SELECT message FROM chat_messages WHERE player_id = '{who}';") == [["Hello"]]
        assert s.ask("POST", "/api/v1/auth/logout", body=refresh)[0] == 200
        last = polling(s, sid)
        assert 'session:revoked' in last and '"logout"' in last and '\x1e41' in last
        assert s.ask("POST", "/api/v1/auth/refresh", body=refresh)[0] == 401


def departed(program):
    """The end of a season removes a hero whose page is open. The page leaves the old zone and still speaks in the world."""
    with tempfile.TemporaryFile("w+") as log:
        with newcomer(program, "Departed", log=log) as (s, who, _, _):
            page = signed_in(s, who)
            listen(s, page, lambda heard: '"zoneOnline":{"home":1}' in heard)
            sql(f"DELETE FROM players WHERE id = '{who}';")
            polling(s, page, said("chat:refresh-rooms") + "\x1e"
                    + said("chat:send", channelType="world", channelId="world", message="Still here"))
            heard = listen(s, page, lambda heard: '"Still here"' in heard and '"zoneOnline":{}' in heard)
            assert '"username":"Departed"' in heard and '"title' not in heard, heard
            assert sql(f"SELECT username, message FROM chat_messages WHERE player_id = '{who}';") == [["Departed", "Still here"]]
        sql(f"DELETE FROM chat_messages WHERE player_id = '{who}';")
        log.seek(0)
        assert " background " not in log.read()


def signed_in(s, who, **claims) -> str:
    """One more device of this player."""
    sid = json.loads(polling(s)[1:])["sid"]
    if claims:
        s.tokens[who] = token(who, **claims)
    assert polling(s, sid, "40" + json.dumps({"token": s.tokens[who]})) == "ok"
    assert polling(s, sid).startswith("40")
    return sid


def listen(s, sid, enough) -> str:
    """What a device hears until it is enough."""
    heard = ""
    for _ in range(200):
        heard += polling(s, sid) + "\x1e"
        if enough(heard):
            return heard
    raise AssertionError(heard[:500])


def said(name, **value) -> str:
    return "42" + json.dumps([name, value])


def presence(program):
    """A friend stays online until their last authenticated device leaves."""
    viewer = player(43)
    with newcomer(program, "PresenceOwner") as (s, who, refresh, _):
        sql(f"""INSERT INTO friendships (id, sender_id, receiver_id, status, created_at, accepted_at)
                SELECT gen_random_uuid()::text, 'account-43', account_id, 'accepted', now(), now()
                FROM players WHERE id = '{who}';""")
        s.tokens[viewer] = token(viewer, accountId="account-43")

        def check(expected):
            status, body, _ = s.ask("GET", "/api/v1/friends", viewer)
            assert status == 200, status
            assert [f["isOnline"] for f in body["friends"] if f["playerId"] == who] == [expected]

        check(False)
        first = signed_in(s, who)
        check(True)
        second = signed_in(s, who)
        assert polling(s, first, "41") == "ok"
        check(True)
        assert s.ask("POST", "/api/v1/auth/logout", body=refresh)[0] == 200
        listen(s, second, lambda packets: "session:revoked" in packets)
        check(False)


def crowd(program):
    """Whoever never signs in and whoever sends without end takes nothing from the others."""
    guest = player(41)
    with newcomer(program, "CrowdOwner", LIVE_OPENINGS=1000) as (s, who, _, _):
        mine = signed_in(s, who)
        strangers = [json.loads(polling(s)[1:])["sid"] for _ in range(300)]
        assert polling(s, strangers[-1], "40") == "ok"
        try:
            polling(s, strangers[0], "40")
            raise RuntimeError("the oldest stranger is still there")
        except AssertionError as error:
            assert error.args == (400,)
        # Twenty of these reach the database, as reads. The others don't.
        before = receipts()
        polling(s, mine, "\x1e".join([said("chat:pin", channelId="world", message="x")] * 60))
        heard = listen(s, mine, lambda text: text.count("chat:error") == 60)
        assert heard.count('"RATE_LIMITED"') == 40 and heard.count('"FORBIDDEN"') == 20 and receipts() == before
        # Another player isn't affected. Only what is saved leaves a receipt.
        first = signed_in(s, guest, accountId="account-41")
        send = lambda text: said("chat:send", channelType="world", channelId="world", message=text)
        polling(s, first, send("one") + "\x1e" + send("two"))
        heard = listen(s, first, lambda text: '"one"' in text and '"RATE_LIMITED"' in text)
        assert '"two"' not in heard and receipts() == before + 1
        assert sql(f"SELECT message FROM chat_messages WHERE player_id = '{guest}';") == [["one"]]
        # The ninth device sends the first one away for good.
        for _ in range(8):
            signed_in(s, guest)
        assert "41" in listen(s, first, lambda text: "\x1e1\x1e" in text).split("\x1e")
    sql(f"DELETE FROM chat_messages WHERE player_id = '{guest}';")


def hashes(program):
    """One account cannot take both password threads and all their places from the others."""
    path = "/api/v1/auth/change-password"
    with newcomer(program, "HashOwner") as (s, who, _, good), ThreadPoolExecutor(12) as pool:
        wrong = {"currentPassword": "wrong", "newPassword": "Another-Long-Secret-5178"}
        many = [pool.submit(s.ask, "POST", path, who, wrong) for _ in range(10)]
        time.sleep(0.02)
        status, _, seconds = s.ask("POST", "/api/v1/auth/login", body=good)
        answers = [one.result()[0] for one in many]
        assert status == 200 and set(answers) == {401, 503} and answers.count(401) < 6, (status, answers)
        # The next one waits for nobody.
        assert s.ask("POST", path, who, wrong)[0] == 401
        print(f"  {answers.count(401)} of 10 password changes at once were tried, and a sign-in took {seconds * 1000:.0f} ms")


@contextmanager
def reset_owner(program, name):
    """Use the mail trial's trust root and a closed loopback port for the reset link."""
    from outside import certified

    with certified() as path:
        with newcomer(program, name, RESEND_API_KEY="re_local_fixture", RESEND_URL="https://127.0.0.1:1/emails",
                      SSL_CERT_FILE=path / "issuer.crt") as owner:
            yield owner


def forgotten(program):
    """The answer comes before the work, whether somebody has this address or not."""
    path, sent = "/api/v1/auth/forgot-password", {"message": "If that email is verified with us, we've sent a reset link."}
    with reset_owner(program, "ForgetfulOwner") as (s, who, _, good):
        sql(f"UPDATE accounts SET email_verified = true WHERE id = (SELECT account_id FROM players WHERE id = '{who}');")
        count = f"""SELECT count(*) FROM password_reset_tokens t JOIN players p USING (account_id) WHERE p.id = '{who}';"""
        holder = Session()
        try:
            holder.ask("BEGIN; LOCK TABLE accounts IN ACCESS EXCLUSIVE MODE;")
            for mail in (good["email"], "nobody@trial.invalid"):
                assert s.ask("POST", path, body={"email": mail}, timeout=3)[:2] == (200, sent)
            holder.ask("COMMIT;")
        finally:
            holder.close()
        soon(count, [["1"]])


def periodic(program):
    """The production clock expires an event and settles a round without a request from a player."""
    sql("""INSERT INTO world_events(id, type, title, description, effect_type, effect_value, started_at, expires_at)
           VALUES ('clock', 'mob', 'Clock', 'Trial', 'damage_up', 0.1,
                   now() - interval '2 minutes', now() - interval '1 minute');
           INSERT INTO roulette_rounds(id, started_at) VALUES ('clock', now() AT TIME ZONE 'UTC' - interval '61 seconds');""")
    try:
        with server(program, ONLINE_TRIAL=0):
            soon("SELECT status FROM world_events WHERE id='clock';", [["expired"]])
            assert sql("SELECT count(*) FROM chat_messages WHERE message='Event ended: Clock in the world';") == [["1"]]
            soon("SELECT result BETWEEN 0 AND 36 AND resolved_at IS NOT NULL FROM roulette_rounds WHERE id='clock'", [["t"]])
            round_state = "SELECT result, resolved_at FROM roulette_rounds WHERE id='clock'"
            paid = sql(round_state)
            time.sleep(1.2)
            assert sql(round_state) == paid
    finally:
        sql("""DELETE FROM world_events WHERE id='clock';
               DELETE FROM rattle.roulette_phase WHERE round_id='clock';
               DELETE FROM roulette_rounds WHERE id='clock';
               DELETE FROM chat_messages WHERE message='Event ended: Clock in the world';""")


def latency(program):
    """One sample per final response, even across the minute boundary. Store the pattern, never the submitted ID.
    The tables for all servers don't count what was refused, and every minute belongs to a row of each size."""
    report = """SELECT method, route, sum(request_count), sum(success_count), sum(client_error_count), sum(server_error_count)
                FROM api_latency_snapshots GROUP BY method, route ORDER BY method, route"""
    expected = [["DELETE", "/api/v1/inventory/:id", "1", "0", "1", "0"],
                ["GET", "/api/v1/inventory", "2", "1", "0", "1"]]
    speeds = """SELECT bucket_seconds, server, request, sum((SELECT sum(n) FROM unnest(histogram) AS n)), sum(failures),
                       min(cardinality(histogram))
                FROM server_speeds GROUP BY bucket_seconds, server, request ORDER BY bucket_seconds, request"""
    online = """SELECT bucket_seconds, server, max(peak_players), sum(simulated_minutes),
                       sum(player_minutes)::float8 / (SELECT count(*) FROM server_players WHERE bucket_seconds = 60)
                FROM server_players GROUP BY bucket_seconds, server ORDER BY bucket_seconds"""
    sizes = ("60", "900", "7200", "28800")
    assert sql(report) == []
    try:
        with server(program, ONLINE_TRIAL=0) as s:
            devices = [signed_in(s, player(i), accountId=f"account-{i}") for i in (1, 1, 2)]
            leaving = signed_in(s, player(3), accountId="account-3")
            assert polling(s, leaving, "41") == "ok"
            polling(s)  # Engine.IO open without a Socket.IO sign-in
            # The server runs without these tables too, and fills them from the next minute on.
            sql(Path("server_speed.sql").read_text()
                + "INSERT INTO player_blocks(id, blocker_id, blocked_id) VALUES ('latency', 'account-1', 'account-2')")
            assert s.ask("DELETE", "/api/v1/friends/block/latency", player(1))[0] == 200
            path = "/api/v1/inventory"
            assert s.ask("DELETE", path + "/unmatched-item")[0] == 401
            assert s.ask("GET", path, player(1))[0] == 200
            sql("ALTER TABLE player_equipment RENAME COLUMN item_id TO trial_hidden")
            try:
                assert s.ask("GET", path, player(1))[0] == 500
            finally:
                sql("ALTER TABLE player_equipment RENAME COLUMN trial_hidden TO item_id")
            end = time.monotonic() + 75
            pong = time.monotonic() + 30
            while time.monotonic() < end and sql(report) != expected:
                if time.monotonic() >= pong:
                    for sid in devices:
                        assert polling(s, sid, "3") == "ok"
                    pong = time.monotonic() + 30
                time.sleep(1)
            assert sql(report) == expected, sql(report)
            gauges = sql("""SELECT DISTINCT active_connections, connected_players, event_loop_lag_ms,
                            memory_usage_mb > 0 AND memory_usage_mb = round(memory_usage_mb::numeric, 2)::float8
                            FROM api_latency_snapshots""")
            assert gauges == [["3", "2", "0", "t"]], gauges
            print("latency gauges", gauges)
            soon(speeds, [[size, "rattle", *row] for size in sizes
                          for row in (["DELETE /friends/block/:id", "1", "0", "79"], ["GET", "1", "1", "79"])])
            assert sql(online) == [[size, "rattle", "2", "0", "2"] for size in sizes], sql(online)
            starts = sql("""SELECT bucket_seconds, bucket_start FROM server_speeds
                            WHERE extract(epoch FROM bucket_start) % bucket_seconds > 0 OR extract(epoch FROM now())
                                - extract(epoch FROM bucket_start) NOT BETWEEN 60 AND bucket_seconds + 150""")
            assert starts == [], starts
    finally:
        sql("""DELETE FROM api_latency_snapshots WHERE action='inventory.action';
               DELETE FROM player_blocks WHERE id='latency';
               DROP TABLE IF EXISTS server_speeds, server_players""")


def runs(program):
    """Many sign-ins look for new events once a minute, and a visit has no receipt."""
    with newcomer(program, "EventfulOwner") as (s, who, _, good):
        last = f"SELECT last_active_at IS NOT NULL FROM players WHERE id = '{who}';"
        time.sleep(0.2)
        before = receipts()
        for _ in range(3):
            assert s.ask("POST", "/api/v1/auth/login", body=good)[0] == 200
        time.sleep(0.3)
        assert receipts() - before in (3, 4), receipts() - before
        sql(f"UPDATE players SET last_active_at = NULL WHERE id = '{who}';")
        before = receipts()
        s.ask("GET", "/api/v1/leaderboard/categories", who)
        soon(last, [["t"]])
        assert receipts() == before


def rooms(program):
    """The room of a guild waits for the database alone, and its messages outlive a failed read."""
    friend = player(42)
    with newcomer(program, "RoomOwner") as (s, who, refresh, _):
        sql(f"""UPDATE accounts SET role = 'admin' WHERE id = (SELECT account_id FROM players WHERE id = '{who}');
                INSERT INTO guilds(id, name, tag, leader_id) VALUES ('trial', 'Trial', 'TR', '{who}');
                INSERT INTO guild_members(guild_id, player_id, role) VALUES ('trial', '{who}', 'leader'), ('trial', '{friend}', 'member');""")
        holder = Session()
        try:
            mine, other = signed_in(s, who), signed_in(s, friend, accountId="account-42")
            pin = lambda text: polling(s, mine, said("chat:pin", channelId="guild:trial", message=text))
            # A device is in the room after its membership was read. Its own message waits for that and comes back.
            for sid, word in ((mine, "Mine"), (other, "Other")):
                polling(s, sid, said("chat:send", channelType="guild", channelId="guild:trial", message=word))
                listen(s, sid, lambda text: f'"{word}"' in text)
            pin("First")
            for sid in (mine, other):
                listen(s, sid, lambda text: '"First"' in text)
            sql("ALTER TABLE guild_members RENAME COLUMN guild_id TO trial_gone;")
            try:
                pin("Second")
                time.sleep(0.6)
            finally:
                sql("ALTER TABLE guild_members RENAME COLUMN trial_gone TO guild_id;")
            for sid in (mine, other):
                listen(s, sid, lambda text: '"Second"' in text)
            # Nobody can read who is in the guild now. A sign-out still ends the session at once.
            holder.ask("BEGIN; LOCK TABLE guild_members IN ACCESS EXCLUSIVE MODE;")
            pin("Third")
            waits()
            assert s.ask("POST", "/api/v1/auth/logout", body=refresh)[0] == 200
            assert '"Third"' not in listen(s, mine, lambda text: "session:revoked" in text)
            holder.ask("COMMIT;")
            listen(s, other, lambda text: '"Third"' in text)
        finally:
            holder.close()
            sql("""DELETE FROM guild_members WHERE guild_id = 'trial'; DELETE FROM guilds WHERE id = 'trial';
                   DELETE FROM chat_messages WHERE channel_id = 'guild:trial';""")


def rotation(program):
    """Two servers consume the same verifier. A lost COMMIT still returns the persisted successor."""
    proxy = Proxy()
    with newcomer(program, "RotateOwner", proxy) as (s, who, refresh, _), server(program) as other, ThreadPoolExecutor(2) as pool:
        path = "/api/v1/auth/refresh"
        # A failure after consumption must restore both the old session and the account.
        state = f"""SELECT a.xmin,t.xmin,t.id FROM accounts a JOIN refresh_tokens t ON t.account_id=a.id
                    WHERE a.id=(SELECT account_id FROM players WHERE id='{who}')"""
        before = sql(state)
        assert len(before) == 1
        sql("""CREATE FUNCTION refuse_rotation() RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN RAISE EXCEPTION 'test rotation'; END $$;
               CREATE TRIGGER no_rotation BEFORE INSERT ON refresh_tokens FOR EACH ROW EXECUTE FUNCTION refuse_rotation()""")
        try:
            assert s.ask("POST", path, body=refresh)[0] == 500
            assert sql(state) == before
        finally:
            sql("DROP TRIGGER no_rotation ON refresh_tokens; DROP FUNCTION refuse_rotation()")
        for second in [s, other]:
            pair = [pool.submit(one.ask, "POST", path, None, refresh) for one in (s, second)]
            answers = sorted((f.result() for f in pair), key=lambda a: a[0])
            assert [x[0] for x in answers] == [200, 401]
            assert answers[1][1]["error"]["code"] == "INVALID_TOKEN"
            refresh = {"refreshToken": answers[0][1]["refreshToken"]}
        time.sleep(0.3)
        proxy.plan = "after"
        status, answer, _ = s.ask("POST", path, body=refresh)
        assert proxy.plan is None and status == 200 and proxy.probes > 0
        expected = hashlib.sha256(answer["refreshToken"].encode()).hexdigest()
        assert sql(f"""SELECT token_hash FROM refresh_tokens
                       WHERE account_id = (SELECT account_id FROM players WHERE id = '{who}');""") == [[expected]]
        assert s.ask("POST", path, body=refresh)[0] == 401


def stale_password(program):
    """A comparison can finish while a password update holds the account lock."""
    with newcomer(program, "StaleOwner") as (s, who, _, good), ThreadPoolExecutor(1) as pool:
        holder = Session()
        try:
            holder.ask(f"""BEGIN; UPDATE accounts SET password_hash = 'replaced'
                           WHERE id = (SELECT account_id FROM players WHERE id = '{who}');""")
            pending = pool.submit(s.ask, "POST", "/api/v1/auth/login", None, good)
            waits()
            assert s.ask("GET", "/health/live", timeout=3)[0] == 200
            holder.ask("COMMIT;")
            status, body, _ = pending.result()
            assert status == 401 and body["error"]["code"] == "INVALID_CREDENTIALS"
            assert sql(f"""SELECT count(*) FROM refresh_tokens
                           WHERE account_id = (SELECT account_id FROM players WHERE id = '{who}');""") == [["1"]]
        finally:
            holder.close()


def lifetimes(program):
    def claims(encoded):
        return json.loads(base64.urlsafe_b64decode(encoded.split(".")[1] + "=="))

    for minutes, days, access, refresh in [(" +7m", "2", 420, 172800), ("-1", "0", 900, 2592000)]:
        with newcomer(program, "TimedOwner", ACCESS_TOKEN_TTL_MINUTES=minutes, REFRESH_TOKEN_TTL_DAYS=days) as (s, who, pair, _):
            for rotated in (False, True):
                if rotated:
                    status, result, _ = s.ask("POST", "/api/v1/auth/refresh", body=pair)
                    assert status == 200
                    s.tokens[who] = result["accessToken"]
                    pair = {"refreshToken": result["refreshToken"]}
                a, r = claims(s.tokens[who]), claims(pair["refreshToken"])
                assert a["exp"] - a["iat"] == access and r["exp"] - r["iat"] == refresh
                assert sql(f"""SELECT floor(extract(epoch FROM expires_at))::bigint FROM refresh_tokens
                               WHERE account_id = (SELECT account_id FROM players WHERE id = '{who}');""") == [[str(r["exp"])]]


def lockout(program):
    with newcomer(program, "LockedOwner") as (s, who, _, good):
        path = "/api/v1/auth/login"
        for _ in range(5):
            assert s.ask("POST", path, body={**good, "password": "wrong"})[0] == 401
        assert s.ask("POST", path, body=good)[0] == 423
        assert s.ask("POST", path, body={**good, "password": "wrong"})[0] == 401
        sql(f"UPDATE rattle.attempts SET until_ms = 0 WHERE subject = 'login/' || (SELECT account_id FROM players WHERE id = '{who}');")
        assert s.ask("POST", path, body=good)[0] == 200


TESTS = (health, rules, strangers, alone, lost, killed, gone, outage, limits, circle, mixed, farewell, crash, order, names, rounds,
         empty, view, cleanup, release, abandoned, disband_log, traces, unique, refusal, shared, roster, repeat, packets, packed, timer, grant,
         visit_order, admission, private, private_keys, startup, probes, input_edges, polling_cache, session,
         presence, departed, crowd, hashes, forgotten, runs, rooms, rotation, stale_password, lockout, lifetimes, periodic, latency)


def run_tests(tests):
    program, *names = sys.argv[1:]
    aliases = isinstance(tests, dict)
    if not aliases:
        tests = {test.__name__: test for test in tests}
    if unknown := [name for name in names if name not in tests]:
        raise SystemExit("Unknown trials: " + ", ".join(unknown))
    failed = []
    for name in names or tests:
        if aliases:
            print(f"trial {name}", flush=True)
        start = time.monotonic()
        try:
            tests[name](program)
            print(f"ok {name} ({time.monotonic() - start:.1f} s)", flush=True)
        except Exception as error:
            import traceback
            traceback.print_exc()
            failed.append(name)
            print(f"FAILED {name}: {error!r}", flush=True)
    if failed:
        raise SystemExit("Failed trials: " + ", ".join(failed))


if __name__ == "__main__":
    run_tests(TESTS)
