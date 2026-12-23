"""Check what the comparison can establish from six recorded runs."""
from copy import deepcopy
from pathlib import Path
import unittest

from check import check, read


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.data = read(Path(__file__).with_name("timings.json"))

    def test_complete_table(self):
        self.assertEqual(len(check(self.data, False)), 3)

    def test_missing_or_reordered_trials_and_invalid_time(self):
        for field, invalid in (("mode", "one"), ("wall_ns", True), ("wall_ns", 0)):
            changed = deepcopy(self.data)
            changed["runs"][0][field] = invalid
            with self.assertRaises(ValueError):
                check(changed, False)
        self.data["runs"].pop()
        with self.assertRaises(ValueError):
            check(self.data, False)

    def test_changed_source_or_fault_set(self):
        self.data["source_sha256"]["measure/batch.py"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "inputs"):
            check(self.data, True)
        self.data["faults"].pop()
        with self.assertRaisesRegex(ValueError, "world boss"):
            check(self.data, False)
