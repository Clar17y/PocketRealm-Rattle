"""The speed test of online.reference.lab for later versions of PocketRealm.

    python -B -m online.speed.lab --game REPO --original-image IMAGE --output FOLDER [--server PROGRAM] ... bench ...

It takes the arguments of that laboratory, and two more that need --server:

    --earlier PROGRAM   measures an earlier Rattle server too, with the same settings
    --alone             leaves PocketRealm's server out

A later version has more tables, so the database gets those of the measured one.
The test empties them together with all others before it loads its players, and every server counts with the original's numbers.
"""
import argparse
from pathlib import Path
import sys
from unittest import mock

from online.reference import lab
from online.reference.later.lab import VERSIONS, storage, tables
from online.sandbox import _run

# The measured versions have no more tables than the first one of that laboratory.
LATER = VERSIONS[0]


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--earlier", type=Path)
    parser.add_argument("--alone", action="store_true")
    more, argv = parser.parse_known_args(argv)
    if (more.earlier or more.alone) and not any(word.split("=")[0] == "--server" for word in argv):
        parser.error("--earlier and --alone need --server")
    usual, checked, rival, play = lab.copy_code, lab.schema.validation, lab.candidate, lab.run_trials
    earlier = {}

    def copy_code(docker, node, recordings=False):
        usual(docker, node, recordings)
        _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game",
             data=lab.tar({"reference/storage.mjs": storage(LATER)}), timeout=60)

    def candidate(docker, opt):
        if more.earlier:
            earlier["earlier"] = rival(docker, argparse.Namespace(**{**vars(opt), "server": more.earlier}))
        return rival(docker, opt)

    def run_trials(service, node, clock, run, servers, surroundings, save):
        chosen = {name: server for name, server in servers.items() if name != "original" or not more.alone}
        return play(service, node, clock, run, {**chosen, **earlier}, surroundings, save)

    with mock.patch.multiple(lab, copy_code=copy_code, candidate=candidate, run_trials=run_trials), \
            mock.patch.object(lab.schema, "validation", lambda: checked() + b"\n" + tables(LATER).encode()):
        return lab.main(argv)


if __name__ == "__main__":
    sys.exit(main())
