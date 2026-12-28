"""Run the Discord bot and the game's server together: the original pair, two native programs, or one of each.

Only Discord is a stand-in here. The server of the reference lab with its database answers what the bot asks the game.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from online.bot import lab as bot
from online.reference import lab
from online.sandbox import CommandError, _run, local_docker

# What the server's launcher can also choose, and nobody needs here.
USUAL = argparse.Namespace(services=True, storage=None, original_image=None, server_image=None, server_arg=[], cpus=None, memory=None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e")
    parser.add_argument("--bot", type=Path, help="Linux x86-64 program in place of the original bot")
    parser.add_argument("--server", type=Path, help="Linux x86-64 program in place of the original server")
    parser.add_argument("--server-env", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--output", type=Path, default=bot.HERE / "pairs/recordings", help="directory for new recordings")
    parser.add_argument("action", choices=["record", "replay", "test"])
    parser.add_argument("suites", nargs="*")
    opt = parser.parse_args(argv, USUAL)
    if opt.action == "record" and (opt.bot or opt.server):
        parser.error("only the original pair can be recorded")
    docker = local_docker()
    native = lab.candidate(docker, opt) if opt.server else None
    with lab.sandbox(docker, opt.game, opt, bot.HOSTS) as (node, service, clock, services):
        lab.copy_code(docker, node, recordings=True)
        bot.install(docker, node, opt.game)
        env = ["REFERENCE_LAUNCHER=1", "LD_PRELOAD=/tmp/time.so", "BOT_ADDRESS=" + lab.BESIDE]
        if opt.bot:
            _run(*docker, "cp", "-", node + ":/tmp", data=lab.tar({"bot": opt.bot.read_bytes()}), timeout=60)
            env.append("BOT_PROGRAM=/tmp/bot")
        if native:
            env.append("REFERENCE_NATIVE=1")
        run = [*docker, "exec", "-i", node, "env", *env, "node", "bot/pair.mjs", opt.action, *opt.suites]
        if native:
            with lab.started(service, node, clock, lab.with_services(native, services)) as server:
                code = lab.run_client(docker, run, server)
        else:
            code = subprocess.run(run).returncode
        if opt.action == "record" and not code:
            opt.output.mkdir(parents=True, exist_ok=True)
            for suite in opt.suites:
                subprocess.run([*docker, "cp", f"{node}:/game/bot/pairs/recordings/{suite}.json.gz", opt.output], check=True)
    # 1 means that a replay found differences.
    if code not in ((0, 1) if opt.action == "replay" else (0,)):
        raise CommandError(f"{opt.action} failed ({code})")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CommandError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"{type(error).__name__}: {error}")
