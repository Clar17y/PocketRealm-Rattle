"""Build from a pinned Git object. Run the original and its probes on private loopback."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from contextlib import contextmanager, ExitStack
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import urlsplit

from online.postgres import schema
from online.sandbox import CommandError, PG_IMAGE, REDIS_IMAGE, Services, container, local_docker, _run

HERE = Path(__file__).resolve().parent
IMAGE = f"pocketrealm-reference:{schema.PINNED_COMMIT[:8]}"
DATABASE = "postgresql://postgres@127.0.0.1:5432/" + schema.TARGET_DATABASE
SECONDS = "1781697600"
COMPILER = "swift:6.2-noble"
SERVER_ENV = {"DATABASE_URL": DATABASE, "REDIS_URL": "redis://127.0.0.1:6379/0",
              "TZ": "UTC", "PORT": "4000", "JWT_SECRET": "reference-fixture-only-do-not-use-outside-lab"}
ARCHIVE = ("apps/api/src", "apps/api/package.json", "apps/api/scripts/build.cjs",
           "apps/api/tsconfig.json", "apps/web/package.json", "apps/discord-bot/package.json",
           "packages", "package.json", "package-lock.json", "tsconfig.json")


def check_lock(packages):
    workspaces = packages[""].get("workspaces", [])
    for name, dep in packages.items():
        if not name or dep.get("link") or dep.get("inBundle"):
            continue
        if not dep.get("resolved") and any(PurePosixPath("/" + name).match("/" + p) for p in workspaces):
            continue
        url = urlsplit(dep.get("resolved", ""))
        if (url.scheme, url.hostname) != ("https", "registry.npmjs.org") or not dep.get("integrity"):
            raise ValueError("Expected registry tarballs with integrity in the original lockfile")


def build(docker, game):
    """Only this step has package-registry access. Never use a live working tree."""
    data = subprocess.check_output(["git", "-C", game, "archive", "--format=tar",
                                    schema.PINNED_COMMIT, *ARCHIVE])
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            files = [m for m in archive if m.isfile() and not Path(m.name).name.startswith(".")]
            archive.extractall(folder, members=files, filter="data")
        lock = json.loads((Path(folder) / "package-lock.json").read_bytes())
        check_lock(lock["packages"])
        subprocess.run([*docker, "build", "--pull=false", "-f", HERE / "Dockerfile",
                        "-t", IMAGE, folder], check=True)


def compile_clock(docker):
    # Build a freestanding object without a dependency on the compiler image's glibc.
    with container(docker, COMPILER, ["--entrypoint", "sleep"], ["infinity"]) as compiler:
        output = subprocess.check_output([
            *docker, "exec", "-i", compiler,
            "sh", "-ec", "clang -Wall -Werror -fPIC -shared -nostdlib -o /tmp/time.so -x c - && cat /tmp/time.so"
        ], input=(HERE / "clock.c").read_bytes(), timeout=60)
    if not output.startswith(b"\x7fELF"):
        raise ValueError("clock compilation failed")
    return base64.b64encode(output).decode("ascii")


def copy_code(docker, node, recordings=False):
    # A tar stream keeps host folders, package directories and credentials out of the lab.
    data = io.BytesIO()
    with tarfile.open(mode="w", fileobj=data) as archive:
        for path in sorted(HERE.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            name = path.relative_to(HERE)
            if path.suffix in {".mjs", ".cjs"} or (
                recordings and name.parts[0] == "recordings" and path.name != "environment.json"
                and path.suffix in {".json", ".gz"}
            ):
                archive.add(path, arcname=str(Path("reference") / name), recursive=False)
    _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game",
         data=data.getvalue(), timeout=60)


def logs(docker, cid, lines):
    # Forward both streams to stderr. Only comparison results belong on stdout.
    subprocess.run([*docker, "logs", "--tail", str(lines), cid],
                   stdout=sys.stderr, stderr=sys.stderr, timeout=15)


def env_args(env):
    return [arg for k, v in env.items() for arg in ("-e", f"{k}={v}")]


def server_archive(program, clock):
    data = io.BytesIO()
    with tarfile.open(mode="w", fileobj=data) as archive, program.open("rb") as binary:
        header = binary.read(20)
        if (len(header) != 20 or header[:7] != b"\x7fELF\x02\x01\x01" or
                header[16:18] not in (b"\x02\0", b"\x03\0") or header[18:20] != b"\x3e\0"):
            raise ValueError("--server requires a Linux x86-64 executable")
        binary.seek(0)
        entry = tarfile.TarInfo("candidate")
        entry.size, entry.mode = program.stat().st_size, 0o755
        archive.addfile(entry, binary)
        shim = base64.b64decode(clock)
        entry = tarfile.TarInfo("time.so")
        entry.size, entry.mode = len(shim), 0o755
        archive.addfile(entry, io.BytesIO(shim))
    return data.getvalue()


def check_running(docker, server, timeout=5):
    if _run(*docker, "inspect", "--format", "{{.State.Running}}", server, timeout=timeout) != "true":
        raise CommandError("candidate server exited")


def wait_for_server(docker, node, server):
    deadline = time.monotonic() + 30
    probe = ("fetch('http://127.0.0.1:4000/health/live',"
             "{signal:AbortSignal.timeout(750),redirect:'manual'})"
             ".then(r=>process.exit(r.ok?0:1),()=>process.exit(1))")
    while (remaining := deadline - time.monotonic()) > 0:
        check_running(docker, server, min(remaining, 5))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            _run(*docker, "exec", node, "node", "-e", probe, timeout=min(remaining, 3))
            return
        except CommandError:
            time.sleep(min(0.2, max(0, deadline - time.monotonic())))
    raise CommandError("candidate did not pass GET /health/live within 30 seconds")


def environment(service, node):
    docker = service.docker
    images = {image: _run(*docker, "inspect", "--format", "{{.Image}}", cid)
              for image, cid in [(PG_IMAGE, service.postgres), (REDIS_IMAGE, service.redis), (IMAGE, node)]}
    for image in (COMPILER, "node:24-alpine"):
        images[image] = _run(*docker, "image", "inspect", "--format", "{{.Id}}", image)
    redis = next(line.split(":", 1)[1] for line in service.cache("INFO", "server").splitlines()
                 if line.startswith("redis_version:"))
    return {"images": images, "postgresql": service.sql(b"SHOW server_version;"),
            "redis": redis, "node": _run(*docker, "exec", node, "node", "--version")}


@contextmanager
def sandbox(docker, game, opt):
    clock = compile_clock(docker)
    clock_env = ["-e", "REFERENCE_SECONDS=" + SECONDS, "-e", "CLOCK_BASE64=" + clock]
    unpack = 'echo "$CLOCK_BASE64" | base64 -d > /tmp/time.so; unset CLOCK_BASE64; '
    with ExitStack() as stack:
        pg = stack.enter_context(container(docker, PG_IMAGE, [
            *clock_env, "--tmpfs", "/var/lib/postgresql/data:rw,nosuid,nodev,size=2g",
            "-e", f"POSTGRES_DB={schema.TARGET_DATABASE}", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
            "--entrypoint", "sh",
        ], ["-ec", unpack + "export LD_PRELOAD=/tmp/time.so; exec docker-entrypoint.sh postgres "
            "-c listen_addresses=127.0.0.1 -c timezone=UTC -c jit=off"]))
        loopback = "container:" + pg
        redis = stack.enter_context(container(docker, REDIS_IMAGE, [
            *clock_env, "--entrypoint", "sh", "--tmpfs", "/data:rw,nosuid,nodev,size=256m",
        ], ["-ec", unpack + "export LD_PRELOAD=/tmp/time.so; exec docker-entrypoint.sh redis-server "
            "--bind 127.0.0.1 --save '' --appendonly no"], network=loopback))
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
            logs(docker, pg, 15)
            raise
        node = stack.enter_context(container(docker, IMAGE, [
            *clock_env, *env_args(SERVER_ENV), "-e", "DIRECT_DATABASE_URL=" + DATABASE,
            "-e", "NODE_ENV=production", "-e", "LOG_LEVEL=error",
            "-e", "RESEND_API_KEY=re_local_fixture", "-e", "EMAIL_FROM=no-reply@example.invalid",
            "-e", "APP_URL=http://127.0.0.1:3002", "-e", "ACTIVITY_WORKER_MODE=off",
            "--entrypoint", "sh",
        ], ["-ec", unpack + "exec sleep infinity"], network=loopback))
        if opt.action == "record":
            info = json.dumps(environment(service, node), indent=2) + "\n"
            _run(*docker, "exec", "-i", node, "sh", "-ec",
                 "mkdir -p reference/recordings && cat > reference/recordings/environment.json",
                 data=info.encode())
        if not opt.server:
            yield node, None
            return
        env = dict(SERVER_ENV, REFERENCE_SECONDS=SECONDS, LD_PRELOAD="/tmp/time.so")
        for item in opt.server_env:
            name, sep, value = item.partition("=")
            if not sep or not re.fullmatch("[A-Za-z_][A-Za-z_0-9]*", name) or name in SERVER_ENV:
                raise ValueError("expected --server-env NAME=VALUE with a non-reserved name")
            env[name] = value
        server = stack.enter_context(container(docker, opt.server_image or COMPILER, [
            "--user", "65534:65534", *env_args(env), "--entrypoint", "/tmp/candidate",
        ], opt.server_arg, network=loopback, archive=server_archive(opt.server, clock)))
        try:
            wait_for_server(docker, node, server)
            yield node, server
            check_running(docker, server)
        except Exception:
            logs(docker, server, 40)
            raise


def run_client(docker, run, server):
    if not server:
        return subprocess.run(run).returncode
    # Stop the client promptly if the candidate exits during a long benchmark.
    with subprocess.Popen(run) as client:
        try:
            while True:
                try:
                    return client.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    check_running(docker, server)
        finally:
            if client.poll() is None:
                client.kill()


def recording_files(docker, node, args, output, partial):
    fresh = "--fresh" in args
    if not partial and (fresh or not args or output):
        return ["."], None
    completed = args
    failure = None
    if partial:
        # The container also holds old recordings. Trust only this run's manifest.
        # The client creates it right before the first suite.
        try:
            completed = _run(*docker, "exec", node, "cat", "/tmp/recorded-suites").splitlines()
        except CommandError as cause:
            raise CommandError("record failed (client exit 2), copied nothing: "
                               f"no list of completed suites ({cause})") from cause
        allowed = {p.stem for p in (HERE / "cases").glob("*.mjs")}
        requested = allowed if fresh or not args else args
        if not set(completed) <= allowed & set(requested):
            raise CommandError("invalid list of completed recordings")
        missing = sorted(Counter(requested) - Counter(completed))
        failure = "record failed (client exit 2)"
        if missing:
            failure += ", failed suites: " + ", ".join(missing)
        if not completed or (fresh and not output):
            raise CommandError(f"{failure}, copied nothing")

    names = ["routes.json", "environment.json"]
    if fresh:
        names += ["world.json.gz", "players.json.gz"]
    names.extend(suite + ".json.gz" for suite in dict.fromkeys(completed))
    return names, failure


def launch(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e")
    parser.add_argument("--network", help="Docker network for an explicitly supplied test server")
    parser.add_argument("--output", type=Path, help="directory for recordings or benchmark results")
    parser.add_argument("--server", type=Path, help="Linux x86-64 candidate for replay or bench")
    parser.add_argument("--server-image", help=f"local runtime image (default {COMPILER})")
    parser.add_argument("--server-env", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--server-arg", action="append", default=[], metavar="VALUE")
    parser.add_argument("action", choices=["build", "record", "replay", "bench", "audit", "test"])
    opt, args = parser.parse_known_args(argv)
    external = any(arg.split("=", 1)[0] in {"--url", "--database", "--redis"} for arg in args)
    if opt.server:
        if external or opt.network or opt.action not in {"replay", "bench"}:
            parser.error("--server requires private replay or bench")
        if opt.server_image is not None and (not opt.server_image or opt.server_image.startswith("-")):
            parser.error("invalid --server-image")
    elif opt.server_image is not None or opt.server_env or opt.server_arg:
        parser.error("candidate options require --server")
    if (external or opt.server) and opt.action == "bench" and not opt.output:
        parser.error("use --output DIR to keep candidate timing results separate")
    if args and opt.action in {"audit", "build"}:
        parser.error("unexpected arguments")
    docker = local_docker()
    if opt.action == "build":
        build(docker, opt.game)
        return
    if opt.action == "audit":
        with container(docker, IMAGE, ["--entrypoint", "sleep"], ["infinity"]) as node:
            copy_code(docker, node)
            subprocess.run([*docker, "exec", "-i", node, "node", "reference/refusals.cjs"],
                           input=(HERE / "recordings/routes.json").read_bytes(), check=True)
        return
    if external:
        if opt.action not in {"replay", "bench"}:
            parser.error("only replay and bench can target a separate server")
        network = opt.network or "bridge"
        if network.startswith("-"):
            parser.error("invalid Docker network")
        options = ["--entrypoint", "sleep"]
        if not network.startswith("container:"):
            options += ["--add-host", "host.docker.internal:host-gateway"]
        context = container(docker, IMAGE, options, ["infinity"], network=network)
    else:
        if opt.network:
            parser.error("--network requires an explicit target")
        context = sandbox(docker, opt.game, opt)
    with context as active:
        node, server = (active, None) if external else active
        copy_code(docker, node, recordings=True)
        clock = ["env", "REFERENCE_LAUNCHER=1"]
        if not external:
            clock.append("LD_PRELOAD=/tmp/time.so")
        if server:
            clock.append("REFERENCE_NATIVE=1")
        run = [*docker, "exec", "-i", node, *clock, "node", "reference/run.mjs", opt.action, *args]
        code = run_client(docker, run, server)
        partial = code == 2 and opt.action == "record"
        if code and not partial:
            if code == 1 and opt.action == "replay":
                _run(*docker, "exec", node, "test", "-f", "/tmp/replay-differences")
                return 1
            raise CommandError(f"{opt.action} failed (client exit {code})")
        if opt.action in {"record", "bench"}:
            folder = "measurements" if opt.action == "bench" else "recordings"
            if opt.action == 'bench' and '--live' in args:
                folder += '/live'
            if opt.action == "record":
                names, failure = recording_files(docker, node, args, opt.output, partial)
            else:
                names = ["."]
            dest = opt.output or HERE / folder
            dest.mkdir(parents=True, exist_ok=True)
            for name in names:
                subprocess.run([*docker, "cp", node + f":/game/reference/{folder}/{name}", dest],
                               check=True)
            if partial:
                raise CommandError(f"{failure}, copied completed suites")


def main(argv=None):
    try:
        return launch(argv) or 0
    except (Exception, KeyboardInterrupt) as exc:
        print(f"Lab failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
