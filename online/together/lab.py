"""Two servers of the game on one database and one Redis, with the real clock and without a way out.

    python -B -m online.together.lab --game REPO original original wheel        two copies of the original, the yardstick
    python -B -m online.together.lab --game REPO --server PROGRAM original rattle wheel words
    python -B -m online.together.lab --game REPO --server PROGRAM --later COMMIT later rattle numbers

The first server listens on port 4000 and the second one on port 4001 of the closed network. A scenario (scenarios/NAME.mjs)
plays on both and prints one JSON line for every check. Without a name all scenarios run that the two servers can play.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from online.postgres import schema
from online.reference import lab
from online.sandbox import PG_IMAGE, REDIS_IMAGE, CommandError, Services, _run, container, local_docker

HERE = Path(__file__).resolve().parent
NUMBERS, SHOP, COMPANIONS = (HERE.parents[1] / "realm/online" / f"{name}.sql" for name in ("numbers", "raid_shop", "companions"))
# What a scenario can order with `apply`.
FILES = {name: HERE.parent / f"balance/{name}.sql" for name in ("balanced", "original")}
# The original does not know the table that these change.
NEWER = {"numbers", "sets", "costs", "balance", "companions"}
PORTS = {"a": 4000, "b": 4001}
KINDS = ("original", "later", "rattle")
# A later version with the original's packages needs no network for its image.
RECIPE = f"""FROM {lab.IMAGE}
RUN rm -rf apps/api/dist apps/api/src packages/*/dist packages/*/src packages/database/prisma && find apps packages -name '*.tsbuildinfo' -delete
ADD game.tar /game/
RUN npm run build:api
"""
VERBS = ("pause", "unpause", "kill", "start", "restart")
ADDRESS = {"HOST": "127.0.0.1", "TRUST_PROXY": "1", "ALLOW_INSECURE_DATABASE": "1", "NODE_ENV": "production", "LOG_LEVEL": "info",
           "REDIS_URL": "redis://localhost:6379", "CORS_ORIGINS": "http://127.0.0.1:3002"}


def scenarios():
    return sorted(path.stem for path in (HERE / "scenarios").glob("*.mjs"))


def playable(kinds):
    return [name for name in scenarios() if name not in NEWER or "original" not in kinds]


def with_packages(docker, source, image):
    """A later version with other packages gets them from the registry, as the original does. Its image is built only once."""
    if subprocess.run([*docker, "image", "inspect", image], capture_output=True, timeout=60).returncode == 0:
        return
    with tempfile.TemporaryDirectory() as folder, tarfile.open(fileobj=io.BytesIO(source)) as archive:
        archive.extractall(folder, members=[m for m in archive if m.isfile() and not Path(m.name).name.startswith(".")], filter="data")
        lab.check_lock(json.loads((Path(folder) / "package-lock.json").read_bytes())["packages"])
        _run(*docker, "build", "--quiet", "--pull=false", "-f", str(lab.HERE / "Dockerfile"), "-t", image, folder, timeout=900)


def later(docker, game, name):
    """The full name of a later commit, the image of its server and the migrations that it adds, all from the Git objects."""
    git = ["git", "-C", str(game)]
    commit = _run(*git, "rev-parse", "--verify", name + "^{commit}")
    since = [*git, "diff", "--name-only", "--diff-filter=d", schema.PINNED_COMMIT, commit, "--"]
    image = f"{lab.IMAGE.split(':')[0]}:{commit[:8]}"
    source = subprocess.check_output([*git, "archive", "--format=tar", commit, *lab.ARCHIVE])
    if _run(*since, "package-lock.json"):
        with_packages(docker, source, image)
    else:
        _run(*docker, "build", "--quiet", "--pull=false", "--network", "none", "-t", image, "-",
             data=lab.tar({"Dockerfile": RECIPE.encode(), "game.tar": source}), timeout=900)
    added = _run(*since, "packages/database/prisma/migrations").splitlines()
    return commit, image, "\n".join(_run(*git, "show", f"{commit}:{path}") for path in added).encode()


def server(docker, kind, port, network, opt, image):
    env, files = {**lab.SERVER_ENV, "PORT": str(port)}, None
    if kind != "rattle":
        env |= lab.ORIGINAL_ENV | lab.ORIGINAL_SETTINGS | {"DATABASE_URL": lab.DATABASE + lab.POOL}
        entry, command = "node", ["/game/apps/api/dist/index.js"]
    else:
        env |= ADDRESS | {"SHARED_WORLD": "1"} | lab.settings(opt.server_env)
        if env.get("SHARED_WORLD") == "1":
            env["ALLOW_INSECURE_REDIS"] = "1"
        entry, command, files = "/tmp/server", [], lab.tar({"server": opt.server.read_bytes()})
    return container(docker, image if kind == "later" else lab.IMAGE, ["--init", *lab.env_args(env), "--entrypoint", entry], command,
                     network=network, archive=files)


def running(docker, cid):
    return _run(*docker, "inspect", "--format", "{{.State.Running}}", cid, timeout=60) == "true"


def applied(service, name):
    """Runs one of the files. The answer says why, if it does not exist or the database refuses it."""
    try:
        # Without the error code, as the command of the balance page shows it.
        service.sql(b"\\set VERBOSITY default\n" + FILES[name].read_bytes(), timeout=60)
    except (KeyError, CommandError) as error:
        return "refused " + " ".join(str(error).split())
    return "done"


def play(command, docker, containers, service):
    """Runs the scenarios. A line like `@b kill` is an order for one of the containers, `@balanced apply` one for the database,
    everything else is for the reader."""
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", errors="replace") as run:
        for line in run.stdout:
            if not line.startswith("@"):
                print(line, end="", flush=True)
                continue
            name, verb = line[1:].split()
            if verb == "apply":
                answer = applied(service, name)
            else:
                # A restart must not hide that a server has ended by itself before.
                done = verb in VERBS and (verb != "restart" or running(docker, containers[name])) and subprocess.run(
                    [*docker, verb, containers[name]], capture_output=True, timeout=60).returncode == 0
                answer = "done" if done else "refused"
            run.stdin.write(answer + "\n")
            run.stdin.flush()
    return run.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e")
    parser.add_argument("--server", type=Path, help="Linux x86-64 program for every `rattle`")
    parser.add_argument("--server-env", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--later", metavar="COMMIT", help="version of the TypeScript server for every `later`")
    parser.add_argument("--logs", type=Path, help="folder for what both servers have written")
    parser.add_argument("first", choices=KINDS)
    parser.add_argument("second", choices=KINDS)
    parser.add_argument("scenario", nargs="*", help="one or more of: " + ", ".join(scenarios()))
    opt = parser.parse_args(argv)
    kinds = {"a": opt.first, "b": opt.second}
    names = opt.scenario or playable(kinds.values())
    if unknown := set(names) - set(scenarios()):
        parser.error("unknown scenario " + ", ".join(sorted(unknown)))
    if not set(names) <= set(playable(kinds.values())):
        parser.error("the original cannot play " + " and ".join(f"`{name}`" for name in sorted(NEWER)) + ", `later` can")
    if "rattle" in kinds.values() and not opt.server:
        parser.error("`rattle` needs --server PROGRAM")
    if "later" in kinds.values() and not opt.later:
        parser.error("`later` needs --later COMMIT")
    docker = local_docker()
    commit, image, tables = None, None, NUMBERS.read_bytes() + COMPANIONS.read_bytes()
    if "later" in kinds.values():
        commit, image, tables = later(docker, opt.game, opt.later)
    with ExitStack() as stack:
        home = stack.enter_context(container(docker, PG_IMAGE, [
            "--tmpfs", lab.PG_DATA + ":rw,nosuid,nodev,size=2g", "-e", f"POSTGRES_DB={schema.TARGET_DATABASE}", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
        ], ["postgres", "-c", "listen_addresses=127.0.0.1", "-c", "timezone=UTC", "-c", "jit=off"]))
        network = "container:" + home
        redis = stack.enter_context(container(docker, REDIS_IMAGE, ["--tmpfs", "/data:rw,nosuid,nodev,size=128m"], [
            "redis-server", "--bind", "127.0.0.1", "--save", "", "--appendonly", "no"], network=network))
        service = Services(docker, home, redis)
        service.wait()
        service.sql(schema.bootstrap(opt.game), timeout=120)
        service.sql(schema.validation(), timeout=60)
        service.sql(tables, timeout=60)
        player = stack.enter_context(container(docker, lab.IMAGE, [*lab.env_args(lab.SERVER_ENV | lab.ORIGINAL_ENV), "--entrypoint", "sleep"],
                                               ["infinity"], network=network))
        inside = [*docker, "exec", "-i", player]
        files = {"together/" + path.relative_to(HERE).as_posix(): path.read_bytes() for path in HERE.rglob("*.mjs")}
        _run(*inside, "tar", "-xf", "-", "-C", "/game", data=lab.tar(files), timeout=60)
        _run(*inside, "node", "-r", "tsx/cjs", "packages/database/prisma/seed.ts", timeout=300)
        # The seed deletes all items and does not know those of the raid shop.
        service.sql(SHOP.read_bytes(), timeout=60)
        servers = {name: stack.enter_context(server(docker, kind, PORTS[name], network, opt, image)) for name, kind in kinds.items()}
        # The older scenarios expect the same of a later version as of the original.
        code = play([*inside, "env", "KINDS=" + " ".join(kinds.values()).replace("later", "original"), "node", "together/run.mjs", *names],
                    docker, {"redis": redis, **servers}, service)
        alive = {}
        for name, cid in servers.items():
            said = subprocess.run([*docker, "logs", cid], capture_output=True, timeout=60)
            if opt.logs:
                (opt.logs / f"{'-'.join(kinds.values())}-{'-'.join(names)}-{name}.log").write_bytes(said.stdout + said.stderr)
            alive[name] = running(docker, cid)
            if not alive[name]:
                print(f"Server {name} has ended by itself.", said.stderr.decode("utf-8", "replace")[-2000:], file=sys.stderr)
                code = code or 1
    print(json.dumps({"pair": "-".join(kinds.values()), "later": commit, "requested": names, "running": alive, "exit": code}))
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CommandError as error:
        sys.exit(f"together: {error}")
