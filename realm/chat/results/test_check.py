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

    def test_changes_to_earlier_campaigns(self):
        realm = check.HERE.parents[1]
        for area, name, changes in (
            ("encounters", "boss_restart", {"saves_sha256": None}),
            ("pvp", "pvp_restart", {"damaged": 1, "saves_sha256": None}),
            ("standings", "rank_restart", {"corruptions": 2, "forecast_sha256": None, "forecasts": 30, "metrics": 1,
                                           "pages": 30, "rows": 169}),
            ("worldevents", "event_restart", {"kills": 1}),
            ("vex", "vex_restart", {"saves_sha256": None}),
            # The home page guidance, talent point labels and skill reset text have changed.
            ("wiki", "arrival_compare", {"replay_sha256": "551bdbe97673daca41859815fbae002b360cb248a3ef63fb2715d148793e9f4b"}),
        ):
            with self.subTest(campaign=name):
                before = read(name, realm / area / "results")
                after = read(name, check.HERE)
                self.assertEqual(before.keys(), after.keys())
                self.assertEqual({k for k in before if before[k] != after[k]}, set(changes))
                for key, extra in changes.items():
                    if isinstance(extra, str):
                        self.assertEqual(after[key], extra)
                    elif extra is None:
                        self.assertRegex(after[key], r"^[0-9a-f]{64}$")
                    else:
                        self.assertEqual(after[key], before[key] + extra)

    def test_areas_measured_with_chat_keep_the_same_records(self):
        realm = check.HERE.parents[1]
        for area, name in (("accounts", "account_restart"), ("seasons", "season_restart")):
            self.assertEqual(read(name, realm / area / "results"), read(name, check.HERE), name)

    def test_report_quotes_the_records(self):
        lines = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(lines, table, "coverage")
        with self.assertRaisesRegex(ValueError, "coverage"):
            check_table(lines, table[:2] + table[:1:-1], "coverage")


if __name__ == "__main__":
    unittest.main()
