"""Disposable test services. Nothing here accepts a database URL or container name."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import os
import re
import shutil
import subprocess
import time
import uuid

from .postgres.schema import TARGET_DATABASE

PG_IMAGE = "postgres:16-alpine"
REDIS_IMAGE = "redis:7-alpine"


class CommandError(RuntimeError):
    """A command failed. Avoid printing arguments, which can include SQL or keys."""


def _run(*args: str, data: bytes = b"", timeout: float = 15) -> str:
    try:
        result = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CommandError(f"{args[0]} exceeded its {timeout:g}s deadline") from None
    if result.returncode:
        # redis-cli -e can report a server error on stdout.
        detail = (result.stderr or result.stdout).decode(errors="replace").strip()
        raise CommandError(detail[-800:] or f"{args[0]} exited {result.returncode}")
    return result.stdout.decode("utf-8").rstrip("\r\n")


def local_docker() -> tuple[str, ...]:
    """Pin the inspected local context for every subsequent call."""
    if os.environ.get("DOCKER_HOST"):
        raise RuntimeError("Unset DOCKER_HOST and select a local Docker context")
    # Docker Desktop's WSL shim can resolve the context yet reject engine calls.
    cli = "docker.exe" if os.environ.get("WSL_DISTRO_NAME") and shutil.which("docker.exe") else "docker"
    context = _run(cli, "context", "show")
    endpoint = _run(cli, "context", "inspect", context,
                    "--format", "{{.Endpoints.docker.Host}}")
    if not endpoint.startswith(("unix:///", "npipe:////./pipe/")):
        raise RuntimeError("The lab requires a local Docker socket or named pipe")
    return cli, "--context", context


@contextmanager
def container(docker: tuple[str, ...], image: str, options: list[str], command: list[str],
              *, network: str = "none"):
    """Use a private label to recover ownership even if create loses its reply."""
    label = "pocketrealm.reference.run=" + uuid.uuid4().hex
    cid = ""
    try:
        cid = _run(*docker, "create", "--pull=never", "--network", network, "--label", label,
                   *options, image, *command, timeout=90)
        if not re.fullmatch("[a-f0-9]{64}", cid):
            raise CommandError("Docker did not return a full container ID")
        _run(*docker, "start", cid, timeout=90)
        yield cid
    finally:
        # A stopped container also needs removing. Never match by name prefix.
        if not re.fullmatch("[a-f0-9]{64}", cid):
            cid = _run(*docker, "ps", "-aq", "--no-trunc", "--filter", f"label={label}")
        if cid:
            if not re.fullmatch("[a-f0-9]{64}", cid):
                raise CommandError(f"Ambiguous ownership, inspect label {label}")
            _run(*docker, "rm", "--force", "--volumes", cid, timeout=90)


@dataclass(frozen=True)
class Services:
    docker: tuple[str, ...]
    postgres: str
    redis: str

    def psql(self, database: str = TARGET_DATABASE) -> tuple[str, ...]:
        return (*self.docker, "exec", "-i", self.postgres, "psql", "-X", "-qAt",
                "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose",
                "-U", "postgres", "-d", database)

    def sql(self, sql: bytes, *, database: str = TARGET_DATABASE, timeout: float = 15,
            **params: str | int) -> str:
        bindings = [value for k, v in params.items() for value in ("-v", f"{k}={v}")]
        return _run(*self.psql(database), *bindings, data=sql, timeout=timeout)

    def cache(self, *args: str) -> str:
        return _run(*self.docker, "exec", self.redis, "redis-cli", "-e", "--raw", *args)

    def wait(self) -> None:
        deadline = time.monotonic() + 45
        while True:
            try:
                # The official entrypoint starts a temporary postmaster during init.
                # Only the final server runs as PID 1.
                if (_run(*self.docker, "exec", self.postgres, "cat", "/proc/1/comm") == "postgres"
                        and self.sql(b"SHOW server_version_num;").startswith("16")
                        and self.cache("PING") == "PONG"
                        and "redis_version:7." in self.cache("INFO", "server")):
                    return
            except CommandError:
                pass
            if time.monotonic() >= deadline:
                raise CommandError("PostgreSQL 16 and Redis 7 did not become ready")
            time.sleep(0.2)
