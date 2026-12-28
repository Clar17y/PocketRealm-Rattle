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

    def test_every_new_difference_is_described_once(self):
        _, _, listed = self.page.partition("\n## The new differences\n")
        entries = re.findall(r"^- \*\*(?:Original|Rattle|Neither)\.\*\* .+\n  \[.+$", listed, re.M)
        new = sorted((test["file"], str(test["line"])) for test in self.tests if test["verdict"] == "new")
        self.assertEqual(sorted(re.findall(ORIGINAL, "\n".join(entries))), new)
        self.assertEqual(sorted(re.findall(ORIGINAL, listed)), new)
        self.assertIn(f"The {len(new)} tests come down to {len(entries)} differences.", listed)


if __name__ == "__main__":
    unittest.main()
