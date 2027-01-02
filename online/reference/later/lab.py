"""The yardstick for rules that only a later version of the TypeScript server has.

    python -B -m online.reference.later.lab --game REPO record SUITE...
    python -B -m online.reference.later.lab --game REPO [--server PROGRAM] replay SUITE...

It is online.reference.lab with the cases and recordings of this folder, and with the tables in its database that the later
version has more. Without --server that version plays its own recordings again. Its image comes from the Git objects of REPO,
which has to hold its commit.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from typing import NamedTuple
from unittest import mock

from online.reference import lab
from online.sandbox import _run, local_docker

HERE = Path(__file__).resolve().parent
RULES = HERE.parents[2] / "realm/online"


class Version(NamedTuple):
    """A later version, the cases that it has played, what it has more than the original, the lists that it gives in any order, and
    the columns that every server fills in a form of its own."""
    commit: str
    suites: tuple[str, ...]
    tables: tuple[str, ...]
    routes: tuple[str, ...] = ()
    unordered: tuple[str, ...] = ()
    private: tuple[str, ...] = ()


RAIDS = ("GET /api/v1/raids", "POST /api/v1/raids", "POST /api/v1/raids/fight", "POST /api/v1/raids/abandon")
VERSIONS = (
    Version("e2cd7987a4bf57dd9d96787b65567ccd16eddcd4", ("later-costs", "later-raid-sets"), ("numbers.sql",)),
    Version("57454bf0dba20f8b2b9f43237ea98d0f1e4be5c4", ("later-attributes", "later-bonuses"), ("numbers.sql",), (), ("skills", "equipment")),
    Version("e2bb7535e678e36c16064f05d87127edbab73c94", ("later-companions",), ("numbers.sql", "companions.sql"), RAIDS),
    Version("0266d7eeac597dc4926b7c831b6b3e185e3d66c8", ("later-scenes",), ("numbers.sql", "road_scenes.sql"),
            ("GET /api/v1/road-scenes/current", "POST /api/v1/road-scenes/choose"), ("skills",)),
    Version("16803c940ce66e98469706b6fc670f4d9bcc2714", ("later-announced",),
            ("numbers.sql", "companions.sql", "road_scenes.sql", "template_parts.sql"), RAIDS, ("skills",)),
    Version("4740f56ea5c46a5061a6af6985ed3eadaecbc150", ("later-dungeon", "later-dungeon-attributes"),
            ("numbers.sql", "companions.sql", "road_scenes.sql", "template_parts.sql", "trial/dungeon.sql"),
            ("GET /api/v1/dungeon", *(f"POST /api/v1/dungeon/{step}" for step in ("enter", "fight", "start", "round", "bonus", "leave"))),
            ("skills",), ("fight",)),
    Version("a3775dd4b2682c8a6976311fc3e47e04290c4401", ("later-jewellery",),
            ("numbers.sql", "companions.sql", "road_scenes.sql", "template_parts.sql"), (),
            ("skills", "equipment", "durabilityLost", "attacker", "defender")),
    Version("0cd8244372168cc8aaf879bf1eb89fe1bc152ed2", ("later-chests",),
            ("numbers.sql", "companions.sql", "road_scenes.sql", "template_parts.sql"), (), ("skills",)),
)


def suites():
    return sorted(path.stem for path in HERE.glob("*.mjs"))


def image(game, version):
    # A replay of another program needs no later version, and so nothing of the lab with two servers.
    from online.together.lab import later
    return later(local_docker(), game, version.commit)[1]


def tables(version):
    return "\n".join((RULES / name).read_text(encoding="utf8") for name in version.tables)


def adapted(name, *changes):
    """A file of the usual laboratory with other words in some places."""
    text = (lab.HERE / name).read_text(encoding="utf8")
    for usual, new in changes:
        before, after = text.split(usual)
        text = before + new + after
    return text.encode()


def storage(version):
    """The usual laboratory expects the tables of the original. Here are more, and every suite begins with them empty. Of a private
    column it only tells whether there is something in it."""
    more = tables(version).count("CREATE TABLE ")
    rows = "parse(data)" + "".join(f".map(row => row.{name} ? {{ ...row, {name}: 'private' }} : row)" for name in version.private)
    return adapted("storage.mjs", ("87, 'expected the original 87 tables'", f"{87 + more}, 'expected the original 87 tables and {more} more'"),
                   ("parse(data)", rows))


def routes(version):
    """The usual laboratory asks for no other routes than the original's."""
    known = json.loads((lab.HERE / "recordings/routes.json").read_text(encoding="utf8"))
    return json.dumps({**known, "included": [*known["included"], *version.routes]}).encode()


def comparison(version):
    """The original reads the skills of a player in the order of the database, after it has changed one. A later version that works
    an action out in memory has read them before. Neither asks for an order. And each server gives loot that waits an ID of its
    own, which the dungeon tells inside of its payout."""
    return adapted("compare.mjs", ("'inventoryUpdated'])", f"{', '.join(map(repr, ('inventoryUpdated', *version.unordered)))}])"),
                   ("for (const res of step.responses) {", "for (const res of step.responses.flatMap(r => [r, { json: r?.json?.payout }])) {"))


def files(version):
    """Beside the cases and the recordings of the original in the container."""
    found = [("cases", path) for path in HERE.glob("*.mjs")] + [("recordings", path) for path in HERE.glob("*.json.gz")]
    return {f"reference/{folder}/{path.name}": path.read_bytes() for folder, path in found} | {
        "reference/storage.mjs": storage(version), "reference/compare.mjs": comparison(version),
        "reference/recordings/routes.json": routes(version)}


def play(opt, version, chosen):
    usual, checked = lab.copy_code, lab.schema.validation

    def copy_code(docker, node, recordings=False):
        usual(docker, node, recordings)
        _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game", data=lab.tar(files(version)), timeout=60)

    def validation():
        return checked() + b"\n" + tables(version).encode()

    game = ["--game", str(opt.game)]
    with mock.patch.object(lab, "copy_code", copy_code), mock.patch.object(lab.schema, "validation", validation):
        if opt.server:
            more = [word for item in opt.server_env for word in ("--server-env", item)]
            return lab.main([*game, "--server", str(opt.server), *more, "replay", *chosen])
        if opt.action == "replay":
            return lab.main([*game, "--original-image", image(opt.game, version), "replay", *chosen])
        with mock.patch.object(lab, "IMAGE", image(opt.game, version)), tempfile.TemporaryDirectory() as output:
            if code := lab.main([*game, "--output", output, "record", *chosen]):
                return code
            for suite in chosen:
                shutil.copy(Path(output) / f"{suite}.json.gz", HERE)
            made = json.loads((Path(output) / "environment.json").read_text(encoding="utf8"))
            path = HERE / "environment.json"
            path.write_text(json.dumps(json.loads(path.read_text(encoding="utf8")) | {version.commit: made}, indent=2) + "\n",
                            encoding="utf8", newline="\n")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("--game", type=Path, default=Path("game"), help="Git repo containing 49b2bb4e and for the later version also its commit")
    parser.add_argument("--server", type=Path, help="Linux x86-64 program that plays the replay")
    parser.add_argument("--server-env", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("action", choices=["record", "replay"])
    parser.add_argument("suite", nargs="+", choices=suites())
    opt = parser.parse_args(argv)
    if opt.action == "record" and opt.server or opt.server_env and not opt.server:
        parser.error("--server needs a replay, and --server-env needs --server")
    chosen = [(version, [suite for suite in opt.suite if suite in version.suites]) for version in VERSIONS]
    return max(play(opt, version, names) for version, names in chosen if names)


if __name__ == "__main__":
    sys.exit(main())
