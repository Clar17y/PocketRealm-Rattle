"""Check the comparison, restart record and published figures."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.field.results.check import digest, read
from realm.journeys.results import check
from realm.results.recorded import check_table


class Journeys(unittest.TestCase):
    def test_pinned_comparison(self):
        r = read("focus_replay", check.HERE)
        self.assertTrue(r["compared"])
        self.assertEqual(r["revision"], "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31")
        self.assertEqual(r["ways"], 11**2)
        self.assertEqual(r["outlooks"], 3 * 2501)
        self.assertEqual(r["ambushes"], r["sites"])
        # Each of the nine wild zones also has a plain choice at every tier.
        self.assertEqual(r["rows"], 9 * 4 + sum(r[key] for key in (
            "choices", "offers", "shares", "outlooks", "harvests", "rests", "breaks", "ways",
            "lists", "sizes", "rolls", "ambushes", "sites", "places")))
        self.assertCountEqual(r["negativeControls"], [
            "otherTier", "otherOrder", "otherExpectation", "otherYield", "otherStart",
            "otherWay", "otherFirst", "otherTurn", "otherCreature", "otherFamily",
            "otherPlace", "omittedLine",
        ])
        for total, cases in (
            ("choices", ("unknownFamily", "otherZone", "dropped", "paused")),
            ("lists", ("ties", "beyondEnd")),
            ("harvests", ("dearer", "richer", "exhausted")),
            ("ambushes", ("otherAmbush", "familyAbsent")),
            ("sites", ("otherSite",)),
            ("places", ("otherPlace",)),
        ):
            for case in cases:
                self.assertTrue(0 < r[case] < r[total], case)
        self.assertTrue(0 < r["underEvents"] < r["rolls"] + r["ambushes"])
        for change in ("fewerAmbushes", "fewerSites", "morePlaces"):
            self.assertGreater(r[change], 0)
        for key in ("source_sha256", "input_sha256", "output_sha256"):
            self.assertTrue(digest(r[key]))

    def test_restarts(self):
        played = read("focus_restart", check.HERE)
        self.assertTrue(digest(played["saves_sha256"]))
        c = played["counts"]
        self.assertEqual((c["tracked"], c["prospected"], c["members"], c["kills"]), (2, 2, 2, 2))
        scouts = c["tracked"] + c["prospected"]
        self.assertEqual(c["damaged"], 3 * scouts)
        for key in ("INVALID_TIER", "INVALID_TURNS", "INVALID_TRACKING_FAMILY", "INVALID_PROSPECTING_RESOURCE"):
            self.assertEqual(c[key], 2 * scouts, key)  # Estimate and submit.
        for key in ("season", "partial", "arrived", "party_travel"):
            self.assertEqual(c[key], 1, key)
        routes = c["partial"] + c["arrived"]
        self.assertEqual(c["route_kills"], 2 * routes)
        self.assertEqual(c["stale"], 2 * scouts + routes + c["party_travel"] + c["members"] + c["kills"] + c["route_kills"])
        self.assertEqual(c["place_pages"], 3 * scouts)
        self.assertGreaterEqual(c["pages"], 2 * 2 * scouts)
        self.assertEqual(c["gather"], 2)
        self.assertGreater(min(c["escape"], c["knockout"]), 0)

    def test_report(self):
        lines = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        table = check.coverage_table()
        check_table(lines, table, "coverage")
        for wrong in (table[:2] + table[:1:-1], table[:-1] + [table[-1].replace("forms", "form")]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                check_table(lines, wrong, "coverage")


if __name__ == "__main__":
    unittest.main()
