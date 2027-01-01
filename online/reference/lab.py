"""Build from a pinned Git object. Run the original and its probes on private loopback."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, replace
import hashlib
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
HOSTED = f"pocketrealm-hosted:{schema.PINNED_COMMIT[:8]}"
DATABASE = "postgresql://postgres@127.0.0.1:5432/" + schema.TARGET_DATABASE
SECONDS = "1781697600"
# The candidate runs in the image that the original for speed tests is built on. Its Clang compiles the clock.
COMPILER = re.search("^FROM (swift:.+)$", (HERE / "Dockerfile.hosted").read_text(encoding="utf-8"), re.M)[1]
# Everything that `bench` uses. A test follows its imports, so nothing is missing.
SOURCES = ("evidence/sources.py", "online/sandbox.py",
           *("online/postgres/" + name for name in ("schema.py", "bootstrap_guard.sql", "validate.sql")),
           *("online/reference/" + name for name in (
               "lab.py", "Dockerfile", "Dockerfile.hosted", "clock.c", "determinism.cjs",
               "run.mjs", "target.mjs", "storage.mjs", "session.mjs", "services.mjs", "bench.mjs", "people.mjs", "traffic.mjs",
               "recordings/world.json.gz", "recordings/players.json.gz")))
SERVER_ENV = {"DATABASE_URL": DATABASE, "REDIS_URL": "redis://127.0.0.1:6379/0",
              "TZ": "UTC", "PORT": "4000", "JWT_SECRET": "reference-fixture-only-do-not-use-outside-lab"}
ORIGINAL_ENV = {"DIRECT_DATABASE_URL": DATABASE, "RESEND_API_KEY": "re_local_fixture",
                "EMAIL_FROM": "no-reply@example.invalid", "APP_URL": "http://127.0.0.1:3002"}
ORIGINAL_SETTINGS = {"NODE_ENV": "production", "LOG_LEVEL": "error"}
# With --services the payment service, browser push and Discord are switched on. Their names lead to stand-ins in the
# client's container (services.mjs), so nothing leaves the lab. No value here is a secret: the private VAPID number is
# the SHA-256 of "pocketrealm reference fixture, not a secret".
SERVICE_HOSTS = ("api.stripe.com", "push.example.invalid", "discord.example.invalid")
SERVICE_SUITE = re.compile("(pay|push|discord)-")
BESIDE = "127.0.0.2"  # for a second stand-in on port 443
SERVICE_ENV = {
    "STRIPE_SECRET_KEY": "sk_test_local_fixture", "STRIPE_WEBHOOK_SECRET": "whsec_local_fixture",
    "VAPID_PUBLIC_KEY": "BJwYrYTna9FPTRDEY9mQG3Q2PhWew6WkwWuUZW1bnOVvyRbhGe9mJZahoN3Zk2ZZM7qSpl8dijtqTjAFgA_TjFc",
    "VAPID_PRIVATE_KEY": "gLowVhzoLHkoIs9i-y9cn70PHgXAIl7sOAaEMrPg3Xo", "VAPID_SUBJECT": "mailto:host@example.invalid",
    "DISCORD_INTERNAL_API_KEY": "local-fixture-key-between-bot-and-server",
    "DISCORD_LINK_CODE_SECRET": "local-fixture-secret-of-the-link-codes",
    "DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL": "https://discord.example.invalid/api/webhooks/1/local-fixture",
    "POCKETREALM_WEB_BASE_URL": "https://pocketrealm.example.invalid"}
# The connections that the original's deployment guide asks for. Prisma would derive them from the processors.
POOL = "?connection_limit=20&pool_timeout=15"
PG_DATA = "/var/lib/postgresql/data"
PG_SAFE = ("fsync", "synchronous_commit", "full_page_writes")
# Answers each line with the first counters of its own container. It uses no other program,
# because that would count itself.
COUNTERS = ("while read -r line; do read -r cpu < /sys/fs/cgroup/cpu.stat; "
            'read -r memory < /sys/fs/cgroup/memory.stat; echo "$cpu $memory"; done')
ARCHIVE = ("apps/api/src", "apps/api/package.json", "apps/api/scripts/build.cjs",
           "apps/api/tsconfig.json", "apps/web/package.json", "apps/discord-bot/package.json",
           "packages", "package.json", "package-lock.json", "tsconfig.json")


class Breakdown(CommandError):
    """A server has failed, not the lab. In a benchmark that is a result."""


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


@contextmanager
def original_files(game, commit=schema.PINNED_COMMIT):
    """Read a commit, never a live working tree. The images get these files of it."""
    data = subprocess.check_output(["git", "-C", game, "archive", "--format=tar", commit, *ARCHIVE])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        yield archive, [m for m in archive if m.isfile() and not Path(m.name).name.startswith(".")]


def build(docker, game, commit=schema.PINNED_COMMIT, images=(("Dockerfile", IMAGE), ("Dockerfile.hosted", HOSTED))):
    """Only this step has package-registry access."""
    with tempfile.TemporaryDirectory() as folder:
        with original_files(game, commit) as (archive, files):
            archive.extractall(folder, members=files, filter="data")
        lock = json.loads((Path(folder) / "package-lock.json").read_bytes())
        check_lock(lock["packages"])
        # The second image takes its files from the first.
        for recipe, image in images:
            subprocess.run([*docker, "build", "--pull=false", "-f", HERE / recipe, "-t", image, folder], check=True)


def image_id(docker, image):
    return _run(*docker, "image", "inspect", "--format", "{{.Id}}", image)


def check_base(docker):
    """Both servers run on the same system only if the original's image was built on the one that the candidate gets."""
    base, whole = (json.loads(_run(*docker, "image", "inspect", "--format", "{{json .RootFS.Layers}}", image))
                   for image in (COMPILER, HOSTED))
    if whole[:len(base)] != base:
        raise ValueError(f"{HOSTED} wasn't built on {COMPILER}, repeat build")


def checksums(files):
    """The text that `sha256sum -c` reads, for pairs of a name and its bytes."""
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files)


def has_original(docker, game, image):
    """Whether an image holds all files of the pinned commit. That says nothing about the program compiled from them."""
    with original_files(game) as (archive, files):
        sums = checksums((m.name, archive.extractfile(m).read()) for m in files)
    with container(docker, image, ["--entrypoint", "sleep"], ["infinity"]) as cid:
        # A fault of Docker or a slow disk says nothing about the files, so it stops the lab.
        *lines, verdict = _run(*docker, "exec", "-i", "-w", "/game", cid, "sh", "-c", "sha256sum -c 2>&1 && echo same || echo other",
                               data=sums.encode(), timeout=300).splitlines()
    if verdict != "same":
        print(f"{image} has other files than the pinned commit:", *(line for line in lines if not line.endswith(": OK")),
              sep="\n", file=sys.stderr)
    return verdict == "same"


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


def certificates(docker, clock, hosts=SERVICE_HOSTS):
    """An authority for one run and the certificate that it gives to the stand-ins. Nobody keeps their keys."""
    names = ",".join("DNS:" + host for host in hosts)
    key = "-newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes"
    script = f"""cd /tmp
printf '[req]\ndistinguished_name=name\n[name]\n' > plain
printf 'basicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign\n' > top
printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName={names}\n' > leaf
export OPENSSL_CONF=/dev/null LD_PRELOAD=/tmp/time.so
for name in authority service; do openssl req -config plain {key} -keyout $name.key -out $name.csr -subj /CN=$name; done
openssl x509 -req -in authority.csr -signkey authority.key -days 30 -extfile top -out authority.pem
openssl x509 -req -in service.csr -CA authority.pem -CAkey authority.key -CAcreateserial -days 30 -extfile leaf -out service.pem
chmod 600 service.key"""
    files = ("authority.pem", "service.pem", "service.key")
    with container(docker, COMPILER, ["--entrypoint", "sleep", "-e", "REFERENCE_SECONDS=" + SECONDS], ["infinity"],
                   archive=tar({"time.so": base64.b64decode(clock)})) as cid:
        _run(*docker, "exec", cid, "sh", "-ec", script, timeout=60)
        return {name: _run(*docker, "exec", cid, "cat", "/tmp/" + name).encode() + b"\n" for name in files}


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


def tar(files):
    data = io.BytesIO()
    with tarfile.open(mode="w", fileobj=data) as archive:
        for name, content in files.items():
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(content), 0o755
            archive.addfile(entry, io.BytesIO(content))
    return data.getvalue()


@dataclass(frozen=True)
class Server:
    """What a fresh container needs to run a server, and what the plan of a benchmark says about it."""
    name: str
    image: str
    options: list[str]
    command: list[str]
    files: dict[str, bytes]
    env: dict[str, str]
    probe: str
    about: dict


def settings(items):
    env = {}
    for item in items:
        name, sep, value = item.partition("=")
        if not sep or not re.fullmatch("[A-Za-z_][A-Za-z_0-9]*", name) or name in SERVER_ENV:
            raise ValueError("expected settings as NAME=VALUE with a non-reserved name")
        env[name] = value
    return env


def machine(opt):
    """What a hosted machine gives to the server alone. The database has its own machine there."""
    return {name: value for name, value in (("cpus", opt.cpus), ("memoryMiB", opt.memory)) if value is not None}


def limits(opt):
    args = ["--cpus", f"{opt.cpus:g}"] if opt.cpus else []
    # The same number again for memory and swap together forbids swap.
    return args + (["--memory", f"{opt.memory}m", "--memory-swap", f"{opt.memory}m"] if opt.memory else [])


def original(docker, opt):
    env = {**ORIGINAL_SETTINGS, "DATABASE_URL": DATABASE + POOL, **settings(opt.original_env)}
    if not opt.original_image:
        check_base(docker)
    name = opt.original_image or HOSTED
    image = image_id(docker, name)
    commit = {"commit": schema.PINNED_COMMIT} if has_original(docker, opt.game, image) else {}
    if not commit and not opt.original_image:
        raise ValueError(f"{HOSTED} doesn't hold the pinned commit, repeat build")
    return Server("original", image, [*limits(opt), "--entrypoint", "node"],
                  ["--require", "/tmp/determinism.cjs", "apps/api/dist/index.js"],
                  {"determinism.cjs": (HERE / "determinism.cjs").read_bytes()}, {**ORIGINAL_ENV, **env},
                  "/health/ready", {**commit, "image": {name: image}, "settings": env})


def candidate(docker, opt):
    program = opt.server.read_bytes()
    if (len(program) < 20 or program[:7] != b"\x7fELF\x02\x01\x01" or
            program[16:18] not in (b"\x02\0", b"\x03\0") or program[18:20] != b"\x3e\0"):
        raise ValueError("--server requires a Linux x86-64 executable")
    env = settings(opt.server_env)
    name = opt.server_image or COMPILER
    image = image_id(docker, name)
    return Server("candidate", image, [*limits(opt), "--user", "65534:65534", "--entrypoint", "/tmp/candidate"],
                  opt.server_arg, {"candidate": program}, env, "/health/live",
                  {"program": opt.server.name, "sha256": hashlib.sha256(program).hexdigest(),
                   "image": {name: image}, "settings": env, "arguments": opt.server_arg})


@contextmanager
def started(service, node, clock, server):
    """Run a fresh process of a server until the caller has finished with it."""
    docker = service.docker
    env = {**SERVER_ENV, "REFERENCE_SECONDS": SECONDS, "LD_PRELOAD": "/tmp/time.so", **server.env}
    files = {**server.files, "time.so": base64.b64decode(clock)}
    with container(docker, server.image, [*server.options, *env_args(env)], server.command,
                   network="container:" + service.postgres, archive=tar(files)) as cid:
        try:
            wait_for_server(docker, node, cid, server.probe)
            yield cid
            check_running(docker, cid)
        except Exception:
            print(f"Last lines of the {server.name}:", file=sys.stderr)
            logs(docker, cid, 40)
            # Whatever failed, a server that has gone is the reason for it.
            check_running(docker, cid)
            raise


def check_running(docker, server, timeout=5):
    running, code, killed = _run(*docker, "inspect", "--format", "{{.State.Running}} {{.State.ExitCode}} {{.State.OOMKilled}}",
                                 server, timeout=timeout).split()
    if running != "true":
        raise Breakdown(f"the server exited with code {code}" + (", out of memory" if killed == "true" else ""))


def wait_for_server(docker, node, server, path):
    deadline = time.monotonic() + 30
    probe = (f"fetch('http://127.0.0.1:4000{path}',"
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
    raise Breakdown(f"the server did not pass GET {path} within 30 seconds")


def digest():
    """One SHA-256 over the lab's own code and data, so that nobody compares the results of different labs."""
    return hashlib.sha256(checksums((name, (HERE.parents[1] / name).read_bytes()) for name in SOURCES).encode()).hexdigest()


def used_images(service, node):
    return {image: _run(*service.docker, "inspect", "--format", "{{.Image}}", cid)
            for image, cid in [(PG_IMAGE, service.postgres), (REDIS_IMAGE, service.redis), (IMAGE, node)]}


def environment(service, node):
    docker = service.docker
    images = used_images(service, node) | {image: image_id(docker, image) for image in (COMPILER, "node:24-alpine")}
    redis = next(line.split(":", 1)[1] for line in service.cache("INFO", "server").splitlines()
                 if line.startswith("redis_version:"))
    return {"images": images, "postgresql": service.sql(b"SHOW server_version;"),
            "redis": redis, "node": _run(*docker, "exec", node, "node", "--version")}


@contextmanager
def sandbox(docker, game, opt, more=()):
    """With --services the names of `more` lead to the stand-in at BESIDE."""
    clock = compile_clock(docker)
    names = {**dict.fromkeys(SERVICE_HOSTS, "127.0.0.1"), **dict.fromkeys(more, BESIDE)} if opt.services else {}
    services = certificates(docker, clock, names) if names else {}
    hosts = [arg for host, address in names.items() for arg in ("--add-host", f"{host}:{address}")]
    clock_env = ["-e", "REFERENCE_SECONDS=" + SECONDS, "-e", "CLOCK_BASE64=" + clock]
    unpack = 'echo "$CLOCK_BASE64" | base64 -d > /tmp/time.so; unset CLOCK_BASE64; '
    with ExitStack() as stack:
        # Without tmpfs the image keeps its data in an unnamed volume on Docker's disk.
        memory = [] if opt.storage == "disk" else ["--tmpfs", PG_DATA + ":rw,nosuid,nodev,size=2g"]
        pg = stack.enter_context(container(docker, PG_IMAGE, [
            *clock_env, *memory, *hosts,  # Every other container shares the network and the names of this one.
            "-e", f"POSTGRES_DB={schema.TARGET_DATABASE}", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
            "--entrypoint", "sh",
        ], ["-ec", unpack + "export LD_PRELOAD=/tmp/time.so; exec docker-entrypoint.sh postgres "
            "-c listen_addresses=127.0.0.1 -c timezone=UTC -c jit=off" +
            # Room for the pools of the original's main thread and its four workers.
            (" -c max_connections=200" if opt.action == "bench" else "") +
            "".join(f" -c {name}=on" for name in PG_SAFE)]))
        loopback = "container:" + pg
        # The allocator's own thread computes its waiting time from the fixed clock. It would
        # never sleep and keep a processor busy, so the main thread returns the memory.
        redis = stack.enter_context(container(docker, REDIS_IMAGE, [
            *clock_env, "--entrypoint", "sh", "--tmpfs", "/data:rw,nosuid,nodev,size=256m",
        ], ["-ec", unpack + "export LD_PRELOAD=/tmp/time.so; exec docker-entrypoint.sh redis-server "
            "--bind 127.0.0.1 --save '' --appendonly no --jemalloc-bg-thread no"], network=loopback))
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
        # In a replay the client starts the original in its own container.
        image = opt.original_image if opt.action == "replay" else None
        node = stack.enter_context(container(docker, image or IMAGE, [
            *clock_env, *env_args(SERVER_ENV | ORIGINAL_ENV | ORIGINAL_SETTINGS | (SERVICE_ENV | {
                "NODE_EXTRA_CA_CERTS": "/tmp/authority.pem", "REFERENCE_SERVICES": "1"} if services else {})),
            # A worker thread draws from no request's random stream, so a recording does without.
            "-e", "ACTIVITY_WORKER_MODE=off", "--entrypoint", "sh",
        ], ["-ec", unpack + "exec sleep infinity"], network=loopback, archive=tar(services) if services else None))
        if opt.action == "record":
            info = json.dumps(environment(service, node), indent=2) + "\n"
            _run(*docker, "exec", "-i", node, "sh", "-ec",
                 "mkdir -p reference/recordings && cat > reference/recordings/environment.json",
                 data=info.encode())
        yield node, service, clock, services


def with_services(server, services):
    """The settings of the services outside for a program in the original's place."""
    return replace(server, files={**server.files, "authority.pem": services["authority.pem"]},
                   env={**SERVICE_ENV, "SSL_CERT_FILE": "/tmp/authority.pem", **server.env})


def run_client(docker, run, server):
    # Stop the client promptly if the candidate exits during a long replay.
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


def storage(service, kind):
    """Read where the data really are and how safely PostgreSQL writes them."""
    filesystem = _run(*service.docker, "exec", service.postgres, "df", "-PT", PG_DATA).splitlines()[-1].split()[1]
    if (filesystem == "tmpfs") != (kind == "memory"):
        raise CommandError(f"expected the database in the storage {kind}, but it is on {filesystem}")
    names = ("server_version", *PG_SAFE, "shared_buffers", "max_connections", "jit")
    values = json.loads(service.sql(("SELECT json_object_agg(name, current_setting(name)) FROM pg_settings "
                                     f"WHERE name IN {names};").encode()))
    return {"kind": kind, "filesystem": filesystem, **values}


@contextmanager
def counters(docker, containers):
    """Tell the CPU time and the memory of these containers whenever the caller asks."""
    with ExitStack() as stack:
        shells = {name: stack.enter_context(subprocess.Popen(
            [*docker, "exec", "-i", cid, "sh", "-c", COUNTERS], stdin=subprocess.PIPE, stdout=subprocess.PIPE))
            for name, cid in containers.items()}

        def use():
            values = {}
            for name, shell in shells.items():
                shell.stdin.write(b"\n")
                shell.stdin.flush()
                line = re.fullmatch(rb"usage_usec (\d+) anon (\d+)\n", shell.stdout.readline())
                if not line:
                    raise CommandError(f"cannot read the CPU time and memory of {name}")
                values[name] = {"cpuUs": int(line[1]), "memoryBytes": int(line[2])}
            return values

        yield use


def run_trials(service, node, clock, run, servers, surroundings, save):
    """Give the client a fresh server for each trial, on its own copy of the prepared data."""
    docker = service.docker
    database = schema.TARGET_DATABASE

    def admin(*statements):
        _run(*service.psql("postgres"), data=";\n".join([*statements, ""]).encode(), timeout=120)

    admin(f"CREATE DATABASE {database}_fixture TEMPLATE {database}")
    with subprocess.Popen(run, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as client:
        def reply(value):
            client.stdin.write(json.dumps(value).encode() + b"\n")
            client.stdin.flush()

        try:
            # The client begins with the plan of its run, and asks for what only the launcher knows. After that a
            # line names the server for the next trial. In a trial the client asks for the counters. Another line
            # follows when the trial is over.
            for line in client.stdout:
                if line == b"plan\n":
                    reply({"servers": {name: server.about for name, server in servers.items()}, **surroundings})
                    continue
                # Whatever fails from now on, the plan and the results so far are safe.
                save()
                server = servers.get(line.decode().strip())
                if not server:
                    raise CommandError("the client asked for an unknown server")
                # Nothing that a server adds to its database, like an index, may reach the next one.
                admin(f"DROP DATABASE {database} WITH (FORCE)",
                      f"CREATE DATABASE {database} TEMPLATE {database}_fixture", "CHECKPOINT")
                end = "stopped"
                try:
                    with started(service, node, clock, server) as cid, counters(docker, {
                            "server": cid, "redis": service.redis, "postgresql": service.postgres, "client": node}) as use:
                        reply({})
                        while (line := client.stdout.readline()) == b"use\n":
                            reply(use())
                except Breakdown as reason:
                    end = {"broken": str(reason)}
                    if line != b"stop\n":
                        # The client still waits for the server or its counters.
                        reply(None if line == b"use\n" else end)
                        while (line := client.stdout.readline()) == b"use\n":
                            reply(None)
                if line:
                    reply(end)
            return client.wait()
        finally:
            if client.poll() is None:
                client.kill()


def recording_files(docker, node, args, output, partial, services=False):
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
        allowed = {p.stem for p in (HERE / "cases").glob("*.mjs") if bool(SERVICE_SUITE.match(p.stem)) == services}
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
    parser.add_argument("--original-env", action="append", default=[], metavar="NAME=VALUE",
                        help="setting of the original in bench")
    parser.add_argument("--storage", choices=["memory", "disk"],
                        help="where PostgreSQL keeps its data in bench (default memory)")
    parser.add_argument("--services", action="store_true",
                        help="switch on payments, push and Discord with stand-ins, for the suites pay-*, push-* and discord-*")
    parser.add_argument("--original-image", metavar="IMAGE",
                        help=f"image with the original's files in /game (default {HOSTED} in bench, {IMAGE} in replay)")
    parser.add_argument("--cpus", type=float, metavar="N",
                        help="processors that a server may use in bench, as on a small hosted machine (default all)")
    parser.add_argument("--memory", type=int, metavar="MIB", help="memory that it may use there (default all)")
    parser.add_argument("action", choices=["build", "record", "replay", "bench", "audit", "test"])
    opt, args = parser.parse_known_args(argv)
    flags = {arg.split("=", 1)[0] for arg in args}
    external = bool(flags & {"--url", "--database", "--redis"})

    def bad_image(name):
        return name is not None and (not name or name.startswith("-"))

    if opt.server:
        if external or opt.network or opt.action not in {"replay", "bench"}:
            parser.error("--server requires private replay or bench")
        if bad_image(opt.server_image):
            parser.error("invalid --server-image")
    elif opt.server_image is not None or opt.server_env or opt.server_arg:
        parser.error("candidate options require --server")
    if (opt.storage or opt.original_env or machine(opt)) and (external or opt.action != "bench"):
        parser.error("--storage, --cpus, --memory and --original-env require private bench")
    if opt.original_image is not None and (external or opt.action != "bench" and (opt.server or opt.action != "replay")):
        parser.error("--original-image requires private bench or a replay of the original")
    if opt.services and (external or opt.action not in {"record", "replay", "test"} or "--fresh" in flags):
        parser.error("--services requires a private record, replay or test, without --fresh")
    if opt.action in {"record", "replay"} and any(bool(SERVICE_SUITE.match(arg)) != opt.services for arg in args if arg[0] != "-"):
        parser.error("the suites pay-*, push-* and discord-* need --services, and all others run without it")
    if bad_image(opt.original_image):
        parser.error("invalid --original-image")
    if opt.cpus is not None and not 0.01 <= opt.cpus <= 1000 or opt.memory is not None and opt.memory < 64:
        parser.error("--cpus requires a number of processors, --memory at least 64 MiB")
    if opt.action == "bench" and (not opt.output or opt.output.exists() and any(opt.output.iterdir())):
        parser.error("bench requires --output DIR, a new or empty directory for the results of one run")
    if args and opt.action in {"audit", "build"}:
        parser.error("unexpected arguments")
    tickets = opt.action in ("record", "replay") and args == ["tickets"]
    if tickets and external:
        parser.error("tickets needs the private laboratory")
    docker = local_docker()
    servers = {}
    private_bench = opt.action == "bench" and not external
    if private_bench:
        lab = digest()
        servers["original"] = original(docker, opt)
    if opt.server:
        servers["candidate"] = candidate(docker, opt)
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
        node, service, clock, services = (active, None, None, {}) if external else active
        copy_code(docker, node, recordings=True)
        # From here on nothing reads the lab's files again.
        if private_bench and digest() != lab:
            raise ValueError("the lab's files changed while it started")
        env = ["env", "REFERENCE_LAUNCHER=1"]
        if not external:
            env.append("LD_PRELOAD=/tmp/time.so")
        if opt.server:
            env.append("REFERENCE_NATIVE=1")
        if private_bench:
            env.append(f"DATABASE_URL={DATABASE}_fixture")
        run = [*docker, "exec", "-i", node, *env, "node", "reference/run.mjs", opt.action, *args]
        if tickets:
            # Run the CLI beside the observer, as in the bot laboratory. No HTTP server.
            script = "apps/api/scripts/export-support-tickets.ts"
            files = {script: subprocess.check_output(["git", "-C", opt.game, "show", schema.PINNED_COMMIT + ":" + script])}
            if opt.server:
                files["reference/online"] = opt.server.read_bytes()
            _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game", data=tar(files), timeout=60)
            run = [*docker, "exec", "-i", node, *env, "node", "reference/tickets.mjs", opt.action]
        folder = "recordings" if opt.action == "record" else "measurements"
        if opt.action == "bench":
            folder += "/people" if "--people" in flags else "/live" if "--live" in flags else ""
        dest = opt.output or HERE / folder

        def copy(name, check=True):
            dest.mkdir(parents=True, exist_ok=True)
            subprocess.run([*docker, "cp", node + f":/game/reference/{folder}/{name}", dest], check=check)

        if private_bench:
            surroundings = {"storage": storage(service, opt.storage or "memory"),
                            "lab": {"sha256": lab, "machine": machine(opt), "images": used_images(service, node)}}
            code = run_trials(service, node, clock, run, servers, surroundings, save=lambda: copy(".", check=False))
        elif opt.server and not tickets:
            native = servers["candidate"]
            if services:
                native = with_services(native, services)
            with started(service, node, clock, native) as server:
                code = run_client(docker, run, server)
        else:
            code = subprocess.run(run).returncode
        if opt.action == "bench":
            copy(".", check=not code)
        if tickets and opt.action == "record" and not code:
            copy("tickets.cli.gz")
            return
        partial = code == 2 and opt.action == "record" and not tickets
        if code and not partial:
            if code == 1 and opt.action == "replay":
                _run(*docker, "exec", node, "test", "-f", "/tmp/replay-differences")
                return 1
            raise CommandError(f"{opt.action} failed (client exit {code})")
        if opt.action == "record":
            names, failure = recording_files(docker, node, args, opt.output, partial, opt.services)
            for name in names:
                copy(name)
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
