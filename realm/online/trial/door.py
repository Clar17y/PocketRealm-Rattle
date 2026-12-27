"""Run inside the service box with door.py ./online. Uses the health and middleware paths, and in one case the workers."""

import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
import gzip
import hashlib
import http.client
import json
from pathlib import Path
import resource
import socket
import subprocess
import sys
from tempfile import TemporaryFile
import time
import uuid

from check import DATABASE, SECRET, Server, Session, ids, player, server, sql, waits


LIVE = b"GET /health/live HTTP/1.1\r\nHost: a\r\n\r\n"
OK = b'{"status":"ok"}'
ORIGIN = "http://localhost:3002"
ID = "49b2bb4e-0000-4000-8000-8f19dacff931"


def connect(s):
    return socket.create_connection(("127.0.0.1", s.port), timeout=20)


def rss(s):
    for line in Path(f"/proc/{s.process.pid}/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    raise AssertionError("missing RSS")


def call(s, method, path, data=None, **headers):
    conn = http.client.HTTPConnection("127.0.0.1", s.port, timeout=15)
    try:
        conn.request(method, path, data, headers)
        reply = conn.getresponse()
        return reply.status, reply.headers, reply.read()
    finally:
        conn.close()


def recordings(s):
    """Check the middleware without running game actions. A 200 from the probe means admission."""
    root = Path.cwd().parent / "tree/online/reference/recordings"
    checked = refused = cached = exported = 0
    for path in sorted(root.glob("*.json.gz")):
        with gzip.open(path) as source:
            suite = json.load(source)
        if not isinstance(suite, dict):
            continue
        steps = suite.get("steps", [])
        for step in steps:
            for q, r in zip(step["requests"], step["responses"]):
                if not r:
                    continue
                fields = r["headers"]
                export = fields.get("content-type", "").startswith("application/x-ndjson")
                cache = "cache-control" in fields
                if not (cache or export or path.name in ("limits.json.gz", "protocol.json.gz")):
                    continue
                data = q.get("raw")
                if "body" in q:
                    data = json.dumps(q["body"]).encode()
                status, h, body = call(s, q["method"], q["url"], data, **q["headers"])
                expected = r["status"] if r["status"] in (429, 500) else 200
                assert status == expected, (step["name"], status, expected)
                for key, value in fields.items():
                    got = h[key]
                    # The recordings keep only the kind of a tag.
                    if key == "etag":
                        got = "absent" if got is None else "weak" if got.startswith("W/") else "strong"
                    assert got == value, (step["name"], key, got, value)
                for key in ("cache-control", "retry-after", "access-control-allow-origin", "x-request-id", "ratelimit-policy"):
                    assert (key in h) == (key in fields), (step["name"], key)
                if export:
                    assert "etag" not in h
                    exported += 1
                if cache:
                    cached += 1
                if status != 200:
                    assert json.loads(body) == r["json"], step["name"]
                    refused += 1
                checked += 1
    assert checked >= 303 and refused >= 15 and cached >= 19 and exported >= 2
    print(f"{checked} middleware cases passed including {refused} refusals, {cached} cached responses and {exported} exports", flush=True)


def headers(s):
    status, h, body = call(s, "GET", "/health/live", Origin=ORIGIN, **{"x-request-id": ID})
    assert status == 200 and body == OK and h["x-request-id"] == ID
    assert h["vary"] == "Origin, Accept-Encoding" and h["access-control-allow-origin"] == ORIGIN
    assert h["access-control-allow-credentials"] == "true" and h["content-type"] == "application/json; charset=utf-8"
    assert "cache-control" not in h and "ratelimit-policy" not in h and "x-powered-by" not in h
    for name in ("content-security-policy", "cross-origin-opener-policy", "cross-origin-resource-policy", "origin-agent-cluster",
                 "referrer-policy", "strict-transport-security", "x-content-type-options", "x-dns-prefetch-control",
                 "x-download-options", "x-frame-options", "x-permitted-cross-domain-policies", "x-xss-protection"):
        assert h[name], name
    tag = 'W/"%x-%s"' % (len(OK), base64.b64encode(hashlib.sha1(OK).digest()).decode().rstrip("="))
    assert h["etag"] == tag
    status, h, body = call(s, "HEAD", "/health/live", **{"x-request-id": "bad"})
    assert status == 200 and not body and int(h["content-length"]) == len(OK) and h["etag"] == tag
    assert uuid.UUID(h["x-request-id"]).version == 4
    for sent in ("*", tag, '"different", ' + tag[2:]):
        status, h, body = call(s, "GET", "/health/live", **{"If-None-Match": sent})
        assert status == 304 and not body and h["etag"] == tag and "vary" in h
        assert h["vary"] == "Origin" and "content-type" not in h and "content-length" not in h
    assert call(s, "GET", "/health/live", **{"If-None-Match": tag, "Cache-Control": "no-cache"})[0] == 200
    status, h, body = call(s, "OPTIONS", "/api/v1/any", Origin=ORIGIN,
                           **{"Access-Control-Request-Headers": "content-type,authorization"})
    assert status == 204 and not body and h["content-length"] == "0" and "x-request-id" not in h
    assert h["vary"] == "Origin, Access-Control-Request-Headers" and h["access-control-allow-origin"] == ORIGIN
    assert h["access-control-allow-headers"] == "content-type,authorization" and "ratelimit-policy" not in h
    assert h["access-control-allow-methods"] == "GET,HEAD,PUT,PATCH,POST,DELETE"
    status, h, body = call(s, "GET", "/api/v1/player", Origin="https://other.example.invalid", **{"x-request-id": ID})
    assert status == 500 and h["vary"] == "Accept-Encoding" and "x-request-id" not in h and "access-control-allow-origin" not in h
    assert json.loads(body) == {"error": {"message": "Internal server error", "code": "INTERNAL_ERROR"}}
    assert call(s, "GET", "/health/live", Origin="https://lan.test:3002")[0] == 200
    print("CORS, preflight, request ID, helmet, ETag, HEAD and 304 passed", flush=True)


def inputs(s):
    path = "/api/v1/turns"
    for data in (b"{", b"123", b"null", b" ", b'{"a":1,}', b"[" * 40 + b"]" * 40, b"{}" + b" " * 102399):
        status, h, body = call(s, "POST", path, data, **{"Content-Type": "application/json", "x-request-id": ID})
        assert status == 500 and h["x-request-id"] == ID and h["ratelimit-policy"] == "120;w=60"
        assert json.loads(body) == {"error": {"message": "Internal server error", "code": "INTERNAL_ERROR", "requestId": ID}}
    for data, kind in ((b"null", "text/plain"), (b"[]", "application/json"), (b"{}" + b" " * 102398, "application/json")):
        assert call(s, "GET", path, data, **{"Content-Type": kind})[0] == 401
    assert call(s, "GET", "/health/live", b"null", **{"Content-Type": "application/json"})[0] == 200
    for line, code in [(b"Content-Length: 2\r\nTransfer-Encoding: chunked", 400), (b"Content-Length: 2\r\nContent-Length: 1", 400),
                       (b"Transfer-Encoding: chunked\r\n\r\nx", 400), (b"Expect: something-else", 417),
                       (b"x: " + b"x" * 16384, 431), (b" x: a", 400), (b"bad : space", 400), (b"header: a\nb: c", 400)]:
        with connect(s) as sock:
            sock.sendall(b"POST / HTTP/1.1\r\nhost: a\r\n" + line + b"\r\n\r\n" + LIVE)
            with sock.makefile("rb") as received:
                refused = received.read()
                assert refused.startswith(f"HTTP/1.1 {code} ".encode()) and refused.count(b"HTTP/1.1") == 1, refused[:80]
    with connect(s) as sock, sock.makefile("rb") as received:
        sock.sendall(b"GET /api/v1/turns HTTP/1.1\r\nhost: a\r\ncontent-type: application/json\r\n"
                     b"transfer-encoding: chunked\r\nexpect: 100-continue\r\n\r\n")
        assert received.readline() == b"HTTP/1.1 100 Continue\r\n" and received.readline() == b"\r\n"
        for part in [b"1\r", b"\n{\r\n1\r\n}", b"\r\n0\r\n", b"x: y\r\n\r\n" + LIVE]:
            sock.sendall(part)
        assert response(received)[0] == 401 and response(received) == (200, OK)
    print("body boundaries, chunk splits, continue, malformed requests and safe close passed", flush=True)


def response(received):
    status = int(received.readline().split()[1])
    fields = http.client.parse_headers(received)
    return status, received.read(int(fields["content-length"]))


def rates(s):
    for i in range(121):
        status, h, body = call(s, "GET", "/api/v1/turns", **{"X-Forwarded-For": f"10.0.0.{i}, 192.0.2.8"})
        assert status == (401 if i < 120 else 429)
        assert h["ratelimit-policy"] == "120;w=60" and int(h["ratelimit-remaining"]) == max(119 - i, 0)
    assert h["retry-after"] == h["ratelimit-reset"] and 0 < int(h["retry-after"]) <= 60
    assert json.loads(body) == {"error": "Too many requests, please try again later", "code": "RATE_LIMITED"}
    assert call(s, "GET", "/api/v1/turns", **{"X-Forwarded-For": "192.0.2.9"})[1]["ratelimit-remaining"] == "119"
    print("120 requests, 429 and independent proxy clients passed", flush=True)


def addresses(s):
    """One address can have 256 connections, and another one still gets in."""
    with ExitStack() as stack:
        for _ in range(256):
            sock = stack.enter_context(connect(s))
            sock.sendall(LIVE)
            with sock.makefile("rb") as incoming:
                assert response(incoming) == (200, OK)
        status, h, body = call(s, "GET", "/health/live")
        assert status == 429 and h["connection"] == "close" and h["retry-after"] == "1"
        assert json.loads(body) == {"error": "Too many connections, please try again later", "code": "RATE_LIMITED"}
        assert call(s, "GET", "/health/live", **{"X-Forwarded-For": "192.0.2.10"})[0] == 200
    time.sleep(0.2)
    assert call(s, "GET", "/health/live")[0] == 200
    print("256 connections of one address and a place for others passed", flush=True)


def concurrency(s):
    before = rss(s)
    with ExitStack() as stack:
        peers = [stack.enter_context(connect(s)) for _ in range(2000)]
        for sock in peers:
            sock.sendall(LIVE)
        for sock in peers:
            with sock.makefile("rb") as incoming:
                assert response(incoming) == (200, OK)
        during = rss(s)
        for sock in peers[:32]:
            sock.sendall(b"GET /heal")
        for sock in peers[32:64]:
            sock.sendall(b"POST / HTTP/1.1\r\nHost: a\r\nContent-Length: 1000\r\n\r\n")
        # Stop reading from busy connections while the others keep making progress.
        for sock in peers[64:68]:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024)
            sock.sendall(LIVE * 128)

        def pipeline(sock):
            sock.sendall(LIVE * 12)
            with sock.makefile("rb") as incoming:
                for _ in range(12):
                    assert response(incoming) == (200, OK)

        with ThreadPoolExecutor(48) as pool:
            list(pool.map(pipeline, peers[68:268]))
        assert call(s, "GET", "/health/live")[2] == OK
        print("2000 open, 200 pipelines of 12, slow readers and split senders passed", flush=True)
        for sock in peers[:64]:
            assert sock.recv(1) == b""
        assert call(s, "GET", "/health/live")[2] == OK
    time.sleep(0.5)
    after = rss(s)
    print(f"partial headers and bodies timed out. RSS KiB before {before}, open {during}, after {after}", flush=True)
    assert after < before + 128 * 1024


@contextmanager
def open_files(number):
    """A server gets the limit that this process has when it starts."""
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (number, hard))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))


def few_files(program):
    """200 files leave 158 places beside those for 8 workers, 2 password threads and 32 others."""
    with TemporaryFile("w+") as log, ExitStack() as stack:
        with open_files(200):
            s = stack.enter_context(server(program, log=log, PER_ADDRESS=4096))
        for _ in range(400):
            stack.enter_context(connect(s))
        assert len(sql("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid<>pg_backend_pid() "
                       "AND datname=current_database()")) >= 8
        # Every worker has to open its connection again, all at the same time.
        players = [player(i) for i in range(1, 9)]
        with ThreadPoolExecutor(8) as pool, closing(Session()) as holder:
            holder.ask(f"BEGIN; SELECT 1 FROM players WHERE id IN ({ids(players)}) FOR NO KEY UPDATE;")
            spends = [pool.submit(s.spend, who, 1) for who in players]
            waits(8)
            holder.ask("ROLLBACK;")
            assert [spend.result()[0] for spend in spends] == [200] * 8, [spend.result() for spend in spends]
        held = len(list(Path(f"/proc/{s.process.pid}/fd").iterdir()))
        log.seek(0)
        said = log.read()
        assert "158 CONNECTIONS at a time instead of 4096" in said and 158 <= held < 200, (said, held)
        s.ready()
    with TemporaryFile("w+") as log, open_files(45):
        # Beside the server's own 42 there is no room for eight visitors.
        env = {"DATABASE_URL": DATABASE, "JWT_SECRET": SECRET, "PORT": "0", "ONLINE_TRIAL": "1"}
        done = subprocess.run([program], env=env, stdout=log, stderr=subprocess.PIPE, text=True, timeout=10)
    assert done.returncode == 2 and "The server needs 50." in done.stderr, done
    print("400 peers at a limit of 200 open files left room for all workers, no start with 45")


if __name__ == "__main__":
    # Raise before spawning so that the listener can hold the same number of sockets.
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if soft < 2200:
        resource.setrlimit(resource.RLIMIT_NOFILE, (2200, hard))
    few_files(sys.argv[1])
    with server(sys.argv[1]) as instance:
        addresses(instance)
    # All of the many connections come from one address.
    with server(sys.argv[1], PER_ADDRESS=4096) as instance:
        headers(instance)
        inputs(instance)
        rates(instance)
        concurrency(instance)
    with server(sys.argv[1], NODE_ENV="production", CORS_ORIGINS=" https://one.invalid,https://two.invalid ",
                CORS_ORIGIN=ORIGIN) as instance:
        for origin in ["https://one.invalid", "https://two.invalid"]:
            assert call(instance, "GET", "/health/live", Origin=origin)[0] == 200
        assert call(instance, "GET", "/health/live", Origin=ORIGIN)[0] == 500
    print("production allowlist passed")
    trial = Server("./bin/door-probe")
    try:
        recordings(trial)
    finally:
        trial.process.terminate()
        trial.process.wait(10)
