"""The yardstick for rules that only a later version of the TypeScript server has.

    python -B -m online.reference.later.lab --game REPO record SUITE...
    python -B -m online.reference.later.lab --game REPO [--server PROGRAM] replay SUITE...

It is online.reference.lab with the cases and recordings of this folder, and with the table of the shared numbers in its
database. Without --server the later version plays its own recordings again. Its image comes from the Git objects of REPO,
which has to hold that commit.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import mock

from online.reference import lab
from online.sandbox import _run, local_docker

HERE = Path(__file__).resolve().parent
COMMIT = "e2cd7987a4bf57dd9d96787b65567ccd16eddcd4"
NUMBERS = HERE.parents[2] / "realm/online/numbers.sql"


def suites():
    return sorted(path.stem for path in HERE.glob("*.mjs"))


def image(game):
    # A replay of another program needs no later version, and so nothing of the lab with two servers.
    from online.together.lab import later
    return later(local_docker(), game, COMMIT)[1]


def storage():
    """The usual laboratory expects the tables of the original. Here is one more, and every suite begins with it empty."""
    before, after = (lab.HERE / "storage.mjs").read_text(encoding="utf8").split("87, 'expected the original 87 tables'")
    return f"{before}88, 'expected the original 87 tables and the shared numbers'{after}".encode()


def files():
    """Beside the cases and the recordings of the original in the container."""
    found = [("cases", path) for path in HERE.glob("*.mjs")] + [("recordings", path) for path in HERE.glob("*.json.gz")]
    return {f"reference/{folder}/{path.name}": path.read_bytes() for folder, path in found} | {"reference/storage.mjs": storage()}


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
    usual, checked = lab.copy_code, lab.schema.validation

    def copy_code(docker, node, recordings=False):
        usual(docker, node, recordings)
        _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game", data=lab.tar(files()), timeout=60)

    def validation():
        return checked() + b"\n" + NUMBERS.read_bytes()

    game = ["--game", str(opt.game)]
    with mock.patch.object(lab, "copy_code", copy_code), mock.patch.object(lab.schema, "validation", validation):
        if opt.server:
            more = [word for item in opt.server_env for word in ("--server-env", item)]
            return lab.main([*game, "--server", str(opt.server), *more, "replay", *opt.suite])
        if opt.action == "replay":
            return lab.main([*game, "--original-image", image(opt.game), "replay", *opt.suite])
        with mock.patch.object(lab, "IMAGE", image(opt.game)), tempfile.TemporaryDirectory() as output:
            if code := lab.main([*game, "--output", output, "record", *opt.suite]):
                return code
            for suite in opt.suite:
                shutil.copy(Path(output) / f"{suite}.json.gz", HERE)
            made = json.loads((Path(output) / "environment.json").read_text(encoding="utf8"))
            (HERE / "environment.json").write_text(json.dumps({"commit": COMMIT, **made}, indent=2) + "\n", encoding="utf8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
