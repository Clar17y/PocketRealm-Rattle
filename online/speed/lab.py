"""The speed test of online.reference.lab for later versions of PocketRealm.

    python -B -m online.speed.lab --game REPO --original-image IMAGE --output FOLDER [--server PROGRAM] ... bench ...

It takes the arguments of that laboratory. A later version has more tables, so the database gets those of the newest one.
The test empties them together with all others before it loads its players, and every server counts with the original's numbers.
"""
import sys
from unittest import mock

from online.reference import lab
from online.reference.later.lab import VERSIONS, storage, tables
from online.sandbox import _run


def main(argv=None):
    usual, checked, newest = lab.copy_code, lab.schema.validation, VERSIONS[-1]

    def copy_code(docker, node, recordings=False):
        usual(docker, node, recordings)
        _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game",
             data=lab.tar({"reference/storage.mjs": storage(newest)}), timeout=60)

    with mock.patch.object(lab, "copy_code", copy_code), \
            mock.patch.object(lab.schema, "validation", lambda: checked() + b"\n" + tables(newest).encode()):
        return lab.main(argv)


if __name__ == "__main__":
    sys.exit(main())
