#!/usr/bin/env python3
"""Isolated Linux filesystem black-box tests for //realm/save:localsave via //realm/save/probe:probe."""

import argparse
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path


MAX_PAYLOAD_LEN = 65_536


class Probe:
    """Interactive handle to a running Rattle probe subprocess."""

    def __init__(self, binary: str, directory: str, timeout: float = 5.0, *, preexec_fn=None):
        self.timeout = timeout
        self.proc = subprocess.Popen(
            [binary, directory],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            preexec_fn=preexec_fn,
        )

    def send(self, command: str) -> str:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()
        deadline = time.monotonic() + self.timeout
        # Use select on Linux to guard against any unexpected blocking (e.g. FIFO open).
        import select

        rlist, _, _ = select.select([self.proc.stdout], [], [], max(0.0, deadline - time.monotonic()))
        if not rlist:
            self.proc.kill()
            raise TimeoutError(f"probe timed out on command: {command}")
        line = self.proc.stdout.readline()
        if line == "":
            stderr = self.proc.stderr.read() if self.proc.stderr else ""
            rc = self.proc.wait(timeout=1.0)
            raise RuntimeError(f"probe exited unexpectedly (rc={rc}) on {command!r}; stderr={stderr!r}")
        return line.rstrip("\n")

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.send("QUIT")
                self.proc.wait(timeout=2.0)
            except Exception:
                self.proc.kill()
                self.proc.wait(timeout=2.0)

    def __enter__(self) -> "Probe":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def hex_tok(data: bytes) -> str:
    return "EMPTY" if len(data) == 0 else "HEX:" + data.hex()


def fill_tok(length: int, byte_val: int) -> str:
    return f"FILL:{length}:{byte_val:02x}"


def parse_some(reply: str) -> bytes:
    assert reply.startswith("SOME "), f"expected SOME, got {reply!r}"
    return bytes.fromhex(reply[5:])


def assert_err(reply: str, directory: str, expected_substr: str = "") -> None:
    assert reply.startswith("ERR "), f"expected ERR, got {reply!r}"
    assert directory not in reply, f"error leaked local directory path: {reply!r}"
    if expected_substr:
        assert expected_substr in reply, f"expected {expected_substr!r} in {reply!r}"


def test_open_validation(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-open-") as base:
        # Empty path rejected.
        with Probe(binary, "") as p:
            assert_err(p.send("OPEN"), base, "empty")

        # Nonexistent directory rejected and NOT created.
        missing = os.path.join(base, "does-not-exist")
        with Probe(binary, missing) as p:
            assert_err(p.send("OPEN"), missing, "does not exist")
        assert not os.path.exists(missing), "Store::open must not create missing directories"

        # Regular file passed as directory rejected.
        reg = os.path.join(base, "regular.file")
        with open(reg, "wb") as f:
            f.write(b"not a dir")
        with Probe(binary, reg) as p:
            assert_err(p.send("OPEN"), reg, "not an accessible directory")

        # FIFO passed as directory rejected immediately without blocking.
        fifo = os.path.join(base, "dir.fifo")
        os.mkfifo(fifo)
        with Probe(binary, fifo, timeout=2.0) as p:
            assert_err(p.send("OPEN"), fifo, "not an accessible directory")


def test_fresh_open_and_initial_commit(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-fresh-") as d:
        payload = b"hello\x00pocket\xffrealm\n"
        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            assert p.send("READ") == "NONE"
            assert p.send(f"COMMIT NONE {hex_tok(payload)}") == "TRUE"
            assert parse_some(p.send("READ")) == payload

        entries = sorted(os.listdir(d))
        assert entries == ["realm.save"], f"unexpected directory entries: {entries}"
        save_path = os.path.join(d, "realm.save")
        with open(save_path, "rb") as f:
            assert f.read() == payload
        mode = stat.S_IMODE(os.lstat(save_path).st_mode)
        assert mode & 0o077 == 0, f"expected private save file permissions, got {oct(mode)}"


def test_second_owner_conflict(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-lock-") as d:
        with Probe(binary, d) as p1, Probe(binary, d) as p2:
            assert p1.send("OPEN") == "OK"
            # Competing open in the same process.
            assert_err(p1.send("OPEN_SECOND"), d, "already locked")
            # Competing open in a second OS process.
            assert_err(p2.send("OPEN"), d, "already locked")

            # After first owner drops Store, second owner acquires lock.
            assert p1.send("CLOSE") == "OK"
            assert p2.send("OPEN") == "OK"
            assert_err(p1.send("OPEN"), d, "already locked")
            assert p2.send(f"COMMIT NONE {hex_tok(b'before-kill')}") == "TRUE"

            # Abrupt SIGKILL releases kernel flock while preserving committed snapshot.
            p2.proc.kill()
            p2.proc.wait(timeout=2.0)
            assert p1.send("OPEN") == "OK"
            assert parse_some(p1.send("READ")) == b"before-kill"

        # After both processes exit, a fresh process acquires lock cleanly.
        with Probe(binary, d) as p3:
            assert p3.send("OPEN") == "OK"
            assert parse_some(p3.send("READ")) == b"before-kill"


def test_compare_conflicts_and_updates(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-cas-") as d:
        v1 = b"snapshot-v1"
        v2 = b"snapshot-v2-updated"
        v3 = b"snapshot-v3-final"
        stale = b"snapshot-stale"

        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            # Absent file: expecting Some fails with Ok(false) and leaves file absent.
            assert p.send(f"COMMIT {hex_tok(v1)} {hex_tok(v2)}") == "FALSE"
            assert p.send("READ") == "NONE"

            # Initial create succeeds.
            assert p.send(f"COMMIT NONE {hex_tok(v1)}") == "TRUE"
            assert parse_some(p.send("READ")) == v1

            # Conflicting create (expecting None when present) fails with Ok(false).
            assert p.send(f"COMMIT NONE {hex_tok(v2)}") == "FALSE"
            assert parse_some(p.send("READ")) == v1

            # Stale expected fails with Ok(false).
            assert p.send(f"COMMIT {hex_tok(stale)} {hex_tok(v2)}") == "FALSE"
            assert parse_some(p.send("READ")) == v1

            # Empty expected mismatches non-empty snapshot.
            assert p.send(f"COMMIT EMPTY {hex_tok(v2)}") == "FALSE"
            assert parse_some(p.send("READ")) == v1

            # Valid update succeeds.
            assert p.send(f"COMMIT {hex_tok(v1)} {hex_tok(v2)}") == "TRUE"
            assert parse_some(p.send("READ")) == v2

            # Identical-bytes update with matching expected succeeds.
            assert p.send(f"COMMIT {hex_tok(v2)} {hex_tok(v2)}") == "TRUE"
            assert parse_some(p.send("READ")) == v2

            # Repeated update succeeds.
            assert p.send(f"COMMIT {hex_tok(v2)} {hex_tok(v3)}") == "TRUE"
            assert parse_some(p.send("READ")) == v3

        assert sorted(os.listdir(d)) == ["realm.save"]


def test_process_restart(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-restart-") as d:
        v1 = bytes(range(256))
        v2 = b"\x00\x01\x02restart-payload\xfe\xff"
        v3 = b"post-restart-commit"

        with Probe(binary, d) as p1:
            assert p1.send("OPEN") == "OK"
            assert p1.send(f"COMMIT NONE {hex_tok(v1)}") == "TRUE"
            assert p1.send(f"COMMIT {hex_tok(v1)} {hex_tok(v2)}") == "TRUE"

        with Probe(binary, d) as p2:
            assert p2.send("OPEN") == "OK"
            assert parse_some(p2.send("READ")) == v2
            assert p2.send(f"COMMIT {hex_tok(v1)} {hex_tok(v3)}") == "FALSE"
            assert p2.send(f"COMMIT {hex_tok(v2)} {hex_tok(v3)}") == "TRUE"

        with Probe(binary, d) as p3:
            assert p3.send("OPEN") == "OK"
            assert parse_some(p3.send("READ")) == v3


def test_bounded_payloads(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-bounds-") as d:
        one_byte = b"\x42"
        max_bytes = bytes([0x5A]) * MAX_PAYLOAD_LEN

        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            # Empty payload rejected on create.
            assert_err(p.send("COMMIT NONE EMPTY"), d, "must not be empty")
            assert p.send("READ") == "NONE"

            # Oversize payload rejected on create.
            assert_err(p.send(f"COMMIT NONE {fill_tok(MAX_PAYLOAD_LEN + 1, 0x7E)}"), d, "exceeds maximum size")
            assert p.send("READ") == "NONE"

            # Minimum 1-byte payload succeeds.
            assert p.send(f"COMMIT NONE {hex_tok(one_byte)}") == "TRUE"
            assert parse_some(p.send("READ")) == one_byte

            # Empty payload rejected on update; existing snapshot untouched.
            assert_err(p.send(f"COMMIT {hex_tok(one_byte)} EMPTY"), d, "must not be empty")
            assert parse_some(p.send("READ")) == one_byte

            # Maximum 65536-byte payload succeeds.
            assert p.send(f"COMMIT {hex_tok(one_byte)} {fill_tok(MAX_PAYLOAD_LEN, 0x5A)}") == "TRUE"
            assert parse_some(p.send("READ")) == max_bytes

            # 65537-byte payload rejected on update; 65536-byte snapshot untouched.
            assert_err(
                p.send(f"COMMIT {fill_tok(MAX_PAYLOAD_LEN, 0x5A)} {fill_tok(MAX_PAYLOAD_LEN + 1, 0x33)}"),
                d,
                "exceeds maximum size",
            )
            assert parse_some(p.send("READ")) == max_bytes


def test_invalid_state_files(binary: str) -> None:
    # 1. Empty realm.save (0 bytes)
    with tempfile.TemporaryDirectory(prefix="localsave-empty-") as d:
        save_path = os.path.join(d, "realm.save")
        open(save_path, "wb").close()
        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            assert_err(p.send("READ"), d, "empty")
            assert_err(p.send(f"COMMIT NONE {hex_tok(b'abc')}"), d, "empty")
            assert_err(p.send(f"COMMIT EMPTY {hex_tok(b'abc')}"), d, "empty")
        assert os.path.getsize(save_path) == 0

    # 2. Oversize realm.save (65537 bytes)
    with tempfile.TemporaryDirectory(prefix="localsave-oversize-") as d:
        save_path = os.path.join(d, "realm.save")
        with open(save_path, "wb") as f:
            f.write(b"x" * (MAX_PAYLOAD_LEN + 1))
        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            assert_err(p.send("READ"), d, "exceeds maximum size")
            assert_err(p.send(f"COMMIT NONE {hex_tok(b'abc')}"), d, "exceeds maximum size")
        assert os.path.getsize(save_path) == MAX_PAYLOAD_LEN + 1

    # 3. Symlink realm.save to valid regular file
    with tempfile.TemporaryDirectory(prefix="localsave-symlink-") as d:
        target = os.path.join(d, "outside.dat")
        with open(target, "wb") as f:
            f.write(b"secret-target")
        save_path = os.path.join(d, "realm.save")
        os.symlink(target, save_path)
        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            assert_err(p.send("READ"), d, "symlink")
            assert_err(p.send(f"COMMIT {hex_tok(b'secret-target')} {hex_tok(b'new')}"), d, "symlink")
        assert os.path.islink(save_path)
        with open(target, "rb") as f:
            assert f.read() == b"secret-target"

    # 4. Dangling symlink realm.save (must NOT be treated as None!)
    with tempfile.TemporaryDirectory(prefix="localsave-dangling-") as d:
        save_path = os.path.join(d, "realm.save")
        os.symlink(os.path.join(d, "missing-target"), save_path)
        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            assert_err(p.send("READ"), d, "symlink")
            assert_err(p.send(f"COMMIT NONE {hex_tok(b'new')}"), d, "symlink")
        assert os.path.islink(save_path)

    # 5. Directory named realm.save
    with tempfile.TemporaryDirectory(prefix="localsave-dir-") as d:
        save_path = os.path.join(d, "realm.save")
        os.mkdir(save_path)
        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            assert_err(p.send("READ"), d, "regular file")
            assert_err(p.send(f"COMMIT NONE {hex_tok(b'new')}"), d, "regular file")
        assert os.path.isdir(save_path)

    # 6. FIFO (named pipe) named realm.save — must fail immediately without blocking!
    with tempfile.TemporaryDirectory(prefix="localsave-fifo-") as d:
        save_path = os.path.join(d, "realm.save")
        os.mkfifo(save_path)
        with Probe(binary, d, timeout=2.0) as p:
            assert p.send("OPEN") == "OK"
            assert_err(p.send("READ"), d, "regular file")
            assert_err(p.send(f"COMMIT NONE {hex_tok(b'new')}"), d, "regular file")
        assert stat.S_ISFIFO(os.lstat(save_path).st_mode)

    # 7. Unreadable regular file realm.save (mode 0000) — must error, NOT return None!
    if os.geteuid() != 0:
        with tempfile.TemporaryDirectory(prefix="localsave-noperm-") as d:
            save_path = os.path.join(d, "realm.save")
            with open(save_path, "wb") as f:
                f.write(b"unreadable")
            os.chmod(save_path, 0o000)
            try:
                with Probe(binary, d) as p:
                    assert p.send("OPEN") == "OK"
                    assert_err(p.send("READ"), d, "failed to open")
                    assert_err(p.send(f"COMMIT NONE {hex_tok(b'new')}"), d, "failed to open")
            finally:
                os.chmod(save_path, 0o600)


def test_commit_errors_before_rename(binary: str) -> None:
    if os.geteuid() == 0:
        return
    with tempfile.TemporaryDirectory(prefix="localsave-ro-") as d:
        unrelated = os.path.join(d, "keep.txt")
        orphan = os.path.join(d, ".realm.save.tmp.99999.0")
        with open(unrelated, "wb") as f:
            f.write(b"do-not-delete")
        with open(orphan, "wb") as f:
            f.write(b"partial-from-other-run")

        with Probe(binary, d) as p:
            assert p.send("OPEN") == "OK"
            # Read-only dir on initial commit: fails before rename, dir stays clean.
            os.chmod(d, 0o500)
            try:
                assert_err(p.send(f"COMMIT NONE {hex_tok(b'v1')}"), d, "temporary save file")
            finally:
                os.chmod(d, 0o700)
            assert p.send("READ") == "NONE"

            # Commit v1 while writable.
            assert p.send(f"COMMIT NONE {hex_tok(b'v1')}") == "TRUE"

            # Make dir read-only again while Store is open -> update fails before rename.
            os.chmod(d, 0o500)
            try:
                assert_err(p.send(f"COMMIT {hex_tok(b'v1')} {hex_tok(b'v2')}"), d, "temporary save file")
            finally:
                os.chmod(d, 0o700)

            # Previous snapshot, unrelated file, and orphan are all preserved.
            assert parse_some(p.send("READ")) == b"v1"
            assert sorted(os.listdir(d)) == [".realm.save.tmp.99999.0", "keep.txt", "realm.save"]
            assert open(unrelated, "rb").read() == b"do-not-delete"
            assert open(orphan, "rb").read() == b"partial-from-other-run"

            # Subsequent commit succeeds after dir becomes writable again.
            assert p.send(f"COMMIT {hex_tok(b'v1')} {hex_tok(b'v2')}") == "TRUE"
            assert parse_some(p.send("READ")) == b"v2"


def test_orphaned_temp_files_preserved(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-orphan-") as d:
        unrelated = os.path.join(d, "notes.txt")
        foreign_orphan = os.path.join(d, ".realm.save.tmp.424242.7")
        with open(unrelated, "wb") as f:
            f.write(b"unrelated-user-file")
        with open(foreign_orphan, "wb") as f:
            f.write(b"foreign-orphan-bytes")

        with Probe(binary, d) as p:
            pid_reply = p.send("PID")
            assert pid_reply.startswith("PID "), f"unexpected PID reply: {pid_reply!r}"
            probe_pid = int(pid_reply.split()[1])

            # Plant colliding orphaned temp files and a colliding dangling symlink
            # for this exact probe PID's first sequence numbers (0, 1, 2).
            collide0 = os.path.join(d, f".realm.save.tmp.{probe_pid}.0")
            collide1 = os.path.join(d, f".realm.save.tmp.{probe_pid}.1")
            collide2 = os.path.join(d, f".realm.save.tmp.{probe_pid}.2")
            with open(collide0, "wb") as f:
                f.write(b"collide-orphan-0")
            with open(collide1, "wb") as f:
                f.write(b"collide-orphan-1")
            os.symlink(os.path.join(d, "nowhere"), collide2)

            assert p.send("OPEN") == "OK"
            assert p.send(f"COMMIT NONE {hex_tok(b'first')}") == "TRUE"
            assert p.send(f"COMMIT {hex_tok(b'first')} {hex_tok(b'second')}") == "TRUE"
            assert parse_some(p.send("READ")) == b"second"

        expected_entries = sorted([
            ".realm.save.tmp.424242.7",
            f".realm.save.tmp.{probe_pid}.0",
            f".realm.save.tmp.{probe_pid}.1",
            f".realm.save.tmp.{probe_pid}.2",
            "notes.txt",
            "realm.save",
        ])
        assert sorted(os.listdir(d)) == expected_entries, f"unexpected entries: {sorted(os.listdir(d))}"
        assert open(unrelated, "rb").read() == b"unrelated-user-file"
        assert open(foreign_orphan, "rb").read() == b"foreign-orphan-bytes"
        assert open(collide0, "rb").read() == b"collide-orphan-0"
        assert open(collide1, "rb").read() == b"collide-orphan-1"
        assert os.path.islink(collide2)
        assert open(os.path.join(d, "realm.save"), "rb").read() == b"second"


def test_character_isolation(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-names-") as d:
        base = Path(d)
        start = hex_tok(b"revision 0")
        first = hex_tok(b"revision 1:A")
        second = hex_tok(b"revision 1:B")
        longest = "z" * 32
        with Probe(binary, d) as p, Probe(binary, d) as other:
            assert p.send("OPEN") == "OK"
            assert p.send("CHARACTERS") == "NAMES"
            assert p.send("READ_CHARACTER Ada") == "NONE"
            assert p.send(f"COMMIT_CHARACTER Ada {start} {first}") == "FALSE"
            assert p.send(f"COMMIT_CHARACTER ada NONE {start}") == "TRUE"
            assert p.send("READ") == "NONE"
            assert p.send(f"COMMIT NONE {start}") == "TRUE"
            assert p.send(f"COMMIT_CHARACTER Ada NONE {start}") == "TRUE"
            assert_err(other.send("OPEN"), d, "already locked")
            ada = base / "character-Ada.save"
            before = ada.stat()
            assert p.send(f"COMMIT_CHARACTER Ada NONE {first}") == "FALSE"
            assert p.send(f"COMMIT_CHARACTER Ada {second} {first}") == "FALSE"
            assert ada.stat().st_ino == before.st_ino and ada.stat().st_mtime_ns == before.st_mtime_ns
            assert p.send(f"COMMIT_CHARACTER Ada {start} {first}") == "TRUE"
            assert parse_some(p.send("READ_CHARACTER ada")) == b"revision 0"
            assert p.send(f"COMMIT_CHARACTER ada {start} {second}") == "TRUE"
            assert p.send(f"COMMIT_CHARACTER Ada {second} {start}") == "FALSE"
            assert p.send(f"COMMIT_CHARACTER {longest} NONE HEX:00") == "TRUE"
            assert p.send("COMMIT_CHARACTER 9_A NONE HEX:ff") == "TRUE"
            assert p.send("CHARACTERS") == f"NAMES 9_A Ada ada {longest}"
            assert parse_some(p.send("READ")) == b"revision 0"
            assert p.send(f"COMMIT {start} HEX:42") == "TRUE"
            p.proc.kill()
            p.proc.wait(timeout=2.0)
            assert other.send("OPEN") == "OK"
            assert other.send("CHARACTERS") == f"NAMES 9_A Ada ada {longest}"
            assert parse_some(other.send("READ_CHARACTER Ada")) == b"revision 1:A"
            assert parse_some(other.send("READ_CHARACTER ada")) == b"revision 1:B"
            assert parse_some(other.send("READ")) == b"B"
        files = {
            "realm.save": b"B", "character-Ada.save": b"revision 1:A",
            "character-ada.save": b"revision 1:B", "character-9_A.save": b"\xff",
            f"character-{longest}.save": b"\0",
        }
        assert {f.name: f.read_bytes() for f in base.iterdir()} == files
        assert all(f.stat().st_mode & 0o077 == 0 for f in base.iterdir())


def test_character_races_and_limits(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-race-") as d, Probe(binary, d) as p:
        assert p.send("OPEN") == "OK"
        over = fill_tok(MAX_PAYLOAD_LEN + 1, 0xFF)
        full = fill_tok(MAX_PAYLOAD_LEN, 0xAA)
        assert_err(p.send("COMMIT_CHARACTER Alice NONE EMPTY"), d, "must not be empty")
        assert_err(p.send(f"COMMIT_CHARACTER Alice NONE {over}"), d, "exceeds maximum size")
        assert p.send("READ_CHARACTER Alice") == "NONE"
        assert sorted(p.send("RACE_CHARACTER Alice NONE HEX:00").split()) == ["FALSE", "TRUE"]
        assert sorted(p.send(f"RACE_CHARACTER Alice HEX:00 {full}").split()) == ["FALSE", "TRUE"]
        assert_err(p.send(f"COMMIT_CHARACTER Alice {full} {over}"), d, "exceeds maximum size")
        assert parse_some(p.send("READ_CHARACTER Alice")) == b"\xaa" * MAX_PAYLOAD_LEN
        assert os.listdir(d) == ["character-Alice.save"]


def test_character_boundaries(binary: str) -> None:
    with tempfile.TemporaryDirectory(prefix="localsave-boundaries-") as d, Probe(binary, d) as p:
        assert p.send("OPEN") == "OK"
        for name in ("", "xy", "a" * 33, "a/b", "a\\b", "a\tb", "a\0b", "René", "x%2Fy", "realm.save"):
            assert_err(p.send(f"READ_CHARACTER {name}"), d, "invalid character name")
            assert_err(p.send(f"COMMIT_CHARACTER {name} NONE HEX:01"), d, "invalid character name")
        assert os.listdir(d) == []

        base = Path(d)
        root = base / "realm.save"
        root.write_bytes(b"root")
        (base / "character-Good.save").write_bytes(b"good")
        for name in ("character-ab.save", "character-a.b.save", "character-Bad.save.tmp",
                     "character-René.save", "character-\udcff.save", ".realm.save.tmp.1.0", "notes"):
            (base / name).write_bytes(b"ignored")
        (base / "character-Link.save").symlink_to(root)
        (base / "character-Dangling.save").symlink_to(base / "missing")
        os.link(root, base / "character-Alias.save")
        (base / "character-Dir.save").mkdir()
        os.mkfifo(base / "character-Pipe.save")
        (base / "character-Empty.save").touch()
        (base / "character-Huge.save").write_bytes(b"x" * (MAX_PAYLOAD_LEN + 1))
        assert p.send("CHARACTERS") == "NAMES Good"
        for name, reason in (("Link", "symlink"), ("Dangling", "symlink"), ("Alias", "hard links"),
                             ("Dir", "regular file"), ("Pipe", "regular file"), ("Empty", "empty"),
                             ("Huge", "exceeds maximum size")):
            target = base / f"character-{name}.save"
            before = target.lstat()
            assert_err(p.send(f"READ_CHARACTER {name}"), d, reason)
            for expected in ("NONE", hex_tok(b"root")):
                assert_err(p.send(f"COMMIT_CHARACTER {name} {expected} HEX:42"), d, reason)
            assert target.lstat().st_ino == before.st_ino
        assert root.read_bytes() == b"root"
        assert parse_some(p.send("READ_CHARACTER Good")) == b"good"
        assert p.send("CHARACTERS") == "NAMES Good"
        if os.geteuid() != 0:
            good = base / "character-Good.save"
            good.chmod(0)
            try:
                assert_err(p.send("READ_CHARACTER Good"), d, "failed to open")
                assert_err(p.send("COMMIT_CHARACTER Good NONE HEX:42"), d, "failed to open")
                base.chmod(0o100)
                assert_err(p.send("CHARACTERS"), d, "failed to list")
            finally:
                base.chmod(0o700)
                good.chmod(0o600)
            assert good.read_bytes() == b"good"


def test_character_partial_write(binary: str) -> None:
    # Only the child is limited. After four bytes Linux returns EFBIG on the next write.
    def limit_child():
        import resource
        import signal
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (4, 4))

    with tempfile.TemporaryDirectory(prefix="localsave-partial-") as d:
        with Probe(binary, d, preexec_fn=limit_child) as p:
            assert p.send("OPEN") == "OK"
            assert p.send("COMMIT_CHARACTER Ada NONE HEX:01") == "TRUE"
            for name, expected in (("Bob", "NONE"), ("Ada", "HEX:01")):
                assert_err(p.send(f"COMMIT_CHARACTER {name} {expected} FILL:8:ab"), d, "failed to prepare temporary save file")
                assert os.listdir(d) == ["character-Ada.save"]
                assert p.send("READ_CHARACTER Bob") == "NONE"
                assert parse_some(p.send("READ_CHARACTER Ada")) == b"\x01"
            assert p.send("COMMIT_CHARACTER Ada HEX:01 HEX:02") == "TRUE"


def main() -> int:
    parser = argparse.ArgumentParser(description="Black-box filesystem tests for localsave")
    parser.add_argument("--probe", required=True, help="Path to compiled //realm/save/probe:probe binary")
    args = parser.parse_args()

    tests = [
        test_open_validation,
        test_fresh_open_and_initial_commit,
        test_second_owner_conflict,
        test_compare_conflicts_and_updates,
        test_process_restart,
        test_bounded_payloads,
        test_invalid_state_files,
        test_commit_errors_before_rename,
        test_orphaned_temp_files_preserved,
        test_character_isolation,
        test_character_races_and_limits,
        test_character_boundaries,
        test_character_partial_write,
    ]

    t0 = time.monotonic()
    for fn in tests:
        ts = time.monotonic()
        fn(args.probe)
        dt = time.monotonic() - ts
        print(f"PASS {fn.__name__} ({dt:.3f}s)")
    print(f"ALL {len(tests)} TESTS PASSED ({time.monotonic() - t0:.3f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
