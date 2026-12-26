"""The recorded results of the first steps add up, and the report quotes them."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.field.results.check import read
from realm.results.recorded import check_table
from realm.tutorial.results import check


class FirstSteps(unittest.TestCase):
    def test_comparison_covers_every_step(self):
        rules = read("tutorial_replay", check.HERE)
        self.assertTrue(rules["compared"] and all(rules["guided"].values()))
        # Fifteen stored steps against fifteen requests, and against no deed, five known and two unknown ones.
        self.assertEqual(sum(rules["route"].values()), 15 * 15)
        self.assertEqual(rules["deed"], 15 * 8)
        guided = rules["guided"]
        self.assertEqual(guided["won"] + guided["lost"], guided["progress"] + guided["paused"])
        self.assertEqual(len(rules["negativeControls"]), len(set(rules["negativeControls"])))

    def test_campaign_reached_every_end(self):
        counts = read("tutorial_restart", check.HERE)["counts"]
        self.assertTrue(all(counts.values()))
        ends = [counts[name] for name in ("wins", "defeats", "wounded", "escapes")]
        self.assertEqual(sum(ends), counts["guided"])
        self.assertGreater(min(ends), 2)

    def test_first_day_changed_only_its_pages(self):
        first = read("arrival_compare", check.HERE)
        previous = read("arrival_compare", check.HERE.parents[1] / "worldevents/results")
        self.assertNotEqual(first.pop("replay_sha256"), previous.pop("replay_sha256"))
        self.assertEqual(first, previous)

    def test_report_quotes_the_table(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(report, table, "coverage")
        for wrong in (table[:-1] + [table[-1].replace("games", "game")], table[:2] + table[:1:-1]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check_table(report, wrong, "coverage")


if __name__ == "__main__":
    unittest.main()
