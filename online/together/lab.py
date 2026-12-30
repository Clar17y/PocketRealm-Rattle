"""Two servers of the game on one database and one Redis, with the real clock and without a way out.

    python -B -m online.together.lab --game REPO original original wheel        two copies of the original, the yardstick
    python -B -m online.together.lab --game REPO --server PROGRAM original rattle wheel words

The first server listens on port 4000 and the second one on port 4001 of the closed network. A scenario (scenarios/NAME.mjs)
plays on both and prints one JSON line for every check. Without a name all scenarios run, one after the other.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys

from online.postgres import schema
from online.reference import lab
from online.sandbox import PG_IMAGE, REDIS_IMAGE, CommandError, Services, _run, container, local_docker

HERE = Path(__file__).resolve().parent
PORTS = {"a": 4000, "b": 4001}
KINDS = ("original", "rattle")
VERBS = ("pause", "unpause", "kill", "start", "restart")
ADDRESS = {"HOST": "127.0.0.1", "TRUST_PROXY": "1", "ALLOW_INSECURE_DATABASE": "1", "NODE_ENV": "production", "LOG_LEVEL": "info",
           "REDIS_URL": "redis://localhost:6379", "CORS_ORIGINS": "http://127.0.0.1:3002"}


def scenarios():
    return sorted(path.stem for path in (HERE / "scenarios").glob("*.mjs"))


def server(docker, kind, port, network, opt):
    env, files = {**lab.SERVER_ENV, "PORT": str(port)}, None
    if kind == "original":
        env |= lab.ORIGINAL_ENV | lab.ORIGINAL_SETTINGS | {"DATABASE_URL": lab.DATABASE + lab.POOL}
        entry, command = "node", ["/game/apps/api/dist/index.js"]
    else:
        env |= ADDRESS | {"SHARED_WORLD": "1"} | lab.settings(opt.server_env)
        if env.get("SHARED_WORLD") == "1":
            env["ALLOW_INSECURE_REDIS"] = "1"
        entry, command, files = "/tmp/server", [], lab.tar({"server": opt.server.read_bytes()})
    return container(docker, lab.IMAGE, ["--init", *lab.env_args(env), "--entrypoint", entry], command, network=network, archive=files)


def running(docker, cid):
    return _run(*docker, "inspect", "--format", "{{.State.Running}}", cid, timeout=60) == "true"


def play(command, docker, containers):
    """Runs the scenarios. A line like `@b kill` is an order for one of the containers, everything else is for the reader."""
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", errors="replace") as run:
        for line in run.stdout:
            if not line.startswith("@"):
                print(line, end="", flush=True)
                continue
            name, verb = line[1:].split()
            # A restart must not hide that a server has ended by itself before.
            done = verb in VERBS and (verb != "restart" or running(docker, containers[name])) and subprocess.run(
                [*docker, verb, containers[name]], capture_output=True, timeout=60).returncode == 0
            run.stdin.write("done\n" if done else "refused\n")
            run.stdin.flush()
    return run.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e")
    parser.add_argument("--server", type=Path, help="Linux x86-64 program for every `rattle`")
    parser.add_argument("--server-env", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--logs", type=Path, help="folder for what both servers have written")
    parser.add_argument("first", choices=KINDS)
    parser.add_argument("second", choices=KINDS)
    parser.add_argument("scenario", nargs="*", help="one or more of: " + ", ".join(scenarios()))
    opt = parser.parse_args(argv)
    kinds, names = {"a": opt.first, "b": opt.second}, opt.scenario or scenarios()
    if unknown := set(names) - set(scenarios()):
        parser.error("unknown scenario " + ", ".join(sorted(unknown)))
    if "rattle" in kinds.values() and not opt.server:
        parser.error("`rattle` needs --server PROGRAM")
    docker = local_docker()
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
        player = stack.enter_context(container(docker, lab.IMAGE, [*lab.env_args(lab.SERVER_ENV | lab.ORIGINAL_ENV), "--entrypoint", "sleep"],
                                               ["infinity"], network=network))
        inside = [*docker, "exec", "-i", player]
        files = {"together/" + path.relative_to(HERE).as_posix(): path.read_bytes() for path in HERE.rglob("*.mjs")}
        _run(*inside, "tar", "-xf", "-", "-C", "/game", data=lab.tar(files), timeout=60)
        _run(*inside, "node", "-r", "tsx/cjs", "packages/database/prisma/seed.ts", timeout=300)
        servers = {name: stack.enter_context(server(docker, kind, PORTS[name], network, opt)) for name, kind in kinds.items()}
        code = play([*inside, "env", "KINDS=" + " ".join(kinds.values()), "node", "together/run.mjs", *names], docker, {"redis": redis, **servers})
        alive = {}
        for name, cid in servers.items():
            said = subprocess.run([*docker, "logs", cid], capture_output=True, timeout=60)
            if opt.logs:
                (opt.logs / f"{'-'.join(kinds.values())}-{'-'.join(names)}-{name}.log").write_bytes(said.stdout + said.stderr)
            alive[name] = running(docker, cid)
            if not alive[name]:
                print(f"Server {name} has ended by itself.", said.stderr.decode("utf-8", "replace")[-2000:], file=sys.stderr)
                code = code or 1
    print(json.dumps({"pair": "-".join(kinds.values()), "requested": names, "running": alive, "exit": code}))
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CommandError as error:
        sys.exit(f"together: {error}")
