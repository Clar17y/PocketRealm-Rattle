"""Check coverage, altered answers, restart evidence and the published table."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.field.results.check import read
from realm.results.recorded import check_table
from realm.salvage.results import check


class Salvage(unittest.TestCase):
    def test_comparison(self):
        r = read("salvage_replay", check.HERE)
        self.assertTrue(r["compared"])
        self.assertEqual(r["rows"], sum(r[k] for k in ("singles", "batches", "repairs", "lists", "inventory")))
        self.assertEqual(r["inventory"], 123)
        self.assertEqual(len(set(r["negativeControls"])), len(r["negativeControls"]))
        self.assertTrue({"saleGold", "batchPrice", "combatText", "extraDraw", "gearComparison",
                         "potionText", "healTooMuch"}.issubset(r["negativeControls"]))
        self.assertTrue(all(r["refused"][k] for k in ("NOT_FOUND", "ITEM_EQUIPPED", "ITEM_SOULBOUND",
                                                       "FULL_HP", "COMBAT_ONLY", "IS_RECOVERING")))

    def test_interruption(self):
        c = read("salvage_restart", check.HERE)
        self.assertEqual(c["revision"], read("salvage_replay", check.HERE)["revision"])
        self.assertTrue(c["http"] and c["interrupted"] and c["damaged"])
        self.assertEqual((c["members"], c["raced"], c["damaged"]), (3, 3, 4))
        self.assertEqual(c["sources"], [1, 2, 3, 4])
        self.assertTrue(c["manual"] and c["season"] and c["full"] and c["trophies"])
        self.assertRegex(c["saves_sha256"], r"^[0-9a-f]{64}$")

    def test_table(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(report, table, "coverage")
        with self.assertRaisesRegex(ValueError, "coverage"):
            check_table(report, table[:-1] + ["altered"], "coverage")


if __name__ == "__main__":
    unittest.main()
