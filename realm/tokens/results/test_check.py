"""Require the original catalogue, exact program bindings and the actual transaction outcomes."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.tokens.results import check


def identity():
    records = {}
    for name in check.EXPECTED:
        raw = (check.HERE / f"{name}.json").read_bytes()
        records[name] = dict(binary_sha256=("b" if name in check.PROBES else "a")*64,
                             result_sha256=sha256(raw).hexdigest())
    manifest = dict.fromkeys(check.SOURCES, "c"*64)
    manifest.update({f"prior/{i}.rt": "d"*64 for i in range(check.SOURCE_COUNT - len(manifest))})
    return dict(binary_sha256="a"*64, probe_sha256={"token_replay": "b"*64},
                source_sha256=manifest, source_count=check.SOURCE_COUNT, observations=records)


class Purchases(unittest.TestCase):
    def test_required_sources(self):
        build = identity()
        check.verify_build(build)
        sources = build["source_sha256"]
        for name in (*check.ADDED, "realm/app/src/journey.rt", "realm/forge/src/lib.rt",
                     "realm/app/src/world.rt", "realm/app/src/profile.rt"):
            with patch.dict(sources), self.subTest(name=name), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(name)
                check.verify_build(build)

    def test_binary_and_capture_identity(self):
        build = identity()
        check.recorded.observations(build, check.HERE, check.evidence)
        for key, entry in build["observations"].items():
            with patch.dict(entry, binary_sha256="f"*64), self.assertRaisesRegex(ValueError, key):
                check.verify_build(build)
            with patch.dict(entry, result_sha256="e"*64), self.assertRaisesRegex(ValueError, key):
                check.recorded.observations(build, check.HERE, check.evidence)

    def test_totals_cannot_mask_a_changed_action(self):
        cases = deepcopy(check.EXPECTED)
        cases["token_replay"]["verbs"].update(BUY=132, USE=138)
        cases["token_restart"]["planned"].update(races=1, lostReplies=3)
        cases["arrival_compare"]["replayed"] = False
        for key, data in cases.items():
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check.evidence(key, data)

    def test_table(self):
        lines = check.coverage_table()
        check.recorded.check_table(lines, lines, "coverage")
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.recorded.check_table(damaged, lines, "coverage")


if __name__ == "__main__":
    unittest.main()
