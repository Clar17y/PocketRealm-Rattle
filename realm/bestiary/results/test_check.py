"""The recorded results of the Bestiary add up, and the report quotes them."""
from copy import deepcopy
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


class Timings(unittest.TestCase):
    REPORT = (check.HERE / "REPORT.md").read_text(encoding="utf8")

    def test_report_has_the_recorded_table(self):
        check.check_timings(*check.timings(), self.REPORT)

    def test_workload_is_that_of_the_benchmark(self):
        bench = (check.REALM / "checks/bestiary_bench.py").read_text(encoding="utf8")
        self.assertIn(f"\nSIZES = {check.SIZES}\nREPEATS = {check.REPEATS}\n", bench)

    def test_changed_records_are_refused(self):
        def times(run):
            return run["sizes"][1]["samples_ns"]["creature"]

        changes = {
            ("another program in both runs", "recorded binary"): lambda *runs: [run.update(binary_sha256="0" * 64) for run in runs],
            ("another program on repeat", "different binary"): lambda first, repeat: repeat.update(binary_sha256="0" * 64),
            ("other saves on repeat", "different binary or saves"): lambda first, repeat: repeat["sizes"][2].update(saves_sha256="0" * 64),
            ("a missing time", "creature"): lambda first, repeat: times(first).pop(),
            ("a time of zero", "creature"): lambda first, repeat: times(first).__setitem__(0, 0),
            ("a time that is no whole number", "creature"): lambda first, repeat: times(first).__setitem__(0, 1.5),
            ("the same times twice", "duplicate timings"): lambda first, repeat: times(repeat).__setitem__(slice(None), times(first)),
            ("slower pages than the report says", "stale timings"): lambda first, repeat: times(first).__setitem__(
                slice(None), [2 * time for time in times(first)]),
            ("another number of repeats", "workload"): lambda first, repeat: first.update(repeats=19),
            ("a group left out", "group sizes"): lambda *runs: [run["sizes"].pop() for run in runs],
        }
        for (name, reason), change in changes.items():
            runs = deepcopy(check.timings())
            change(*runs)
            with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
                check.check_timings(*runs, self.REPORT)

    def test_changed_report_is_refused(self):
        line = check.timing_table(*check.timings())[4]
        for report in (self.REPORT.replace(line, line.replace("0.", "1.", 1)), self.REPORT.replace(line + "\n", ""), self.REPORT * 2):
            with self.assertRaises(ValueError):
                check.check_timings(*check.timings(), report)


if __name__ == "__main__":
    unittest.main()
