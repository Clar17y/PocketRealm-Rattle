"""Check the shop results and the numbers quoted in the report."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.field.results.check import read
from realm.results.recorded import check_table
from realm.shop.results import check


class Shop(unittest.TestCase):
    def test_original_and_probes(self):
        record = read("shop_replay", check.HERE)
        self.assertEqual(record["revision"], "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31")
        self.assertRegex(record["source_sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(record["compared"])
        self.assertEqual(record["negativeControls"], ["rules", "combat"])
        counts = record["coverage"]
        self.assertEqual(set(counts), set("BUY CHARGE ORDER RESET TOME RECIPE MOVE WALK WINDOW GRANT SWEEP NODE EDGE LUCK SKIN".split()))
        self.assertGreater(min(counts.values()), 0)
        self.assertEqual(sum(counts.values()), record["rules"]["cases"])
        self.assertEqual(counts["ORDER"], 8)
        self.assertEqual((counts["SWEEP"], record["raised"]), (1, 10_000_001))
        self.assertEqual(counts["NODE"], counts["EDGE"])
        self.assertEqual(record["combat"]["cases"], 4 * 6 * 2)
        self.assertGreater(record["draws"], 0)
        self.assertGreater(record["changed"], 0)
        self.assertLessEqual(2 * record["changed"], record["combat"]["cases"])
        for key in ("rules", "combat"):
            for stream in ("inputs", "answers"):
                self.assertRegex(record[key][stream], r"^[0-9a-f]{64}$")

    def test_restart(self):
        record = read("shop_restart", check.HERE)
        self.assertTrue(record["staleAfterRestart"] and record["repeated"])
        self.assertTrue(record["lostReply"] and record["simultaneousRetry"])
        self.assertTrue(record["stoppedBeforeReplace"] and record["stoppedAfterReplace"])
        self.assertEqual(record["products"], list(range(15)))
        self.assertGreaterEqual(record["simultaneousMembers"], 2)
        self.assertEqual(record["kills"], 3 + 2)
        self.assertEqual(record["shielded"], 1)
        self.assertGreater(record["ambushes"], record["shielded"])
        self.assertEqual(record["purchases"], len(record["products"]) + 5 + 4 + 2 + record["simultaneousMembers"])
        self.assertRegex(record["saves_sha256"], r"^[0-9a-f]{64}$")

    def test_report_quotes_the_table(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(report, table, "coverage")
        with self.assertRaisesRegex(ValueError, "coverage"):
            check_table(report, table[:-1] + ["altered"], "coverage")


if __name__ == "__main__":
    unittest.main()
