"""Check the recorded comparisons, campaigns and the table quoting them."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.chat.results import check
from realm.field.results.check import read
from realm.results.recorded import check_table


class Chat(unittest.TestCase):
    def test_original_and_probe(self):
        rules = read("chat_replay", check.HERE)
        self.assertTrue(rules["compared"])
        self.assertEqual(rules["rows"], sum(rules["verbs"].values()))
        self.assertEqual(rules["verbs"]["LINES"], 35 * 5)
        self.assertGreater(rules["verbs"]["LOOK"], 0)
        for result in ("stored", "RATE_LIMITED", "NOT_IN_CHANNEL", "ignored", "told", "waiting", "remark"):
            self.assertGreater(rules["results"][result], 0)
        controls = rules["negativeControls"]
        self.assertEqual(len(set(controls)), len(controls))
        self.assertTrue({"noWait", "openChannel", "silentPerson", "sameLineAgain", "lostLine", "lostPin"} <= set(controls))

    def test_saved_conversations(self):
        played = read("chat_restart", check.HERE)
        self.assertEqual(played["wait_ms"], [0, 2000, 2001])
        self.assertEqual((played["simultaneous"], played["history"]), (2, 50))
        self.assertEqual((played["departed"], played["channels"]), (2, 3))
        self.assertEqual(played["realms"], 2)
        self.assertEqual((played["solo_pages"], played["group_pages"]), (32, 32))
        self.assertEqual((played["retries"], played["interrupted"], played["damaged"]), (2, 1, 5))
        self.assertTrue(played["solo"] and played["timed"])

    def test_report_quotes_the_records(self):
        lines = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(lines, table, "coverage")
        with self.assertRaisesRegex(ValueError, "coverage"):
            check_table(lines, table[:2] + table[:1:-1], "coverage")


if __name__ == "__main__":
    unittest.main()
