"""Run the unchanged Discord bot of the original, or another program in its place, against stand-ins on private loopback.

One container without a network holds everything. run.mjs plays Discord, the game's server and Redis for the bot, starts
the bot and compares what it sends. The names of Discord lead to that process, so the bot needs no change.
"""
from __future__ import annotations

import argparse
import base64
import io
from pathlib import Path
import subprocess
import sys
import tarfile

from online.postgres import schema
from online.reference import lab
from online.sandbox import CommandError, _run, container, local_docker

HERE = Path(__file__).resolve().parent
HOSTS = ("discord.com", "gateway.discord.gg", "cdn.discordapp.com", "game.example.invalid")
CODE = {".mjs", ".cjs"}


def original_files(game):
    """The bot of the pinned commit, never of a live working tree. The image already has its packages."""
    data = subprocess.check_output(["git", "-C", game, "archive", "--format=tar", schema.PINNED_COMMIT,
                                    "apps/discord-bot/src", "apps/discord-bot/tsconfig.json"])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        return {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}


def own_files():
    files = {}
    for path in sorted(HERE.rglob("*")):
        name = path.relative_to(HERE)
        if path.is_file() and not path.is_symlink() and (path.suffix in CODE or "recordings" in name.parts):
            files["bot/" + name.as_posix()] = path.read_bytes()
    return files


def install(docker, node, game):
    """The runner and the original bot, compiled as in its own build script."""
    _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game",
         data=lab.tar({**original_files(game), **own_files()}), timeout=60)
    _run(*docker, "exec", "-w", "/game/apps/discord-bot", node, "node", "../../node_modules/typescript/bin/tsc", timeout=180)


def finish(docker, node, opt, code, folder):
    """Fetch new recordings from the laboratory and judge its exit code."""
    if opt.action == "record" and not code:
        opt.output.mkdir(parents=True, exist_ok=True)
        for suite in opt.suites:
            subprocess.run([*docker, "cp", f"{node}:/game/bot/{folder}/{suite}.json.gz", opt.output], check=True)
    # 1 means that a replay found differences.
    if code not in ((0, 1) if opt.action == "replay" else (0,)):
        raise CommandError(f"{opt.action} failed ({code})")
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e")
    parser.add_argument("--bot", type=Path, help="Linux x86-64 program to replay instead of the original")
    parser.add_argument("--output", type=Path, default=HERE / "recordings", help="directory for new recordings")
    parser.add_argument("action", choices=["record", "replay", "test"])
    parser.add_argument("suites", nargs="*")
    opt = parser.parse_args(argv)
    if opt.bot and opt.action == "record":
        parser.error("only the original can be recorded")
    docker = local_docker()
    clock = lab.compile_clock(docker)
    files = {"time.so": base64.b64decode(clock), **lab.certificates(docker, clock, HOSTS)}
    if opt.bot:
        files["candidate"] = opt.bot.read_bytes()
    hosts = [arg for host in HOSTS for arg in ("--add-host", host + ":127.0.0.1")]
    with container(docker, lab.IMAGE, [*hosts, "-w", "/game", "-e", "REFERENCE_SECONDS=" + lab.SECONDS, "-e", "TZ=UTC",
                                       "--entrypoint", "sleep"], ["infinity"], archive=lab.tar(files)) as node:
        install(docker, node, opt.game)
        code = subprocess.run([*docker, "exec", "-i", node, "env", "NODE_EXTRA_CA_CERTS=/tmp/authority.pem",
                               "LD_PRELOAD=/tmp/time.so", *(["BOT_PROGRAM=/tmp/candidate"] if opt.bot else []),
                               "node", "bot/run.mjs", opt.action, *opt.suites]).returncode
        return finish(docker, node, opt, code, "recordings")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CommandError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"{type(error).__name__}: {error}")
