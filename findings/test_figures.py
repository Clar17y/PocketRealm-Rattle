"""Fail when the report quotes a number the records no longer give, or links to nothing.

    python3 -B -m unittest discover -s findings

In the Markdown a checked number is followed by an invisible comment that names
its figure, for example `690<!--=native_tests_last-->`.
"""
import json
import re
import unittest
from pathlib import Path

import figures

HERE = Path(__file__).resolve().parent
PAGES = sorted(HERE.glob("*.md"))
QUOTED = re.compile(r"([0-9][0-9,.]*[0-9]|[0-9])<!--=(\w+)-->")
LINK = re.compile(r"\]\(([^)#\s]+)(#[^)\s]*)?\)")


def mismatches(text: str, data: dict) -> list[str]:
    bad = []
    for shown, name in QUOTED.findall(text):
        if name not in data:
            bad.append(f"{name}: unknown figure")
        elif float(shown.replace(",", "")) != float(data[name]):
            bad.append(f"{name}: report says {shown}, records give {data[name]}")
    return bad


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = figures.compute()

    def test_generated_files_are_current(self):
        saved = json.loads(figures.FIGURES.read_text(encoding="utf-8"))
        fresh = {k: v for k, v in self.data.items() if k not in ("crates", "rows")}
        self.assertEqual(saved, json.loads(json.dumps(fresh)))
        self.assertEqual(figures.AREAS.read_text(encoding="utf-8"), figures.areas_page(self.data))

    def test_quoted_numbers_match_the_records(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(QUOTED.findall(text)), 30, "the report lost its checked numbers")
        for page in PAGES:
            self.assertEqual(mismatches(page.read_text(encoding="utf-8"), self.data), [], page.name)

    def test_a_changed_record_is_noticed(self):
        text = "690<!--=native_tests_last--> and 1,248<!--=game_clauses-->"
        data = {"native_tests_last": 690, "game_clauses": 1248}
        self.assertEqual(mismatches(text, data), [])
        self.assertEqual(len(mismatches(text, {**data, "native_tests_last": 691})), 1)
        self.assertEqual(len(mismatches(text, {"game_clauses": 1248})), 1)

    def test_every_release_has_a_row(self):
        records = list(figures.ROOT.glob("realm/*/results/build.json"))
        self.assertEqual(len(self.data["rows"]), len(records) + 1)
        tests = [row["native_tests"] for row in self.data["rows"]]
        self.assertEqual(len(set(tests)), len(tests), "two releases share a test count, so their order is unknown")

    def test_links_lead_somewhere(self):
        for page in PAGES:
            for target, _ in LINK.findall(page.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                self.assertTrue((page.parent / target).exists(), f"{page.name}: {target}")

    def test_nothing_private_is_published(self):
        for page in PAGES + [HERE / "figures.py", HERE / "figures.json"]:
            text = page.read_bytes().decode("utf-8")
            self.assertNotRegex(text, r"[A-Za-z]:[\\/]|/home/|/Users/|\r", page.name)


if __name__ == "__main__":
    unittest.main()
