"""The page must agree with the list of verdicts."""
from collections import Counter
import json
from pathlib import Path
import re
import unittest

HERE = Path(__file__).parent
ORIGINAL = r"https://github\.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/([\w./]+)#L(\d+)"


class Page(unittest.TestCase):
    def setUp(self):
        self.page = (HERE / "README.md").read_text(encoding="utf-8")
        self.tests = [json.loads(line) for line in (HERE / "verdicts.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_the_table_counts_the_verdicts(self):
        verdicts = "same", "named", "new", "not_applicable"
        self.assertEqual({test["verdict"] for test in self.tests}, set(verdicts))
        self.assertEqual(len({(test["file"], test["line"], test["test"]) for test in self.tests}), len(self.tests))
        counts = Counter((area, test["verdict"]) for test in self.tests for area in (test["area"], "Total"))
        rows = re.findall(r"^\| \**([^|*]+?)\** \| \**([\d,]+)\** \|(.*)\|$", self.page, re.M)
        self.assertEqual({row[0] for row in rows}, {area for area, _ in counts})
        for area, whole, rest in rows:
            with self.subTest(area=area):
                numbers = [int(number.replace(",", "")) for number in re.findall(r"[\d,]+", rest)]
                self.assertEqual(numbers, [counts[area, verdict] for verdict in verdicts])
                self.assertEqual(int(whole.replace(",", "")), sum(numbers))

    def places(self, key, value):
        return sorted((test["file"], str(test["line"])) for test in self.tests if test.get(key) == value)

    def test_the_second_answers_are_counted(self):
        second = Counter((test["verdict"], test["second"]) for test in self.tests if "second" in test)
        new, right, partly = (second.pop(key) for key in (("new", "right"), ("same", "right"), ("same", "partly right")))
        self.assertFalse(second)
        self.assertEqual(new, len(self.places("verdict", "new")))
        self.assertIn(f"checked all {new} tests with a new difference and {right + partly} random tests", self.page)
        self.assertIn(f"Of the {right + partly}, {right} were right in full.", self.page)
        named = re.findall(ORIGINAL, self.page.partition("\n## The new differences\n")[0])
        self.assertEqual(sorted(named), self.places("second", "partly right"))

    def test_repairs_identify_the_first_finding_and_check(self):
        original, section = self.page.split("## Repaired since the first version")
        numbers = re.findall(r"^- \*\*\w+\.\*\* (\d+)\.", original, re.M)
        self.assertEqual(list(map(int, numbers)), list(range(1, 55)))
        rows = re.findall(r"^\| (\d+[ab]?) \| \w+ \d+ \| [^|]+ \| `(\w+\.py) ([^`]+)` \|$", section, re.M)
        self.assertEqual(len(rows), 33)
        self.assertEqual(len({number for number, _, _ in rows}), len(rows))
        for number, script, cases in rows:
            self.assertIn(number.rstrip("ab"), numbers)
            for case in cases.split(", "):
                words = case.split()
                if words[0].endswith(".py"):
                    script = words.pop(0)
                text = (HERE.parents[1] / "realm/online/trial" / script).read_text(encoding="utf8")
                for word in words:
                    self.assertRegex(text, rf"\b{word}\b")

    def test_every_new_difference_is_described_once(self):
        _, _, listed = self.page.partition("\n## The new differences\n")
        entries = re.findall(r"^- \*\*(?:Original|Rattle|Neither)\.\*\* .+\n  \[.+$", listed, re.M)
        new = self.places("verdict", "new")
        self.assertEqual(sorted(re.findall(ORIGINAL, "\n".join(entries))), new)
        self.assertEqual(sorted(re.findall(ORIGINAL, listed)), new)
        self.assertIn(f"The {len(new)} tests come down to {len(entries)} differences.", listed)
        better = sum(entry.startswith("- **Original.**") for entry in entries)
        played = listed.partition("\n### In normal play\n")[2].partition("\n### ")[0].count("\n- **")
        report = " ".join((HERE.parent / "server/REPORT.in.md").read_text(encoding="utf-8").split())
        for sentence in (f"[{len(entries)} more differences](../original_tests/README.md)", f"{better} of them are better in the original.",
                         f"A player can meet {played} of the {len(entries)} in normal play on that first version."):
            self.assertIn(sentence, report)


if __name__ == "__main__":
    unittest.main()
