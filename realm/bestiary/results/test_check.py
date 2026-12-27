"""The recorded results of the Bestiary add up, and the report quotes them."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.bestiary.results import check
from realm.field.results.check import read
from realm.results.recorded import check_table


class Bestiary(unittest.TestCase):
    def test_comparison_saw_both_sides_of_every_limit(self):
        rules = read("bestiary_replay", check.HERE)
        self.assertFalse(rules["referenceOnly"])
        self.assertEqual(rules["rows"], sum(rules["counts"].values()))
        replay = (check.HERE.parents[1] / "checks/bestiary_replay.mjs").read_text(encoding="utf8")
        for digest in ("source_sha256", "input_sha256", "output_sha256"):
            self.assertIn(f"{digest}: '{rules[digest]}'", replay)
        self.assertEqual(rules["counts"]["VARIANT"], 10 * 9)
        for part in ("Accuracy", "Defence", "Behaviour", "Lore", "Effects"):
            self.assertTrue(rules["shown"][part] and rules["shown"][part + " hidden"], part)
        # One victory opens the page, so these are never hidden on it.
        self.assertEqual(rules["shown"]["HP"], rules["shown"]["Appearance"])

    def test_campaign_reached_every_state(self):
        rules, played = (read(name, check.HERE) for name in ("bestiary_replay", "bestiary_restart"))
        self.assertTrue(played["http"])
        self.assertEqual([played[key] for key in ("revision", "source_sha256")],
                         [rules[key] for key in ("revision", "source_sha256")])
        self.assertTrue(all(played[key] for key in ("won", "lost", "ambushes", "hidden", "opened", "starts")))
        self.assertEqual((played["concurrent_members"], played["stale"], played["interrupted"]), (2, 3, 1))
        self.assertEqual(played["season_switches"], 2)
        self.assertEqual(set(played["tiles"]), {"beaten", "unknown", "locked"})
        # Every comparison reads all three tabs and counts 107 tiles.
        self.assertTrue(all(played["tiles"].values()))
        lists, extra = divmod(sum(played["tiles"].values()), 107)
        self.assertEqual(extra, 0)
        self.assertEqual(played["pages"], 3 * lists + played["opened"])
        self.assertGreaterEqual(played["hidden"], 107)
        self.assertRegex(played["saves_sha256"], r"^[0-9a-f]{64}$")

    def test_arrival_changed_only_the_http_replay(self):
        before = read("arrival_compare", check.HERE.parents[1] / "siteplay/results")
        after = read("arrival_compare", check.HERE)
        self.assertRegex(after["replay_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(before["replay_sha256"], after["replay_sha256"])
        self.assertEqual(after, before | {"replay_sha256": after["replay_sha256"]})

    def test_report_quotes_the_table(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(report, table, "coverage")
        for wrong in (table[:-1] + [table[-1].replace("Starts", "Stops")], table[:2] + table[:1:-1]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check_table(report, wrong, "coverage")


if __name__ == "__main__":
    unittest.main()
