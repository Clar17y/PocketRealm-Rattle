"""Keep the membership, outcomes and original achievement schedules tied to their binaries."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.badges.results import check
from realm.field.results.check import read


def identity():
    records = {}
    for name in check.EXPECTED:
        raw = (check.HERE / f"{name}.json").read_bytes()
        records[name] = dict(binary_sha256=("b" if name in check.PROBES else "a")*64,
                             result_sha256=sha256(raw).hexdigest())
    manifest = dict.fromkeys(check.SOURCES, "c"*64)
    manifest.update({f"prior/{i}.rt": "d"*64 for i in range(check.SOURCE_COUNT - len(manifest))})
    return dict(binary_sha256="a"*64, probe_sha256={"badge_replay": "b"*64},
                source_sha256=manifest, source_count=check.SOURCE_COUNT, observations=records)


class Achievements(unittest.TestCase):
    def test_required_sources(self):
        build = identity()
        check.verify_build(build)
        sources = build["source_sha256"]
        for name in (*check.ADDED, "realm/app/src/journey.rt", "realm/friends/src/lib.rt",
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
        cases["badge_replay"]["verbs"].update(TITLE=467, CLAIM=469)
        cases["badge_restart"]["http"] = False
        cases["arrival_compare"]["replayed"] = False
        for key, data in cases.items():
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check.evidence(key, data)

    def test_release_record(self):
        # The Friends tests cover the rules shared by every release record.
        build = read("build", check.HERE)
        check.observations(build)
        for name in ("RELEASE", "GROUP"):
            with patch.object(check, name, "0"*64), self.assertRaisesRegex(ValueError, name.lower() + " record"):
                check.observations(build)

    def test_table(self):
        lines = check.coverage_table()
        check.recorded.check_table(lines, lines, "coverage")
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.recorded.check_table(damaged, lines, "coverage")


if __name__ == "__main__":
    unittest.main()
