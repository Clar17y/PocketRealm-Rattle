"""The recorded results of the site rooms add up, and the report quotes them."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.field.results.check import read
from realm.results.recorded import check_table
from realm.siteplay.results import check


class SiteRooms(unittest.TestCase):
    def test_comparison_adds_up(self):
        rules = read("siteplay_replay", check.HERE)
        counts = rules["counts"]
        self.assertTrue(rules["compared"] and all(counts.values()) and all(rules["drunk"]))
        self.assertEqual(counts["settled"], counts["cleared"] + counts["defeated"] + counts["bothFell"])
        self.assertEqual(counts["potionReplaced"],
                         sum(n for name, n in counts.items() if name.startswith("replacedBy_")))
        for condition in range(1, 9):
            for result in ("met", "unmet"):
                self.assertIn(f"condition{condition}{result}", counts)

    def test_campaign_reached_both_ends(self):
        played = read("siteplay_restart", check.HERE)
        self.assertIn("Site cleared", played["ends"])
        self.assertGreater(len(played["ends"]), 1)
        self.assertGreater(played["rounds"], played["fights"])
        self.assertGreater(played["starts"], played["rounds"])
        self.assertEqual(len(played["passed"]), len(set(played["passed"])))
        self.assertTrue(all(played["damaged"].values()))

    def test_report_quotes_the_table(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(report, table, "coverage")
        for wrong in (table[:-1] + [table[-1].replace("refused", "accepted")], table[:2] + table[:1:-1]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check_table(report, wrong, "coverage")


if __name__ == "__main__":
    unittest.main()
