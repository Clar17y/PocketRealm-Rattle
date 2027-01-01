"""Fail when the report quotes a number the records no longer give, or links to nothing.

    python3 -B -m unittest discover -s findings

In the Markdown a checked number is followed by an invisible comment that names
its figure, for example `690<!--=native_tests_last-->`.
"""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import figures

HERE = Path(__file__).resolve().parent
PAGES = sorted(HERE.glob("*.md"))
QUOTED = re.compile(r"([0-9][0-9,.]*[0-9]|[0-9])<!--=(\w+)-->")
LINK = re.compile(r"\]\(([^)#\s]*)(#[^)\s]*)?\)")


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
        tests = {row["native_tests"] for row in self.data["rows"]}
        self.assertEqual(self.data["releases"], len(tests), "two releases share a test count, so their order is unknown")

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
        only_for_sums = {"later_comparisons": {"later_rattle_beats_node", "later_node_beats_rattle"},
                         "build_minutes": {"build_seconds"}, "program_mib": {"program_bytes"}}
        for name in figures.CITED:
            self.assertTrue(name in used or any(name in parts and total in used for total, parts in only_for_sums.items()), name)
        for pattern in (r"no page says (\d+) of this", r"(\d+)"):  # A lost phrase, and one that no longer names a single number.
            with mock.patch.dict(figures.CITED, routes=("realm/PROGRESS.md", pattern)), self.assertRaises(ValueError):
                figures.cited()

    def test_a_draft_keeps_the_numbers_of_the_last_release(self):
        saved = json.loads(figures.FIGURES.read_text(encoding="utf-8"))
        names = [name for name, (page, _) in figures.CITED.items() if page == figures.SERVER_REPORT]
        with mock.patch.object(figures, "last_server_release", return_value={**saved, **dict.fromkeys(names, 7), "ranking_week_s": 8}):
            found = figures.cited()
            self.assertEqual({found[name] for name in names}, {7})
            self.assertEqual((found["bot_steps"], found["routes"]), (7, saved["routes"]))
            self.assertEqual(figures.rankings()["ranking_week_s"], 8)

    def test_only_a_draft_keeps_them(self):
        check = (figures.ROOT / "online/server/check.py").read_text(encoding="utf-8")
        for status, keeps in (("Draft. The release check has not run.", True), ("The complete run matched the listed exceptions.", False)):
            self.assertIn(status, check, "the report begins with other words now")
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(figures, "ROOT", Path(folder)):
                report = Path(folder) / figures.SERVER_REPORT
                report.parent.mkdir(parents=True)
                report.write_text(f"# Title\n\n**{status}**\n", encoding="utf-8")
                self.assertEqual(bool(figures.last_server_release()), keeps, status)

    def test_the_page_says_when_it_keeps_them(self):
        text = (HERE / "SERVER.md").read_text(encoding="utf-8")
        self.assertEqual("**The report is a draft at the moment.**" in text, bool(figures.last_server_release()))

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

    def test_tests_do_not_count_as_code(self):
        source = "use a;\n\n#[cfg(test)]\n#[allow(dead)]\npub fn made(\n) -> u8 {\n    1\n}\n\nfn b() {}\n#[cfg(test)]\nuse c;\n"
        source += "impl D {\n    #[cfg(test)]\n    fn e() {\n        if x {\n        }\n    }\n    fn f() {}\n}\n#[cfg(test)]\nmod tests {\n    fn g() {}\n}\n#[test]\nfn h() {\n    b();\n}\n"
        code, tests = figures.without_tests(source)
        self.assertEqual(code, "use a;\n\n\nfn b() {}\nimpl D {\n    fn f() {}\n}")
        self.assertEqual(tests, 6 + 2 + 5 + 4 + 4)
        for path in figures.ROOT.glob("realm/*/src/**/*.rt"):
            if not path.name.endswith("tests.rt") and path.parent.name != "tests":
                self.assertFalse("#[test]" in figures.without_tests(path.read_text(encoding="utf-8"))[0], path)

    def test_files_in_folders_count_too(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(figures, "ROOT", Path(folder)):
            for name, rows in {"lib.rt": 1, "flows/a.rt": 2, "tests/b.rt": 4, "act/tests.rt": 8}.items():
                path = Path(folder, "crate/src", name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fn a() {}\n" * rows, encoding="utf-8")
            found = figures.crate(Path(folder, "crate"))
        self.assertEqual((found["files"], found["code_lines"], found["test_lines"]), (2, 3, 12))

    def test_the_packages_without_clauses_are_named(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        named = re.findall(r"\]\(\.\./(realm/[\w/]+)/src/lib\.rt\)", text)
        self.assertEqual(sorted(named), self.data["game_crates_without_clauses"])
        self.assertIn("Five of the game packages have no clause at all", text)
        self.assertEqual(len(named), 5)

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

    def test_the_text_about_releases_is_current(self):
        # New records change the figures by themselves. These sentences need an editor.
        text = (HERE / "README.md").read_text(encoding="utf-8")
        self.assertIn("The last release of the local game that added areas brought eleven at once", text)
        self.assertIn("| Measure | First release | Last release that added areas |", text)
        self.assertEqual(self.data["rows"][-1]["area"], "wiki", "the report describes an older release as the last that added areas")
        self.assertIn("Eight areas of the last release that added any have a report and no build record", (HERE / "METHODS.md").read_text(encoding="utf-8"))
        self.assertEqual(len(self.data["areas_without_record"]), 8)
        self.assertEqual(self.data["server_peak_last_release"], "standings", "the table names Rankings for the server's memory")
        self.assertEqual(self.data["check_longest_release"], "quests", "the text names Quests for the longest full check")
        self.assertEqual(self.data["slowest_request_release"], "accounts", "the text names creating an account as the slowest request")
        self.assertGreater(self.data["driver_lines"], self.data["game_code_lines"] + self.data["app_code_lines"],
                           "the text says that the drivers are larger than the native game")
        outside = re.search(r"\*\*Outside the port:\*\*.*", text)[0]
        self.assertEqual(self.data["areas_unfinished"], ["admin"], "the text names the host's desk as the only area with gaps")
        self.assertIn("the host's desk", outside)

    def test_only_what_the_server_needs_counts_as_the_server(self):
        needed = {p.relative_to(figures.ROOT).as_posix() for p in figures.needed_by(figures.SERVER / "app")}
        self.assertEqual({c["path"] for c in self.data["crates"]["server"]} - needed, set())
        # These build packages of the local game once more. The few lines that they add are not counted.
        self.assertEqual({p for p in needed if p.startswith("realm/online/")} - {c["path"] for c in self.data["crates"]["server"]},
                         {"realm/online/shared/hand/bossfight", "realm/online/shared/hand/pvp", "realm/online/shared/hand/raidfight",
                          "realm/online/shared/hand/tactics", "realm/online/parts/battle/siteplay"})

    def test_the_text_about_the_server_is_current(self):
        text = (HERE / "SERVER.md").read_text(encoding="utf-8")
        self.assertNotIn("@@", text, "a result of the last run is missing")
        self.assertGreater(2 * self.data["server_rule_clauses"], self.data["game_clauses"],
                           "the text says that the server calls most rules of the local game")
        self.assertIn("The server is a little larger than the application of the local game", text)
        self.assertTrue(1.02 < self.data["server_code_lines"] / self.data["app_code_lines"] < 1.15)
        for size in ("half", "one", "whole"):
            original, typescript, server = (self.data[f"people_{who}_{size}"] for who in ("original", "typescript", "server"))
            self.assertGreater(server, typescript, "the text says that the Rattle server bore more people on every size of machine")
            self.assertGreaterEqual(typescript / original, 6 if size == "half" else 2, "the text says how many more people PocketRealm's newest server bears")
        self.assertEqual(self.data["people_only_refused"], ["half", "one"], "the text says where every failed request was a refusal")
        self.assertGreater(self.data["alpine_ms"], self.data["ubuntu_ms"], "the text says that the original is slower on Alpine")
        self.assertGreater(self.data["hurry_ms_server"], self.data["hurry_ms_typescript"], "the text says where the Rattle server is slower")
        self.assertEqual([self.data[f"hurry_failed_{who}"] for who in ("typescript", "server")], [0, 0], "the text says that both answered every request")
        self.assertEqual(self.data["hurry_typical_later"], ["memory_100", "memory_1000", "disk_1000"], "the text says when a typical answer comes later")
        self.assertIn("quicker one, except for a hundred players with the data in memory.", text)
        for key, slower in (("explore_ms", "server"), ("explore_half_ms", "server"), ("explore_most_ms", "typescript"), ("explore_room_ms", "server")):
            self.assertEqual(max(("typescript", "server"), key=lambda who: self.data[f"{key}_{who}"]), slower, f"the text says who is slower: {key}")

    def test_a_crowd_above_which_nobody_measured_is_called_or_more(self):
        for page in PAGES:
            for name, open_end in re.findall(r"<!--=people_((?:original|before|typescript|server)_\w+)-->( or more)?", page.read_text(encoding="utf-8")):
                self.assertEqual(bool(open_end), name in self.data["people_open_end"], f"{page.name}: {name}")

    def test_links_lead_somewhere(self):
        for page in PAGES:
            for target, anchor in LINK.findall(page.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                goal = page.parent / target if target else page
                self.assertTrue(goal.exists(), f"{page.name}: {target}")
                if anchor and goal.suffix == ".md":
                    titles = re.findall(r"^#+ (.*)$", goal.read_text(encoding="utf-8"), re.M)
                    slugs = {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}
                    self.assertIn(anchor[1:], slugs, f"{page.name}: {target}{anchor}")

    def test_nothing_private_is_published(self):
        for page in PAGES + [HERE / name for name in ("figures.py", "figures.json", "effects.mjs", "effects.json")]:
            text = page.read_bytes().decode("utf-8")
            self.assertNotRegex(text, r"\b[A-Za-z]:[\\/](?!/)|/home/|/Users/|\r", page.name)


if __name__ == "__main__":
    unittest.main()
