"""The recorded results of the host's desk add up, and the report quotes them."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.field.results.check import read
from realm.operations.results import check
from realm.results.recorded import check_table


class Desk(unittest.TestCase):
    def test_comparison_adds_up(self):
        rules = read("operations_replay", check.HERE)
        rows = {name: n for name, n in rules.items() if name.isupper()}
        self.assertTrue(rules["compared"] and all(rows.values()))
        self.assertEqual(sum(rows.values()), rules["rows"])
        self.assertLess(rules["redactedTexts"], rows["REDACT"])
        self.assertGreater(rules["averagesLeftOut"], 0)
        self.assertEqual(len(rules["negativeControls"]), len(set(rules["negativeControls"])))

    def test_campaign_reached_every_part(self):
        played = read("operations_restart", check.HERE)
        self.assertEqual(set(played), {"outsiders", "decisions", "damaged", "stops"})
        self.assertTrue(all(type(n) is int and n > 0 for n in played.values()))
        # Each gift needs three files, and so do its way back, a boss and both ends of an event.
        self.assertGreater(played["stops"], 3 * (played["decisions"] + 4))
        kept = read("desk_restart", check.HERE)
        self.assertEqual(kept, dict(idle=1, rotation=7, confirm=12, support=3))

    def test_achievement_campaign_changed_only_its_saves(self):
        old, new = read("badge_restart", check.HERE.parents[1] / "badges/results"), read("badge_restart", check.HERE)
        self.assertNotEqual(old["saves_sha256"], new["saves_sha256"])
        self.assertEqual(dict(old, saves_sha256=new["saves_sha256"]), new)

    def test_report_quotes_the_table(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(report, table, "coverage")
        for wrong in ([row.replace("refused", "accepted") for row in table], table[:2] + table[:1:-1]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check_table(report, wrong, "coverage")


if __name__ == "__main__":
    unittest.main()
