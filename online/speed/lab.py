"""The speed test of online.reference.lab for later versions of PocketRealm.

    python -B -m online.speed.lab --game REPO --original-image IMAGE --output FOLDER [--server PROGRAM] ... bench ...

It takes the arguments of that laboratory. A later version reads the shared numbers, so the database gets their table.
The test empties it together with all others before it loads its players, and every server counts with the original's numbers.
"""
import sys
from unittest import mock

from online.reference import lab
from online.reference.later.lab import VERSIONS, storage, tables
from online.sandbox import _run

# The measured versions have no more tables than the first one of that laboratory.
LATER = VERSIONS[0]


def main(argv=None):
    usual, checked = lab.copy_code, lab.schema.validation

    def copy_code(docker, node, recordings=False):
        usual(docker, node, recordings)
        _run(*docker, "exec", "-i", node, "tar", "-xf", "-", "-C", "/game",
             data=lab.tar({"reference/storage.mjs": storage(LATER)}), timeout=60)

    with mock.patch.object(lab, "copy_code", copy_code), \
            mock.patch.object(lab.schema, "validation", lambda: checked() + b"\n" + tables(LATER).encode()):
        return lab.main(argv)


if __name__ == "__main__":
    sys.exit(main())
