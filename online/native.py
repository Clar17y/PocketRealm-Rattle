"""Bounded test channels for the native Rattle probes."""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import select
import subprocess
import time


class Channel:
    """A single test-only line protocol, with bounded reads on Linux pipes."""

    def __init__(self, process: subprocess.Popen):
        self.process = process
        self.buffer = bytearray()

    def send(self, *fields: str | int) -> None:
        values = list(map(str, fields))
        if not all(v.isascii() and v.isprintable() for v in values):
            raise ValueError("Unexpected control character in test data")
        line = "\t".join(values) + "\n"
        self.process.stdin.write(line.encode("ascii"))
        self.process.stdin.flush()

    def receive(self) -> list[str]:
        deadline = time.monotonic() + 8
        while b"\n" not in self.buffer:
            remaining = deadline - time.monotonic()
            stream = self.process.stdout
            if remaining <= 0 or not select.select([stream], [], [], remaining)[0]:
                raise TimeoutError("Native probe did not flush its next reply")
            chunk = os.read(stream.fileno(), 1024)
            if not chunk or len(self.buffer) + len(chunk) > 2048:
                raise RuntimeError("Missing or oversized probe reply")
            self.buffer.extend(chunk)
        line, _, self.buffer = self.buffer.partition(b"\n")
        return line.decode("ascii").split("\t")


@contextmanager
def channel(path: Path, *args: int, server: bool = False):
    """Stop only the child started by this test, including after an assertion fails."""
    with subprocess.Popen([path, *map(str, args)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as p:
        try:
            pipe = Channel(p)
            yield pipe
            if not server:
                p.stdin.close()
                if p.wait(timeout=5) or pipe.buffer or p.stdout.read(1):
                    raise RuntimeError("Unexpected probe output or exit status")
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
