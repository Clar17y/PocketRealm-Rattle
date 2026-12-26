"""HTTP acceptance for the Rattle health service, with two real dependency probes."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
from threading import Event, Lock, Thread
import time

from .native import channel
from .sandbox import CommandError, Services


class _Handler(BaseRequestHandler):
    def handle(self):
        service = self.server
        with service.lock:
            service.calls += 1
            service.entered.set()
        try:
            result = service.check()
        except CommandError:
            result = False
        service.release.wait(timeout=7)
        try:
            self.request.sendall(b"1" if result else b"0")
        except OSError:
            # A client may already have expired its raw probe.
            pass


@contextmanager
def _fixture(check):
    """Test-only I/O adapter. No SQL, keys or configuration come from the socket."""
    with ThreadingTCPServer(("127.0.0.1", 0), _Handler) as server:
        server.check = check
        server.entered = Event()
        server.release = Event()
        server.release.set()
        server.lock = Lock()
        server.calls = 0
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            yield server
        finally:
            server.release.set()
            server.shutdown()
            thread.join()


def _request(port: int, route: str) -> tuple[int, str]:
    conn = HTTPConnection("127.0.0.1", port, timeout=6)
    try:
        conn.request("GET", route, headers={"Connection": "close"})
        res = conn.getresponse()
        raw = res.read()
        assert not res.getheader("Set-Cookie")
        assert res.getheader("Content-Type", "").split(";")[0] == "application/json"
        payload = json.loads(raw)
        assert list(payload) == ["status"], payload
        return res.status, payload["status"]
    finally:
        conn.close()


def _hold(*services):
    for service in services:
        service.entered.clear()
        service.release.clear()


def _release(*services):
    for service in services:
        service.release.set()


def _refusals(port: int):
    host = f"127.0.0.1:{port}"
    for method, path, headers, expected in [
        ("GET", "/health/drain", {}, 404),
        ("GET", "/api/v1/turns", {}, 404),
        ("GET", "/health/ready", {"Host": "example.invalid"}, 403),
        ("POST", "/health/ready", {"Origin": f"http://{host}",
                                   "Content-Type": "application/x-www-form-urlencoded"}, 404),
        ("PUT", "/health/ready", {}, 404),
    ]:
        conn = HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request(method, path, headers=headers)
            response = conn.getresponse()
            assert response.status == expected, (method, path, response.status)
            assert "POST" not in response.getheader("Allow", "")
            response.read()
        finally:
            conn.close()
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(b"GET /health HTTP/1.1\r\nmalformed\r\n\r\n")
        with sock.makefile("rb") as reply:
            assert reply.readline(128).startswith(b"HTTP/1.1 400 ")


def verify(db: Services, probe: Path) -> None:
    with (_fixture(lambda: db.sql(b"SELECT 1;") == "1") as pg,
          _fixture(lambda: db.cache("PING") == "PONG") as redis,
          channel(probe, pg.server_address[1], redis.server_address[1], server=True) as child):
        tag, raw_port = child.receive()
        assert tag == "PORT"
        port = int(raw_port)

        def check(route, expected, *, calls):
            before = pg.calls, redis.calls
            actual = _request(port, route)
            assert actual == expected, (route, actual, expected)
            assert (pg.calls, redis.calls) == (before[0] + calls, before[1] + calls), route

        def matrix(available):
            check("/health/live", (200, "ok"), calls=0)
            check("/health/ready", (200, "ok") if available else (503, "error"), calls=1)
            check("/health", (200, "ok" if available else "degraded"), calls=1)

        _refusals(port)
        assert (pg.calls, redis.calls) == (0, 0)
        check("/health/live?probe=1", (200, "ok"), calls=0)
        check("/health/ready?probe=1", (200, "ok"), calls=1)
        matrix(True)
        with db.unavailable(db.postgres):
            matrix(False)
            with db.unavailable(db.redis):
                matrix(False)
        with db.unavailable(db.redis):
            matrix(False)
        matrix(True)

        with ThreadPoolExecutor(max_workers=8) as clients:
            before = pg.calls, redis.calls
            # Both raw calls outlive the two-second request deadline. Subsequent
            # callers must share those calls instead of consuming new connections.
            _hold(pg, redis)
            try:
                start = time.monotonic()
                waiting = [clients.submit(_request, port, "/health/ready") for _ in range(8)]
                assert pg.entered.wait(1.5) and redis.entered.wait(1.5)
                check("/health/live", (200, "ok"), calls=0)
                assert not any(f.done() for f in waiting)
                assert all(f.result(timeout=5) == (503, "error") for f in waiting)
                elapsed = time.monotonic() - start
                assert 1.8 <= elapsed < 4, elapsed
                # Query again while both raw operations are still pending.
                check("/health", (200, "degraded"), calls=0)
                assert (pg.calls, redis.calls) == (before[0] + 1, before[1] + 1)
            finally:
                _release(pg, redis)

            assert _request(port, "/health/ready") == (200, "ok")
            matrix(True)
            _hold(pg)
            redis.entered.clear()
            try:
                pending = clients.submit(_request, port, "/health/ready")
                assert pg.entered.wait(1.5) and redis.entered.wait(1.5)
                child.send("DRAIN")
                assert child.receive() == ["DRAINING"]
                assert pending.result(timeout=1.5) == (503, "shutting_down")
                check("/health/ready", (503, "shutting_down"), calls=0)
            finally:
                _release(pg)
            check("/health/live", (200, "ok"), calls=0)
            # Drain wakes the ready caller before its raw probes finish. A snapshot
            # may join either outstanding call. Its successor must start fresh.
            assert _request(port, "/health") == (200, "ok")
            check("/health", (200, "ok"), calls=1)

        # Loss of the parent pipe must stop the server without a second signal.
        child.process.stdin.close()
        assert child.process.wait(timeout=4) == 0
