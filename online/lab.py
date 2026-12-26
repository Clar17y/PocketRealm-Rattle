"""Run the native online checks against throwaway PostgreSQL 16 and Redis 7."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import signal
import sys

from . import health_checks, transactions
from .native import channel
from .postgres import schema
from .redis import checks as redis_checks
from .sandbox import CommandError, Services, isolated


def _reject(db: Services, sql: bytes, reason: str, **kwargs) -> None:
    try:
        db.sql(sql, **kwargs)
    except CommandError as error:
        if reason not in str(error):
            raise
    else:
        raise AssertionError(f"Missing rejection for {reason}")


def check_schema(db: Services, script: bytes) -> None:
    _reject(db, script, "bootstrap refused: expected database", database="postgres")
    db.sql(script, timeout=90)
    _reject(db, script, "bootstrap refused: public schema is not empty")
    validate = schema.validation()
    assert db.sql(validate) == "schema-ok"
    # Deliberately change a real index inside a transaction. ON_ERROR_STOP closes
    # the session before COMMIT, which must restore the catalog.
    _reject(db, b"BEGIN;\nALTER INDEX players_account_id_idx RENAME TO changed;\n" + validate,
            "schema validation failed: missing or invalid indexes")
    _reject(db, b"BEGIN;\nCREATE TYPE unexpected AS ENUM ('test');\n" + validate,
            "schema validation failed: expected enums")
    assert db.sql(validate) == "schema-ok"


def lockout(db: Services, probe: Path, action: str, account: str = "account-a") -> str:
    """Run one real Redis operation requested by Rattle, with no automatic retry."""
    with channel(probe) as pipe:
        pipe.send(action, account)
        request = pipe.receive()
        key = f"login:lockout:{account}"
        try:
            if request == ["EVAL_RO", key]:
                value = db.cache_value("EVAL_RO", redis_checks.READ, "1", key)
                if value is None:
                    pipe.send("MISSING")
                elif len(value) <= 10 and value.isascii() and value.isdecimal():
                    pipe.send("COUNT", value)
                else:
                    pipe.send("INVALID")
            elif request == ["EVAL", key, "900"]:
                pipe.send(db.cache("EVAL", redis_checks.RECORD, "1", key, request[2]))
            elif request == ["DEL", key]:
                pipe.send(db.cache("DEL", key))
            else:
                raise AssertionError(f"Unexpected lockout request {request[0]}")
        except CommandError:
            pipe.send("FAILED")
        done, result = pipe.receive()
        assert done == "DONE"
        return result


def check_redis(db: Services, probe: Path) -> None:
    redis_checks.verify(db.cache)
    key = "login:lockout:account-a"
    # Use a fresh native process for each call to exclude any in-memory state.
    assert lockout(db, probe, "CHECK") == "open"
    for expected in ["open"] * 4 + ["locked"]:
        assert lockout(db, probe, "FAIL") == expected
        assert lockout(db, probe, "CHECK") == expected
    assert lockout(db, probe, "CHECK", "account-b") == "open"
    with db.unavailable(db.redis):
        for action in ["CHECK", "FAIL", "CLEAR"]:
            assert lockout(db, probe, action) == "unavailable"
    assert db.cache_value("GET", key) == "5"
    assert lockout(db, probe, "CLEAR") == "cleared"
    assert db.cache_value("GET", key) is None
    with ThreadPoolExecutor(max_workers=8) as clients:
        results = list(clients.map(lambda _: lockout(db, probe, "FAIL"), range(8)))
    assert sorted(results) == ["locked"] * 4 + ["open"] * 4, results
    assert db.cache_value("GET", key) == "8"
    # A key left over from an interrupted INCR/EXPIRE sequence has no clock.
    db.cache("SET", key, "5")
    assert lockout(db, probe, "CHECK") == "unavailable"
    assert lockout(db, probe, "FAIL") == "unavailable"
    assert db.cache("PTTL", key) == "-1" and db.cache_value("GET", key) == "5"
    for invalid in ("", "MISSING", "0", "01", "4294967296"):
        db.cache("SET", key, invalid, "EX", "900")
        assert lockout(db, probe, "CHECK") == "unavailable"
    assert lockout(db, probe, "CLEAR") == "cleared"
    assert lockout(db, probe, "CHECK") == "open"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=Path("game"),
                        help="Local original Git repository containing the pinned commit")
    binaries = Path("bazel-bin/online")
    parser.add_argument("--redis", type=Path, default=binaries / "redis/probe/probe")
    parser.add_argument("--turns", type=Path, default=binaries / "turns/probe/probe")
    parser.add_argument("--health", type=Path, default=binaries / "health/probe/probe")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions are required. Remove -O and PYTHONOPTIMIZE.")
    if sys.platform != "linux":
        parser.error("Run this lab on Linux, including WSL 2, where Rattle binaries run.")
    # Verify local inputs before starting any containers.
    script = schema.bootstrap(args.reference)
    redis = args.redis.resolve(strict=True)
    turns = args.turns.resolve(strict=True)
    health = args.health.resolve(strict=True)
    with isolated() as db:
        check_schema(db, script)
        print("PASS  PostgreSQL 16, 107 pinned migrations, 87 tables, 2 enums and drift controls", flush=True)
        transactions.verify(db, turns)
        print("PASS  Native turn service, concurrent updates, stale versions, rollback and lost reply", flush=True)
        check_redis(db, redis)
        print("PASS  Redis 7, concurrent failures, lockout, expiry and reset", flush=True)
        health_checks.verify(db, health)
        print("PASS  Native HTTP probes, outages, timeouts, overlapping requests and drain", flush=True)
    print("PASS  Disposed of both isolated services")


def _terminate(signum, _frame):
    # Unwind the context managers even if a job runner cancels the lab.
    signal.signal(signum, signal.SIG_IGN)
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _terminate)
    main()
