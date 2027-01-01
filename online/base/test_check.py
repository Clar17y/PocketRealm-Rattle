"""Offline checks of the public records, report and comparison output."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from online.base import check
from online.base.record import record


class Report(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        shutil.copytree(check.HERE / "results", self.root / "results")
        self.report = self.root / "REPORT.md"
        shutil.copyfile(check.HERE / "REPORT.md", self.report)

    def test_saved_report(self):
        check.check(self.root)

    def test_changed_record(self):
        path = self.root / "results/api.json"
        data = json.loads(path.read_bytes())
        # Keep the refusal total unchanged.
        data["codes"]["FORBIDDEN"] += 1
        data["codes"]["UNAUTHORIZED"] -= 1
        path.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "records"):
            check.check(self.root)

    def changed_report(self, old, new):
        original = self.report.read_bytes()
        self.assertIn(old, original)
        self.report.write_bytes(original.replace(old, new, 1))
        with self.assertRaisesRegex(ValueError, "report"):
            check.check(self.root)

    def test_changed_number(self):
        self.changed_report(b"278 routes", b"277 routes")
        self.changed_report(b"137 field checks", b"136 field checks")
        self.changed_report(b"22 unit tests", b"21 unit tests")
        self.changed_report(b"2 result clauses", b"1 result clause")

    def test_changed_sentence(self):
        self.changed_report(b"Routing, field checks, defaults and error order are tested",
                            b"Routing, field checks, defaults and error order are proved")

    def test_extra_text(self):
        self.changed_report(b"# What", b"Unchecked claim\n# What")


class Output(unittest.TestCase):
    def test_packet_counts(self):
        raw = "9 deliveries\n15 native comparisons passed\n"
        self.assertEqual(json.loads(record("packets", raw)), {"deliveries": 9, "cases": 15})
        for wrong in (raw.split("\n", 1)[1], raw + "failure\n", raw.replace("passed", "failed")):
            with self.assertRaises(ValueError):
                record("packets", wrong)

    def test_only_the_token_split_can_vary(self):
        data = dict(issue=1, accepted=2, refused=5, uuid=1, cases=9, different=0)
        saved = record("jwt", json.dumps(data))
        self.assertEqual(record("jwt", json.dumps(dict(data, accepted=1, refused=6))), saved)
        self.assertNotEqual(record("jwt", json.dumps(dict(data, different=1))), saved)
        with self.assertRaises(ValueError):
            record("jwt", json.dumps(dict(data, refused=6)))


if __name__ == "__main__":
    unittest.main()
