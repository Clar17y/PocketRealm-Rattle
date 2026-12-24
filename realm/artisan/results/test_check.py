"""Exercise independent input, identity, observation and report failures offline."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.artisan.results import check


class WorkshopEvidence(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        game = "a"*64
        probes = {"produce_replay": "b"*64, "phials_replay": "c"*64}
        entries = {}
        for name in check.EXPECTED:
            raw = (check.HERE / f"{name}.json").read_bytes()
            (self.path / f"{name}.json").write_bytes(raw)
            entries[name] = dict(binary_sha256=probes.get(name, game), result_sha256=sha256(raw).hexdigest())
        self.report = self.path / "REPORT.md"
        self.coverage = "\n".join(check.coverage_table())
        self.report.write_text(self.coverage, encoding="utf8")
        sources = dict.fromkeys(check.SOURCES, "f"*64)
        sources.update({f"sample/{i}.rt": "e"*64 for i in range(check.SOURCE_COUNT - len(sources))})
        self.build = dict(binary_sha256=game, probe_sha256=probes, observations=entries,
                          source_sha256=sources, source_count=check.SOURCE_COUNT)
        location = patch.object(check, "HERE", self.path)
        location.start()
        self.addCleanup(location.stop)

    def test_distinct_programs_and_sources(self):
        check.verify_build(self.build)
        check.observations(self.build)
        probes = self.build["probe_sha256"]
        for bad in ("a"*64, "c"*64):
            with patch.dict(probes, produce_replay=bad), self.assertRaises(ValueError):
                check.verify_build(self.build)
        sources = self.build["source_sha256"]
        self.assertEqual(len(check.ADDED), 19)
        for path in (*check.ADDED, "realm/app/src/direct.rt", "realm/tactics/src/lib.rt"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "source differs"):
            check.verify_build(self.build, True)

    def test_transcript_bytes_and_resealed_counts(self):
        for name, value in check.EXPECTED.items():
            with self.subTest(name=name):
                path = self.path / f"{name}.json"
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "recorded " + name):
                    check.observations(self.build)
                other = json.dumps(dict(value, revision="0"*40)).encode()
                path.write_bytes(other)
                entry = self.build["observations"][name]
                with patch.dict(entry, result_sha256=sha256(other).hexdigest()), self.assertRaisesRegex(ValueError, name):
                    check.observations(self.build)
                path.write_bytes(raw)

    def test_changed_outcomes_with_the_same_total(self):
        altered = deepcopy(check.EXPECTED)
        altered["produce_replay"]["sources"].update(service=1203, saveLimit=3)
        altered["phials_replay"]["consumed"][9:11] = [4, 5]
        altered["arrival_compare"] = check.HUNTS["arrival_compare"]
        altered["artisan_restart"]["referenceOnly"] = 0
        for key, record in altered.items():
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check.evidence(key, record)

    def test_coverage_table(self):
        for text in ("", self.coverage+"\n"+self.coverage, self.coverage.replace("1,204", "1,203")):
            self.report.write_text(text, encoding="utf8")
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.observations(self.build)


if __name__ == "__main__":
    unittest.main()
