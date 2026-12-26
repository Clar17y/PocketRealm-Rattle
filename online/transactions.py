"""Run native turn service calls through a test-only PostgreSQL adapter."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import subprocess
from threading import Barrier

from .native import channel
from .sandbox import CommandError, Services

HERE = Path(__file__).resolve().parent
START = 1767225600000  # 2026-01-01T00:00:00.000Z, the fixture clock
UPDATE = (b"BEGIN;\nSET LOCAL lock_timeout = '750ms';\n"
          b"PREPARE bank_change(text, int, int, timestamp, int, int, timestamp) AS\n"
          + (HERE / "postgres/turn_bank.sql").read_bytes()
          + b"\nEXECUTE bank_change(:'id', :'balance', :'carry',"
            b" TIMESTAMP 'epoch' + :'seen'::bigint * INTERVAL '1 ms',"
            b" :'after', :'progress', TIMESTAMP 'epoch' + :'now'::bigint * INTERVAL '1 ms');\n")


@dataclass(frozen=True)
class Row:
    balance: int
    carry: int
    seen: int


def read(db: Services, player: str) -> Row | None:
    raw = db.sql(b"SELECT current_turns, regen_progress, "
                 b"(extract(epoch FROM last_regen_at) * 1000)::bigint "
                 b"FROM turn_banks WHERE player_id = :'id';", id=player)
    return Row(*map(int, raw.split("|"))) if raw else None


def write(db: Services, player: str, old: Row, new: Row, *, fail: bool = False) -> str:
    # RETURNING may emit a row even when the transaction subsequently aborts.
    # A successful psql exit after COMMIT is required before acknowledging it.
    sql = UPDATE + (b"SELECT 1/0;\n" if fail else b"") + b"COMMIT;\n"
    result = db.sql(sql, id=player, balance=old.balance, carry=old.carry, seen=old.seen,
                    after=new.balance, progress=new.carry, now=new.seen)
    if result not in ("", player):
        raise RuntimeError("Unexpected conditional update result")
    return "COMMITTED" if result else "CONFLICT"


def run(db: Services, probe: Path, player: str, amount: int, *, now: int = START,
        tier: int = 0, refund: int = 0, commit=write) -> tuple[list[str], int, int]:
    """The Rattle process owns the operation and retry loop. Count actual store calls."""
    reads = writes = 0
    observed = None
    with channel(probe) as pipe:
        pipe.send("RUN", tier, refund, amount, now)
        for _ in range(7):  # Three read/write pairs and one terminal response.
            fields = pipe.receive()
            if fields == ["READ"]:
                reads += 1
                observed = read(db, player)
                if observed is None:
                    pipe.send("MISSING")
                else:
                    pipe.send("ROW", observed.balance, observed.carry, observed.seen)
            elif fields[0] == "CAS":
                writes += 1
                old = Row(*map(int, fields[1:4]))
                new = Row(*map(int, fields[4:]))
                assert old == observed and new.seen == now
                observed = None
                pipe.send(commit(db, player, old, new))
            elif fields[0] == "DONE":
                return fields[1:], reads, writes
            else:
                raise AssertionError(f"Unexpected native request {fields[0]}")
        raise AssertionError("Retry budget exceeded")


def _race(db: Services, probe: Path, costs: tuple[int, int]) -> None:
    together = Barrier(2, timeout=15)

    def spend(amount: int):
        def simultaneous(db: Services, player: str, old: Row, new: Row) -> str:
            if old == Row(9, 0, START):
                together.wait()
            return write(db, player, old, new)
        return run(db, probe, "a", amount, commit=simultaneous)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(spend, costs))
    expected = ["insufficient", "saved"] if costs == (7, 7) else ["saved", "saved"]
    assert sorted(result[0] for result, _, _ in results) == expected, results
    assert sorted(reads for _, reads, _ in results) == [1, 2], results
    charged = 0
    for (result, reads, writes), amount in zip(results, costs, strict=True):
        if result == ["insufficient"]:
            assert (reads, writes) == (2, 1)
            continue
        _, before, after, progress, reported, wait = result
        assert reads == writes and int(before) - amount == int(after)
        assert int(reported) == amount and progress == "0"
        assert int(wait) == (64800 - int(after)) * 1000
        charged += amount
    assert read(db, "a") == Row(9 - charged, 0, START)
    assert read(db, "b") == Row(9, 0, START)


@contextmanager
def _hold_first_row(db: Services):
    # Synchronize on an actual SELECT FOR UPDATE, without guessing how long it takes.
    # The database releases an abandoned transaction even if the driver is interrupted.
    with subprocess.Popen(db.psql(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as p:
        assert p.stdin and p.stdout
        p.stdin.write(b"BEGIN;\nSET LOCAL idle_in_transaction_session_timeout='30s';\n"
                      b"SELECT player_id FROM turn_banks WHERE player_id='a' FOR UPDATE;\n")
        p.stdin.flush()
        with ThreadPoolExecutor(max_workers=1) as reader:
            try:
                if reader.submit(p.stdout.readline).result(timeout=8).strip() != b"a":
                    raise RuntimeError("Could not hold fixture row lock")
                yield
            finally:
                p.stdin.close()  # EOF rolls back the uncommitted lock holder.
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        if p.returncode:
            raise RuntimeError("Lock holder did not exit cleanly")


def verify(db: Services, probe: Path) -> None:
    # A dropped final newline must not turn an incomplete acknowledgement into
    # permission to report success, to retry, or even to claim a definite failure.
    for ack in ("COMMITTED", "CONFLICT", "FAILED", "UNKNOWN", "", "unexpected\n"):
        result = subprocess.run([probe], text=True, check=True, capture_output=True, timeout=5,
                                input="RUN\t0\t0\t1\t100\nROW\t8\t0\t100\n" + ack)
        assert result.stdout == "READ\nCAS\t8\t0\t100\t7\t0\t100\nDONE\treconcile\n"

    db.sql((HERE / "fixtures.sql").read_bytes())
    initial = Row(9, 0, START)
    projected = Row(8, 0, START)
    assert run(db, probe, "a", 0) == (["invalid"], 0, 0)
    assert run(db, probe, "missing", 1) == (["missing"], 1, 0)
    assert run(db, probe, "a", 1, now=START - 1) == (["invalid"], 1, 0)
    _race(db, probe, (7, 7))
    assert read(db, "a") == Row(2, 0, START)
    db.sql(b"UPDATE turn_banks SET current_turns = 9 WHERE player_id='a';")
    _race(db, probe, (7, 2))
    assert read(db, "a") == Row(0, 0, START)

    # Every field in the original version predicate matters independently.
    db.sql(b"UPDATE turn_banks SET current_turns = 9 WHERE player_id='a';")
    for stale in (Row(8, 0, START), Row(9, 1, START), Row(9, 0, START + 1)):
        assert write(db, "a", stale, projected) == "CONFLICT"

    def interfere(db: Services, player: str, old: Row, new: Row) -> str:
        db.sql(b"UPDATE turn_banks SET regen_progress=regen_progress+1 WHERE player_id=:'id';",
               id=player)
        return write(db, player, old, new)

    assert run(db, probe, "a", 1, commit=interfere) == (["exhausted"], 3, 3)
    assert read(db, "a") == Row(9, 3, START)
    db.sql(b"UPDATE turn_banks SET regen_progress=0 WHERE player_id='a';")

    def rollback(db: Services, player: str, old: Row, new: Row) -> str:
        try:
            write(db, player, old, new, fail=True)
        except CommandError as error:
            if "22012" not in str(error):  # division_by_zero injected after RETURNING
                raise
            return "FAILED"
        raise AssertionError("Fault was ignored")

    assert run(db, probe, "a", 1, commit=rollback) == (["failed"], 1, 1)
    assert read(db, "a") == initial

    with _hold_first_row(db):
        assert run(db, probe, "b", 1) == (["saved", "9", "8", "0", "1", "64792000"], 1, 1)
        try:
            write(db, "a", initial, projected)
        except CommandError as error:
            if "55P03" not in str(error):  # lock_not_available
                raise
        else:
            raise AssertionError("Conflicting writer missed the row lock")
    assert read(db, "a") == initial and read(db, "b") == projected

    def lost(db: Services, player: str, old: Row, new: Row) -> str:
        # Model a lost reply after a real commit, without disconnecting the network.
        assert write(db, player, old, new) == "COMMITTED"
        return "UNKNOWN"

    assert run(db, probe, "a", 1, commit=lost) == (["reconcile"], 1, 1)
    assert read(db, "a") == projected
    assert write(db, "a", initial, projected) == "CONFLICT"

    # Champion earns eleven tenths per second. A capped refund clears its carry.
    assert run(db, probe, "a", 1, tier=1, now=START + 1001)[0][:5] == [
        "saved", "9", "8", "10", "1"]
    assert read(db, "a") == Row(8, 10, START + 1001)
    assert run(db, probe, "a", 95040, tier=1, refund=1, now=START + 1001) == (
        ["saved", "8", "95040", "0", "95040", "null"], 1, 1)
    assert read(db, "a") == Row(95040, 0, START + 1001)

    # The original SQL checks current values, not a unique version. Once a
    # same-tick round trip restores all three fields the old predicate matches.
    before = read(db, "b")
    assert before == projected
    assert run(db, probe, "b", 1)[0][:3] == ["saved", "8", "7"]
    assert run(db, probe, "b", 1, refund=1)[0][:3] == ["saved", "7", "8"]
    assert read(db, "b") == before
    assert write(db, "b", before, Row(7, 0, START)) == "COMMITTED"
    assert read(db, "b") == Row(7, 0, START)

    capped = read(db, "a")
    assert run(db, probe, "a", 1, tier=1, refund=1, now=START + 1001) == (
        ["saved", "95040", "95040", "0", "1", "null"], 1, 1)
    assert read(db, "a") == capped
