"""Exercise the extended positions study without executing the application."""
from copy import deepcopy
import unittest

from check import REPO_ROOT, RESULTS_DIR, timing
import positions


def read(path):
    return timing.loads_strict(path.read_text(encoding="utf-8"))


class PositionsTests(unittest.TestCase):
    def setUp(self):
        self.data = read(RESULTS_DIR / "positions.json")
        self.worker = read(RESULTS_DIR / "build.json")["worker_sha256"]

    def test_table_and_repeat(self):
        lines = positions.summarize(self.data, self.worker)
        self.assertIn("\n".join(lines), (RESULTS_DIR / "REPORT.md").read_text(encoding="utf-8"))
        record = read(RESULTS_DIR / "followup.json")
        self.assertEqual(positions.digest(RESULTS_DIR / "positions.json"), record["positions"]["sha256"])
        original = read(REPO_ROOT / "accrual/results/build.json")
        self.assertEqual(record["accrual"]["binary_sha256"], original["binary_sha256"])
        for name in ("timing", "repeat"):
            runs = read(RESULTS_DIR / (name + ".json"))["warm"]["runs"]
            pairs = [r["durations_ns"] for r in runs if r["mode"] == "persistent"]
            self.assertEqual(len(pairs), 6)
            self.assertLess(max(second for _,second in pairs), min(first for first,_ in pairs))

    def test_wrong_worker_schedule_or_sample(self):
        with self.assertRaises(ValueError):
            positions.summarize(self.data, "f" * 64)
        for key, value in (("mode", "oneshot"), ("durations_ns", [1] * 63),
                           ("durations_ns", [True] * 64), ("receipt_sha256", "0" * 64)):
            bad = deepcopy(self.data)
            bad["runs"][0][key] = value
            with self.assertRaises(ValueError):
                positions.summarize(bad, self.worker)
