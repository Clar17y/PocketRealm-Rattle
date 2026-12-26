"""Integration checks for online/redis/record_failure.lua against Redis 7."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
from typing import Callable
import uuid

CommandFn = Callable[..., str]

RECORD = Path(__file__).with_name("record_failure.lua").read_text(encoding="utf-8")
READ = Path(__file__).with_name("read_counter.lua").read_text(encoding="utf-8")


def _expect_error(fn: Callable[[], str], reason: str) -> None:
    try:
        result = fn()
    except RuntimeError as error:
        if reason not in str(error):
            raise
        return
    raise AssertionError(f"Expected {reason}, got {result!r}")


def verify(command: CommandFn) -> None:
    """Run Redis 7 integration checks against disposable login:lockout keys."""
    script = RECORD
    run_id = uuid.uuid4().hex[:8]
    created_keys: list[str] = []

    def make_key(name: str) -> str:
        key = f"login:lockout:check-{run_id}-{name}"
        created_keys.append(key)
        return key

    try:
        # 1. Concurrent failures below threshold (4 < 5): atomic count & single initial TTL.
        k_below = make_key("below")
        with ThreadPoolExecutor(max_workers=4) as pool:
            counts = list(pool.map(lambda _: int(command("EVAL", script, "1", k_below, "900")), range(4)))
        assert sorted(counts) == [1, 2, 3, 4], f"Unexpected below-threshold counts: {counts}"
        assert command("GET", k_below) == "4"
        pttl_below = int(command("PTTL", k_below))
        assert 0 < pttl_below <= 900_000, f"Unexpected PTTL: {pttl_below}"

        # 2. Concurrent failures over threshold (12 >= 5): no lost increments, locked out.
        k_over = make_key("over")
        with ThreadPoolExecutor(max_workers=8) as pool:
            counts = list(pool.map(lambda _: int(command("EVAL", script, "1", k_over, "900")), range(12)))
        assert sorted(counts) == list(range(1, 13)), f"Unexpected over-threshold counts: {counts}"
        assert int(command("GET", k_over)) >= 5
        pttl_over = int(command("PTTL", k_over))
        assert 0 < pttl_over <= 900_000, f"Unexpected PTTL: {pttl_over}"

        # 3. No window extension on retries (even if a larger TTL argument is passed).
        k_no_ext = make_key("noext")
        assert command("EVAL", script, "1", k_no_ext, "120") == "1"
        expiry = int(command("PEXPIRETIME", k_no_ext))
        assert expiry > 0
        assert command("EVAL", script, "1", k_no_ext, "900") == "2"
        assert int(command("PEXPIRETIME", k_no_ext)) == expiry

        # 4. Fresh window after live expiry (1s TTL, bounded poll).
        k_exp = make_key("expiry")
        assert command("EVAL", script, "1", k_exp, "1") == "1"
        deadline = time.monotonic() + 3.5
        while time.monotonic() < deadline:
            if command("PTTL", k_exp) == "-2":
                break
            time.sleep(0.05)
        assert command("PTTL", k_exp) == "-2", "Key did not expire within 3.5s"
        assert command("GET", k_exp) == ""
        assert command("EVAL", script, "1", k_exp, "900") == "1"
        assert int(command("PTTL", k_exp)) > 1_000

        # 5. Success reset via DEL and account independence.
        k_acct_a = make_key("acct-a")
        k_acct_b = make_key("acct-b")
        for i in range(1, 6):
            assert command("EVAL", script, "1", k_acct_a, "900") == str(i)
        assert int(command("GET", k_acct_a)) >= 5
        assert command("GET", k_acct_b) == ""
        assert command("EVAL", script, "1", k_acct_b, "900") == "1"
        assert command("EVAL", script, "1", k_acct_b, "900") == "2"
        assert command("DEL", k_acct_a) == "1"
        assert command("GET", k_acct_a) == ""
        assert command("PTTL", k_acct_a) == "-2"
        assert command("GET", k_acct_b) == "2"
        assert int(command("PTTL", k_acct_b)) > 0
        assert command("EVAL", script, "1", k_acct_a, "900") == "1"

        # 6. Wrong key type: rejected without mutation.
        k_wrong = make_key("wrongtype")
        command("LPUSH", k_wrong, "item")
        _expect_error(lambda: command("EVAL", script, "1", k_wrong, "900"), "WRONGTYPE")
        assert command("TYPE", k_wrong) == "list"
        assert command("LLEN", k_wrong) == "1"
        assert command("PTTL", k_wrong) == "-1"

        # 7. Corrupt / non-integer counter values: rejected without mutation.
        for label, bad_val in enumerate(["abc", "-1", "1.5", "0", "01", "4294967295"]):
            k_bad = make_key(f"bad-{label}")
            command("SET", k_bad, bad_val, "PX", "50000")
            pttl_before = int(command("PTTL", k_bad))
            _expect_error(lambda k=k_bad: command("EVAL", script, "1", k, "900"), "corrupt counter")
            assert command("GET", k_bad) == bad_val
            pttl_now = int(command("PTTL", k_bad))
            assert 0 < pttl_now <= pttl_before

        # 8. Invalid TTLs and argument shapes: rejected without mutation on missing or existing keys.
        k_valid = make_key("valid-for-invalid-args")
        command("SET", k_valid, "2", "PX", "50000")
        pttl_valid = int(command("PTTL", k_valid))
        k_missing = make_key("missing-for-invalid-args")

        for bad_ttl in ("0", "-5", "abc", "1.5", "", "2147483648"):
            _expect_error(lambda t=bad_ttl: command("EVAL", script, "1", k_missing, t), "invalid TTL")
            assert command("TYPE", k_missing) == "none"
            _expect_error(lambda t=bad_ttl: command("EVAL", script, "1", k_valid, t), "invalid TTL")
            assert command("GET", k_valid) == "2"
            assert 0 < int(command("PTTL", k_valid)) <= pttl_valid

        for args in [("0", "900"), ("2", k_valid, k_missing, "900"),
                     ("1", k_valid), ("1", k_valid, "900", "extra")]:
            _expect_error(lambda: command("EVAL", script, *args), "wrong number")
        assert command("GET", k_valid) == "2"
        assert command("TYPE", k_missing) == "none"

        # 9. Legacy counter lacking expiry (TTL == -1): rejected without mutation.
        k_legacy = make_key("legacy-no-ttl")
        command("SET", k_legacy, "3")
        assert command("PTTL", k_legacy) == "-1"
        _expect_error(lambda: command("EVAL", script, "1", k_legacy, "900"), "missing expiry")
        assert command("GET", k_legacy) == "3"
        assert command("PTTL", k_legacy) == "-1"
    finally:
        if created_keys:
            command("DEL", *created_keys)
