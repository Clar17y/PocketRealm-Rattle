"""Offline controls for the wiki's manifest, its saved observations and its report."""
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.wiki.results import check
from realm.field.results.check import read
from realm.results.offline import Recorded


class Wiki(Recorded, unittest.TestCase):
    check, added = check, 26
    needed = ("realm/app/src/main.rt", "realm/app/src/page.rt", "realm/app/src/party.rt", "realm/assets.py", "realm/style.css",
              "realm/land/src/lib.rt", "realm/smith/src/lib.rt", "realm/tactics/src/data.rt", "realm/pvp/src/lib.rt",
              "realm/siteplay/src/lib.rt")

    def test_every_file_of_the_library_is_in_the_manifest(self):
        ours = {path.relative_to(check.REALM.parent).as_posix() for path in (check.REALM / "wiki").rglob("*")
                if path.suffix in (".rt", ".antt", ".bazel")}
        self.assertLess(ours, set(check.ADDED))

    def test_accounting(self):
        compared, opened = read("wiki_replay", check.HERE), read("wiki_read", check.HERE)
        script = (check.REALM / "checks/wiki_replay.mjs").read_text(encoding="utf-8")
        self.assertTrue(compared["compared"] and compared["expected_sha256"] in script)
        self.assertIn(compared["source_sha256"], (check.REALM / "checks/wiki-original.mjs").read_text(encoding="utf-8"))
        self.assertIn(compared["revision"], check.PINNED)
        # Every part that is missing still has its numbers in the library, and no other part does.
        stand_ins = (check.REALM / "wiki/src/missing.rt").read_text(encoding="utf-8")
        self.assertEqual(compared["missing"], re.findall(r"^pub mod (\w+)", stand_ins, re.M))
        pages = compared["pages"]
        self.assertEqual((len(pages), opened["pages"]), (35, 35))
        for key, value in compared["total"].items():
            self.assertEqual(value, sum(page[key] for page in pages.values()))
        # A number can stand in a cell or a line of its own and in a heading of a table.
        self.assertGreaterEqual(compared["changed_numbers_noticed"], compared["total"]["numbers"])
        self.assertEqual(len({page["sha256"] for page in pages.values()}), 35)
        # The program reads the file that was compared. Only two shields have no text, and no text is left over.
        told = read("lore_read", check.HERE)
        compared = told["compared"]
        self.assertIn(compared["sha256"], (check.REALM / "assets.py").read_text(encoding="utf-8"))
        self.assertIn(compared["revision"], check.PINNED)
        self.assertEqual((compared["without"], compared["unused"]), (["Wayfarer Aegis", "Spiritbound Aegis"], []))
        self.assertEqual([told[kind] for kind in ("creatures", "places")],
                         [compared[kind]["described"] for kind in ("creatures", "places")])
        # The additions change what the pages of the earlier path say and nothing that they do.
        now, before = (read("arrival_compare", check.REALM / area / "results") for area in ("wiki", "siteplay"))
        self.assertEqual({key for key in now.keys() | before.keys() if now.get(key) != before.get(key)}, {"replay_sha256"})

    def test_every_wrong_statement_is_linked_and_counted(self):
        lines = (check.HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
        rows = [line for line in lines if check.STATEMENT.fullmatch(line)]
        self.assertEqual(lines[0], f"# The original wiki contradicts its own game in {len(rows)} places")
        self.assertEqual(rows, [line for line in lines if line.startswith("| [") and check.PINNED in line])


if __name__ == "__main__":
    unittest.main()
