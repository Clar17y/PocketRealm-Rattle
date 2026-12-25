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

    def test_figures_taken_from_other_pages_are_still_there(self):
        # These pages have their own checks. The report repeats only these phrases from them.
        cited = {
            "evidence/README.md": ["Rattle had a lower median than numeric Node in 56", "lower median than Rattle in 39"],
            "synthesis/RESULTS.md": [
                "| Warm computation | Numeric Node | 14 | 14 | 0 |",
                "| Warm computation | Rust | 2 | 26 | 0 |",
            ],
            "turnbridge/results/REPORT.md": ["0.449 ms with the original calculator and 29.910 ms"],
            "proofbatch/README.md": ["from 368 to 133 seconds"],
            "realm/PROGRESS.md": ["22 of the 27 areas"],
            "README.md": [
                "all 278 method and path pairs",
                "recorded bootstrap took 3 h 24 min",
                "changed 24 hit chances",
            ],
            "boss/results/REPORT.md": ["183"],
            "realm/rooms/results/REPORT.md": ["exposed 207 differences"],
            "realm/vault/results/REPORT.md": ["64 KiB"],
        }
        for name, phrases in cited.items():
            text = (figures.ROOT / name).read_text(encoding="utf-8")
            for phrase in phrases:
                self.assertIn(phrase, text, name)

    def test_the_stated_number_of_findings_is_the_number_listed(self):
        rows = re.findall(r"^\| \d+ \|", (HERE / "ORIGINAL.md").read_text(encoding="utf-8"), re.M)
        report = (HERE / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"lists {len(rows)} findings", report)

    def test_release_reports_agree_with_their_records(self):
        self.assertEqual(figures.report_disagreements(), [])

    def test_links_lead_somewhere(self):
        for page in PAGES:
            for target, _ in LINK.findall(page.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                self.assertTrue((page.parent / target).exists(), f"{page.name}: {target}")

    def test_nothing_private_is_published(self):
        for page in PAGES + [HERE / "figures.py", HERE / "figures.json"]:
            text = page.read_bytes().decode("utf-8")
            self.assertNotRegex(text, r"\b[A-Za-z]:[\\/](?!/)|/home/|/Users/|\r", page.name)


if __name__ == "__main__":
    unittest.main()
