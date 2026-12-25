"""Fail when the report quotes a number the records no longer give, or links to nothing.

    python3 -B -m unittest discover -s findings

In the Markdown a checked number is followed by an invisible comment that names
its figure, for example `690<!--=native_tests_last-->`.
"""
import json
import re
import unittest
from pathlib import Path
from unittest import mock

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

    def test_every_number_in_the_pages_names_its_record(self):
        for page in PAGES:
            if page != figures.AREAS:  # That page is generated from the records as a whole.
                self.assertEqual(figures.unmarked(page.read_text(encoding="utf-8")), [], page.name)

    def test_a_number_without_a_record_is_noticed(self):
        for text in ("It took 12 minutes.", "The [first 28 workloads](a.md)", "| 1,024 | 7<!--=areas--> |", "1. All 3 parts"):
            self.assertEqual(len(figures.unmarked(text)), 1, text)
        source = f"[code]({figures.PINNED}a.ts#L5)"
        for text in ("## 1. Heading", "2. A step", "`cap 104`", "[a](b2.md#L7)", "1,024<!--=areas-->", f"Pays 5 gold. {source}",
                     "```sh\npython3 a.py\n```"):
            self.assertEqual(figures.unmarked(text), [], text)

    def test_numbers_of_other_pages_are_read_again(self):
        used = {name for page in PAGES for _, name in QUOTED.findall(page.read_text(encoding="utf-8"))}
        only_for_sums = {"later_comparisons": {"later_rattle_beats_node", "later_node_beats_rattle"}}
        for name in figures.CITED:
            self.assertTrue(name in used or any(name in parts and total in used for total, parts in only_for_sums.items()), name)
        for pattern in (r"no page says (\d+) of this", r"(\d+)"):  # A lost phrase, and one that no longer names a single number.
            with mock.patch.dict(figures.CITED, areas=("realm/PROGRESS.md", pattern)), self.assertRaises(ValueError):
                figures.cited()

    def test_missing_numbers_are_filled_in(self):
        text = figures.fill("?<!--=releases--> releases, 1<!--=game_clauses--> clauses, 5 more", {"releases": 30, "game_clauses": 1569})
        self.assertEqual(text, "30<!--=releases--> releases, 1,569<!--=game_clauses--> clauses, 5 more")
        with self.assertRaises(KeyError):
            figures.fill("?<!--=no_such_figure-->", {})

    def test_starts_of_the_program_do_not_count_as_requests(self):
        requests, starts = figures.samples({
            "processes": [{"samples_ns": [{"cycle": 1, "read": 2000, "node": 7}, {"cycle": 2, "read": 4000, "node": 9}]}],
            "sizes": [{"fighters": 8, "samples_ns": {"page": [3000], "round": [9000], "idle_start": [5000]}}],
        })
        self.assertEqual(requests, {"read": [2000, 4000], "page, 8 fighters": [3000]})
        self.assertEqual(starts, {"round, 8 fighters": [9000], "idle_start, 8 fighters": [5000]})

    def test_the_packages_without_clauses_are_named(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        named = re.findall(r"\]\(\.\./(realm/\w+)/src/lib\.rt\)", text)
        self.assertEqual(sorted(named), self.data["game_crates_without_clauses"])
        self.assertIn("Two of the game packages have no clause at all", text)
        self.assertEqual(len(named), 2)

    def test_the_findings_are_numbered_without_a_gap(self):
        rows = re.findall(r"^\| (\d+) \|", (HERE / "ORIGINAL.md").read_text(encoding="utf-8"), re.M)
        self.assertEqual([int(n) for n in rows], list(range(1, self.data["findings"] + 1)))

    def test_the_effects_named_in_the_page_are_the_ones_in_the_record(self):
        effects = json.loads((HERE / "effects.json").read_text(encoding="utf-8"))["effects"]
        plain = lambda words: words.lower().replace("'", "").replace("_", " ").removeprefix("use ")
        rows = re.findall(r"^\| [12] \| ([^|]*)\|", (HERE / "ORIGINAL.md").read_text(encoding="utf-8"), re.M)
        for text, names in zip(rows, (
            [plain(i) for i, r in effects.items() if not r["group"]],
            [plain(i) for i, r in effects.items() if r.get("boss")],
        ), strict=True):
            named = [plain(i) for i in effects if plain(i) in plain(text)]
            self.assertEqual(sorted(named), sorted(names))

    def test_no_bonus_called_unused_is_read_by_the_server(self):
        bonuses = json.loads((HERE / "effects.json").read_text(encoding="utf-8"))["bonuses"]
        self.assertEqual(bonuses["passive_talents_named_outside_their_definition"], 0)
        self.assertEqual([p for p in bonuses["files_with_the_talent_bonus"] if p.startswith("apps/")],
                         ["apps/web/src/components/screens/TalentTree.tsx"])
        self.assertEqual([p for p in bonuses["files_with_the_drop_rate"] if p.startswith("apps/")],
                         ["apps/api/src/services/worldEventService.ts"])

    def test_every_finding_links_to_the_pinned_original(self):
        text = (HERE / "ORIGINAL.md").read_text(encoding="utf-8")
        revision = json.loads((HERE / "effects.json").read_text(encoding="utf-8"))["revision"]
        self.assertIn(revision, figures.PINNED)
        for row in re.findall(r"^\| \d+ \|.*$", text, re.M):
            self.assertRegex(row, re.escape(figures.PINNED) + r"\S+#L\d+", row[:80])
        for link in re.findall(r"https://github\.com/Clar17y/PocketRealm/\S+?(?=[)\s])", text):
            self.assertIn(revision, link)

    def test_release_reports_agree_with_their_records(self):
        self.assertEqual(figures.report_disagreements(), [])

    def test_links_lead_somewhere(self):
        for page in PAGES:
            for target, _ in LINK.findall(page.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                self.assertTrue((page.parent / target).exists(), f"{page.name}: {target}")

    def test_nothing_private_is_published(self):
        for page in PAGES + [HERE / name for name in ("figures.py", "figures.json", "effects.mjs", "effects.json")]:
            text = page.read_bytes().decode("utf-8")
            self.assertNotRegex(text, r"\b[A-Za-z]:[\\/](?!/)|/home/|/Users/|\r", page.name)


if __name__ == "__main__":
    unittest.main()
