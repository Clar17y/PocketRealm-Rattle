"""The saved comparison and campaign are complete and belong to the scripts beside them."""
import json
from pathlib import Path
import re
import unittest

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parents[1] / "checks"
# Ten counts name one kind of row each. Fourteen rows ask which fights stay and how many pages they fill.
KINDS = ("fights", "settled", "challenges", "clocks", "escapes", "scouts", "reports", "spars", "ladders", "invalid")
KEPT = 14


class Results(unittest.TestCase):
    def report(self, name):
        raw = (HERE / f"{name}.json").read_bytes()
        self.assertEqual((raw.count(b"\n"), raw[-1:]), (1, b"\n"))
        return json.loads(raw)

    def test_the_comparison_reached_the_native_rules(self):
        report = self.report("pvp_replay")
        source = (CHECKS / "pvp_replay.mjs").read_text(encoding="utf-8")
        self.assertIs(report["compared"], True)
        for stream in ("input_sha256", "output_sha256"):
            self.assertIn(report[stream], source)
        self.assertEqual(len(set(report["negativeControls"])), len(report["negativeControls"]))

    def test_every_kind_of_row_and_result_occurs(self):
        report = self.report("pvp_replay")
        self.assertTrue(all(report[kind] > 0 for kind in KINDS))
        self.assertEqual(sum(report[kind] for kind in KINDS) + KEPT, report["rows"])
        self.assertEqual(report["victories"] + report["defeats"] + report["draws"], report["fights"])
        self.assertEqual(report["limitDraws"] + report["knockoutDraws"], report["draws"])
        self.assertEqual(report["attackerFirst"] + report["defenderFirst"], report["fights"])
        self.assertTrue(all(count > 0 for count in report["kinds"].values()))

    def test_the_campaign_played_every_ending(self):
        report = self.report("pvp_restart")
        self.assertRegex(report.pop("saves_sha256"), "^[0-9a-f]{64}$")
        self.assertTrue(all(type(count) is int and count > 0 for count in report.values()))
        self.assertIsNone(re.search(r"[0-9a-f]{32}", json.dumps(report)))
        self.assertEqual(report["victories"] + report["defeats"] + report["draws"], report["fights"])
        # A fight can stop after the record and after each of two files, scouting after the record and one file.
        self.assertEqual(report["stops"], 3 * report["decisions"] - report["scouts"])
        self.assertEqual(report["refusedStarts"], 5 * report["decisions"])


if __name__ == "__main__":
    unittest.main()
