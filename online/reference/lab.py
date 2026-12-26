"""Build from a pinned Git object. Run the original and its probes on private loopback."""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager, ExitStack
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import uuid
from urllib.parse import urlsplit

from online.postgres import schema
from online.sandbox import PG_IMAGE, REDIS_IMAGE, Services, local_docker, _run

HERE = Path(__file__).resolve().parent
IMAGE = f"pocketrealm-reference:{schema.PINNED_COMMIT[:8]}"
DATABASE = "postgresql://postgres@127.0.0.1:5432/" + schema.TARGET_DATABASE
SECONDS = "1781697600"
ARCHIVE = ("apps/api/src", "apps/api/package.json", "apps/api/scripts/build.cjs",
           "apps/api/tsconfig.json", "apps/web/package.json", "apps/discord-bot/package.json",
           "packages", "package.json", "package-lock.json", "tsconfig.json")


def build(docker, game):
    """Only this step has package-registry access. Never use a live working tree."""
    data = subprocess.check_output(["git", "-C", game, "archive", "--format=tar",
                                    schema.PINNED_COMMIT, *ARCHIVE])
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            files = [m for m in archive if m.isfile() and not Path(m.name).name.startswith(".")]
            archive.extractall(folder, members=files, filter="data")
        lock = json.loads((Path(folder) / "package-lock.json").read_bytes())
        for dep in lock["packages"].values():
            if dep.get("link") or "resolved" not in dep:
                continue
            url = urlsplit(dep["resolved"])
            if (url.scheme, url.hostname) != ("https", "registry.npmjs.org") or not dep.get("integrity"):
                raise ValueError("Expected registry tarballs with integrity in the original lockfile")
        subprocess.run([*docker, "build", "--pull=false", "-f", HERE / "Dockerfile",
                        "-t", IMAGE, folder], check=True)


def compile_clock(docker):
    # Build a freestanding object without a dependency on the compiler image's glibc.
    output = subprocess.check_output([
        *docker, "run", "--rm", "-i", "--pull=never", "--network=none", "swift:6.2-noble",
        "sh", "-ec", "clang -Wall -Werror -fPIC -shared -nostdlib -o /tmp/time.so -x c - && cat /tmp/time.so"
    ], input=(HERE / "clock.c").read_bytes(), timeout=60)
    if not output.startswith(b"\x7fELF"):
        raise ValueError("clock compilation failed")
    return base64.b64encode(output).decode("ascii")


@contextmanager
def container(docker, network, image, options, command):
    label = "pocketrealm.reference.run=" + uuid.uuid4().hex
    cid = ""
    try:
        cid = _run(*docker, "create", "--pull=never", "--network", network, "--label", label,
                   *options, image, *command, timeout=90)
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise RuntimeError("Docker returned an invalid container ID")
        _run(*docker, "start", cid, timeout=90)
        yield cid
    finally:
        if not re.fullmatch("[0-9a-f]{64}", cid):
            cid = _run(*docker, "ps", "-aq", "--no-trunc", "--filter", f"label={label}")
        if cid:
            if not re.fullmatch("[0-9a-f]{64}", cid):
                raise RuntimeError(f"Ambiguous ownership for {label}")
            _run(*docker, "rm", "--force", "--volumes", cid, timeout=90)


def copy_code(docker, node, recordings=False):
    # A tar stream keeps host folders, package directories and credentials out of the lab.
    data = io.BytesIO()
    with tarfile.open(mode="w", fileobj=data) as archive:
        for path in sorted(HERE.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            name = path.relative_to(HERE)
            if path.suffix in {".mjs", ".cjs"} or (
                recordings and name.parts[0] == "recordings" and path.suffix in {".json", ".gz"}
            ):
                archive.add(path, arcname=str(Path("reference") / name), recursive=False)
    _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game",
         data=data.getvalue(), timeout=60)


@contextmanager
def sandbox(docker, game):
    clock = compile_clock(docker)
    clock_env = ["-e", "REFERENCE_SECONDS=" + SECONDS, "-e", "CLOCK_BASE64=" + clock]
    unpack = 'echo "$CLOCK_BASE64" | base64 -d > /tmp/time.so; unset CLOCK_BASE64; '
    with ExitStack() as stack:
        pg = stack.enter_context(container(docker, "none", PG_IMAGE, [
            *clock_env, "--tmpfs", "/var/lib/postgresql/data:rw,nosuid,nodev,size=2g",
            "-e", f"POSTGRES_DB={schema.TARGET_DATABASE}", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
            "--entrypoint", "sh",
        ], ["-ec", unpack + "export LD_PRELOAD=/tmp/time.so; exec docker-entrypoint.sh postgres "
            "-c listen_addresses=127.0.0.1 -c timezone=UTC -c jit=off"]))
        loopback = "container:" + pg
        redis = stack.enter_context(container(docker, loopback, REDIS_IMAGE, [
            *clock_env, "--entrypoint", "sh", "--tmpfs", "/data:rw,nosuid,nodev,size=256m",
        ], ["-ec", unpack + "export LD_PRELOAD=/tmp/time.so; exec docker-entrypoint.sh redis-server "
            "--bind 127.0.0.1 --save '' --appendonly no"]))
        service = Services(docker, pg, redis)
        try:
            service.wait()
            if service.cache("TIME").splitlines()[0] != SECONDS:
                raise RuntimeError("Redis clock differs from the fixture clock")
            actual = service.sql(b"select extract(epoch from now())::bigint")
            if actual != SECONDS:
                raise RuntimeError(f"PostgreSQL clock is {actual}, expected {SECONDS}")
            service.sql(schema.bootstrap(game), timeout=120)
            service.sql(schema.validation(), timeout=60)
        except Exception:
            print(_run(*docker, "logs", "--tail", "15", pg), file=sys.stderr)
            raise
        node = stack.enter_context(container(docker, loopback, IMAGE, [
            *clock_env, "-e", "DATABASE_URL=" + DATABASE, "-e", "DIRECT_DATABASE_URL=" + DATABASE,
            "-e", "REDIS_URL=redis://127.0.0.1:6379/0", "-e", "TZ=UTC",
            "-e", "NODE_ENV=production", "-e", "LOG_LEVEL=error",
            "-e", "JWT_SECRET=reference-fixture-only-do-not-use-outside-lab",
            "-e", "RESEND_API_KEY=re_local_fixture", "-e", "EMAIL_FROM=no-reply@example.invalid",
            "-e", "APP_URL=http://127.0.0.1:3002", "-e", "ACTIVITY_WORKER_MODE=off",
            "-e", "PORT=4000", "--entrypoint", "sh",
        ], ["-ec", unpack + "exec sleep infinity"]))
        yield node


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e")
    parser.add_argument("--network", help="Docker network for an explicitly supplied test server")
    parser.add_argument("--output", type=Path, help="directory for recordings or benchmark results")
    parser.add_argument("action", choices=["build", "record", "replay", "bench", "audit", "test"])
    parser.add_argument("args", nargs=argparse.REMAINDER)
    opt = parser.parse_args()
    docker = local_docker()
    if opt.action == "build":
        build(docker, opt.game)
        return
    if opt.action == "audit":
        with container(docker, "none", IMAGE, ["--entrypoint", "sleep"], ["infinity"]) as node:
            copy_code(docker, node)
            subprocess.run([*docker, "exec", "-i", node, "node", "reference/refusals.cjs"],
                           input=(HERE / "recordings/routes.json").read_bytes(), check=True)
        return
    external = any(arg.split("=", 1)[0] in {"--url", "--database", "--redis"} for arg in opt.args)
    if external:
        if opt.action not in {"replay", "bench"}:
            parser.error("only replay and bench can target a separate server")
        if opt.action == "bench" and not opt.output:
            parser.error("use --output DIR to keep candidate timing results separate")
        network = opt.network or "bridge"
        if network.startswith("-"):
            parser.error("invalid Docker network")
        options = ["--entrypoint", "sleep"]
        if not network.startswith("container:"):
            options += ["--add-host", "host.docker.internal:host-gateway"]
        context = container(docker, network, IMAGE, options, ["infinity"])
    else:
        if opt.network:
            parser.error("--network requires an explicit target")
        context = sandbox(docker, opt.game)
    with context as node:
        copy_code(docker, node, recordings=True)
        clock = [] if external else ["env", "LD_PRELOAD=/tmp/time.so"]
        run = [*docker, "exec", "-i", node, *clock, "node", "reference/run.mjs", opt.action, *opt.args]
        code = subprocess.run(run).returncode
        if code:
            raise SystemExit(code)
        if opt.action in {"record", "bench"}:
            folder = "measurements" if opt.action == "bench" else "recordings"
            if opt.action == 'bench' and '--live' in opt.args:
                folder += '/live'
            dest = opt.output or HERE / folder
            dest.mkdir(parents=True, exist_ok=True)
            names = ["."]
            if opt.action == "record" and opt.args and "--fresh" not in opt.args and not opt.output:
                names = ["routes.json", *(suite + ".json.gz" for suite in opt.args)]
            for name in names:
                subprocess.run([*docker, "cp", node + f":/game/reference/{folder}/{name}", dest],
                               check=True)


if __name__ == "__main__":
    main()
