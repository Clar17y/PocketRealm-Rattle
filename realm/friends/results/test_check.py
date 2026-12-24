"""Keep social operations and private campaign results tied to their programs."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.friends.results import check


def identity():
    records = {}
    for name in check.EXPECTED:
        raw = (check.HERE / f"{name}.json").read_bytes()
        records[name] = dict(binary_sha256=("b" if name in check.PROBES else "a")*64,
                             result_sha256=sha256(raw).hexdigest())
    manifest = dict.fromkeys(check.SOURCES, "c"*64)
    manifest.update({f"prior/{i}.rt": "d"*64 for i in range(check.SOURCE_COUNT - len(manifest))})
    return dict(binary_sha256="a"*64, probe_sha256={"friend_replay": "b"*64},
                source_sha256=manifest, source_count=check.SOURCE_COUNT, observations=records)


class Friends(unittest.TestCase):
    def test_required_sources(self):
        build = identity()
        check.verify_build(build)
        sources = build["source_sha256"]
        for name in (*check.ADDED, "realm/app/src/journey.rt", "realm/tokens/src/lib.rt",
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
        cases["friend_replay"]["successes"].update(send=239, accept=161)
        cases["friend_restart"].update(socialChanges=16, gameChanges=3)
        cases["arrival_compare"]["replayed"] = False
        for key, data in cases.items():
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check.evidence(key, data)

    def test_release_is_not_the_measured_program(self):
        build, record = check.read("build", check.HERE), check.read("release", check.HERE)
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        check.release.verify(record, build, report)
        name, = record["changed_source_sha256"]
        for change, label in [
            (dict(binary_sha256=build["binary_sha256"]), "release program"),
            (dict(measured_binary_sha256=record["binary_sha256"]), "measured program"),
            (dict(changed_source_sha256={}), "changed inputs"),
            (dict(changed_source_sha256={"other.rt": "a"*64}), "changed inputs"),
            (dict(changed_source_sha256={name: build["source_sha256"][name]}), "changed inputs"),
            (dict(replay_sha256={"friend_restart": "a"*64}), "friend_restart"),
            (dict(protected_after=[]), "protected_after"),
            (dict(app_tests=195), "report lacks 195"),
        ]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, label):
                check.release.verify(dict(record, **change), build, report)

    def test_table(self):
        lines = check.coverage_table()
        check.recorded.check_table(lines, lines, "coverage")
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.recorded.check_table(damaged, lines, "coverage")


if __name__ == "__main__":
    unittest.main()
