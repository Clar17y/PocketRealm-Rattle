"""Require the recorded results as they are and a report that agrees with them."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.vex.results import check


class Trades(unittest.TestCase):
    def test_recorded_results(self):
        check.main()

    def test_every_field_counts(self):
        for name in check.EXPECTED:
            data = check.read(name, check.HERE)
            for key, value in data.items():
                with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, {**data, key: [value]})
        with self.assertRaisesRegex(ValueError, "unknown"):
            check.evidence("vex_other", {})

    def test_table(self):
        lines = check.coverage_table()
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.check_table(damaged, lines, "coverage")
        with patch.dict(check.EXPECTED, vex_replay="0"*64), self.assertRaisesRegex(ValueError, "vex_replay"):
            check.main()


if __name__ == "__main__":
    unittest.main()
