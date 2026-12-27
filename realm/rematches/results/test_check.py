"""Offline controls for the manifest of the training fights and two saved observations."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.rematches.results import check
from realm.field.results.check import read
from realm.results.offline import Recorded


class Training(Recorded, unittest.TestCase):
    check, added = check, 5
    needed = ("realm/siteplay/CONTRACT.md", "realm/siteplay/src/lib.rt", "realm/siteplay/specs/Lib.antt",
              "realm/siteplay/probe/src/main.rt", "realm/app/src/state.rt", "realm/app/src/attire.rt", "realm/tactics/src/lib.rt",
              "realm/app/src/badge_events.rt", "realm/app/src/season_log.rt", "realm/checks/season_restart.py")

    def test_accounting(self):
        rules, played = (read(name, check.HERE) for name in (*check.PROBES, *check.GAMES))
        counts = rules["counts"]
        self.assertTrue(rules["compared"] and all(counts.values()))
        self.assertEqual((rules["variants"], rules["actions"]), (107 * 11, 50))
        self.assertEqual((counts["lockedBySite"], counts["lockedByExpedition"]), (32, 16))
        fights = counts["victory"] + counts["defeat"] + counts["draw"]
        # Combinations of four checks at zero and one HP, then seven cooldown boundaries.
        self.assertEqual(rules["requests"], fights + 16 * 2 + 7)
        self.assertTrue(fights <= counts["rounds"] <= 100 * fights)
        # Fights that only the original starts are no part of the comparison.
        self.assertEqual(sum(n for name, n in counts.items() if name.startswith("withoutHealth")), 400)
        self.assertGreater(len(played["ends"]), 1)
        self.assertEqual(sum(played["ends"].values()), played["training"])
        self.assertGreater(played["variants"], played["creatures"])
        self.assertGreater(played["training"], played["variants"])
        self.assertEqual(len(played["passed"]), len(set(played["passed"])))
        self.assertTrue(all(played["damaged"].values()))
        self.assertTrue({"kill", "stale_forms", "between_writes", "two_members", "active_season", "ended_season"}
                        <= set(played["passed"]))
        self.assertTrue(played["training"] <= played["rounds"] <= 100 * played["training"])
        self.assertGreaterEqual(played["kills"], 2)


if __name__ == "__main__":
    unittest.main()
