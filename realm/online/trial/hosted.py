"""Hosting checks. Only run in the closed lab, on its disposable database."""
import os
from pathlib import Path
import socket
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit

from check import DATABASE, SECRET, server

PROGRAM = sys.argv[1]
DB = urlsplit(DATABASE)
assert DB.hostname == "127.0.0.1" and DB.path == "/pocketrealm_parity"
PLAIN = urlunsplit(DB._replace(query="sslmode=disable"))
HOSTED = dict(NODE_ENV="production", CORS_ORIGINS="https://game.invalid", TRUST_PROXY="1", ALLOW_INSECURE_DATABASE="1")


def refused(key, **changes):
    env = {"DATABASE_URL": PLAIN, "JWT_SECRET": SECRET, **HOSTED, **changes}
    env = {name: value for name, value in env.items() if value is not None}
    with subprocess.Popen([PROGRAM], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            out, err = child.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            raise AssertionError(f"accepted {key}") from None
    assert child.returncode == 2 and key in err and not out, (key, child.returncode)
    for value in (DB.password, SECRET, "private-marker"):
        assert value not in err


def settings():
    failed = []
    for key, value in [
        ("JWT_SECRET", None), ("JWT_SECRET", "private-marker"), ("JWT_SECRET", " " * 32),
        ("DATABASE_URL", None), ("DATABASE_URL", "postgres://game:private-marker@db.invalid/r?sslmode=wrong"),
        ("JWT_SECRT", "private-marker"), ("DATABSE_URL", "private-marker"), ("WORKRES", "private-marker"),
        ("PORRT", "private-marker"), ("PORT", "65536"), ("WORKERS", "0"), ("PASSWORD_THREADS", "65"),
        ("PLACES", "0"), ("KEPT_STATEMENTS", "-1"), ("LIVE_OPENINGS", "0"), ("PER_ADDRESS", "0"),
        ("NODE_ENV", "prod"), ("CORS_ORIGINS", "*"), ("TRUST_PROXY", "0"), ("ACCESS_TOKEN_TTL_MINUTES", "7m")
    ]:
        try:
            refused(key, **{key: value})
        except AssertionError:
            failed.append(key)
    try:
        refused("DATABASE_URL", ALLOW_INSECURE_DATABASE=None)
    except AssertionError:
        failed.append("plaintext")
    assert not failed, failed
    with socket.create_server(("127.0.0.1", 0)) as reserve:
        port = reserve.getsockname()[1]
    with server(PROGRAM, PLAIN, PORT=port, ONLINE_TRIAL=0, **HOSTED) as app:
        assert app.port == port
        # A proxy has appended the real address after any untrusted prefix.
        def request(prefix, client):
            return app.ask("GET", "/api/v1/turns", headers={"X-Forwarded-For": f"192.0.2.{prefix}, 198.51.100.{client}"})[0]
        for i in range(120):
            assert request(i, 1) == 401
        assert request(120, 1) == 429 and request(120, 2) == 401
    print("rejected unsafe settings without disclosing their values")


if __name__ == "__main__":
    settings()
