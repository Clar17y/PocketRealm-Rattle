"""The saved comparisons are complete and belong to the scripts beside them."""
import json
from pathlib import Path
import re
import unittest

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parents[1] / "checks"


class Results(unittest.TestCase):
    def report(self, area, name):
        raw = (HERE.parents[1] / area / "results" / f"{name}.json").read_bytes()
        self.assertEqual((raw.count(b"\n"), raw[-1:]), (1, b"\n"))
        return json.loads(raw)

    def test_comparisons_reached_the_native_rules(self):
        for area, name in (("accounts", "account_replay"), ("digest", "digest_replay")):
            report = self.report(area, name)
            source = (CHECKS / f"{name}.mjs").read_text(encoding="utf-8")
            self.assertTrue(report["compared"])
            for stream in ("input_sha256", "output_sha256"):
                self.assertIn(report[stream], source)
            self.assertEqual(sorted(set(report["negativeControls"])), sorted(report["negativeControls"]))

    def test_every_rule_has_rows(self):
        report = self.report("accounts", "account_replay")
        kinds = ("passwords", "attemptWindows", "recoveryWindows", "signIns", "entries", "codes", "sessions", "settings",
                 "unknownSettings", "defaults", "rarities", "health", "rests", "comparisons")
        self.assertTrue(all(report[kind] > 0 for kind in kinds))
        self.assertEqual(sum(report[kind] for kind in kinds), report["rows"])
        report = self.report("digest", "digest_replay")
        self.assertEqual(report["sha256"] + report["hmac"] + report["pbkdf2"], report["rows"])

    def test_the_campaign_report_holds_only_counts(self):
        report = self.report("accounts", "account_restart")
        self.assertIs(report.pop("secretsSearched"), True)
        self.assertTrue(all(type(value) is int and value > 0 for value in report.values()))
        self.assertIsNone(re.search(r"[0-9a-f]{32}", json.dumps(report)))


if __name__ == "__main__":
    unittest.main()
