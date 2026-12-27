"""The saved checks and times are complete, and the report gives their numbers."""
import json
from pathlib import Path
import re
import unittest

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parents[1] / "checks"
KINDS = ("silent", "slow", "half", "deaf", "hasty")
SIZES = ("0", "1", "10", "60", "120", "400")


def cell(times, kind, size):
    """What the report says about the pages beside this crowd."""
    row = times["crowds"][kind].get(size)
    return f"{row['median']:,.0f} ({row['longest']:,.0f})" if row else "not measured"


class Results(unittest.TestCase):
    def report(self, name):
        raw = (HERE / f"{name}.json").read_bytes()
        self.assertEqual((raw.count(b"\n"), raw[-1:]), (1, b"\n"))
        return json.loads(raw)

    def test_every_check_ran(self):
        report = self.report("connection_stress")
        statuses = report.pop("statuses")
        self.assertEqual(sum(statuses.values()), report["answers"])
        # Every answer that the reader of requests can give, and a page that does not exist.
        self.assertEqual(set(statuses), {"200", "400", "403", "404", "405", "413", "415", "431"})
        self.assertIs(report.pop("idle"), True)
        self.assertTrue(all(type(count) is int and count > 0 for count in report.values()))
        self.assertEqual((report["stayed"], report["rounds"]), (128, len(KINDS)))
        self.assertEqual(report["kills"] * 5, report["storms"] * 3)

    def test_two_programs_gave_the_same_answers(self):
        both, checks = self.report("answers"), self.report("connection_stress")
        # The release with the Arena has the same pages and still took one connection after the other.
        arena = json.loads((HERE.parents[1] / "pvp/results/build.json").read_bytes())
        self.assertEqual({name: found.pop("binary_sha256") for name, found in both.items()},
                         {"before": arena["binary_sha256"], "after": self.report("after")["binary_sha256"]})
        self.assertEqual(both["before"], both["after"])
        self.assertRegex(both["after"].pop("sha256"), "^[0-9a-f]{64}$")
        self.assertEqual(both["after"], {name: checks[name] for name in ("answers", "statuses")})

    def test_the_times_belong_to_two_programs(self):
        before, after = self.report("before"), self.report("after")
        self.assertNotEqual(before["binary_sha256"], after["binary_sha256"])
        for report in (before, after):
            self.assertRegex(report["binary_sha256"], "^[0-9a-f]{64}$")
            self.assertEqual(set(report["crowds"]), set(KINDS))
            for sizes in report["crowds"].values():
                self.assertEqual(tuple(sizes), SIZES[:len(sizes)])
            self.assertEqual(set(report["refused_after_ms"]), {"0", "5", "20", "50", "200"})
        # The new program was measured beside every crowd, with all pages.
        for sizes in after["crowds"].values():
            self.assertEqual([row["pages"] for row in sizes.values()], [30] * len(SIZES))
        # Whoever sends at once keeps the place.
        self.assertEqual(after["refused_after_ms"]["0"], 0)

    def test_the_report_gives_these_numbers(self):
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        before, after, checks = self.report("before"), self.report("after"), self.report("connection_stress")
        rows = re.findall(r"^\| (\d+) (\w+) \| (.+) \| (.+) \|$", text, re.M)
        self.assertGreater(len(rows), len(KINDS))
        self.assertEqual({kind for _, kind, *_ in rows}, set(KINDS))
        for size, kind, old, new in rows:
            self.assertEqual((old, new), (cell(before, kind, size), cell(after, kind, size)), (size, kind))
        samples = (HERE.parents[1] / "http/src/tests.rt").read_text(encoding="utf-8")
        self.assertIn("for _ in 0..12_000 {", samples)
        for words in (
            "12,000 altered requests", f"{checks['answers']} answers", f"{checks['pages']} pages",
            f"{checks['storms']} storms, {checks['kills']} of them", f"{checks['made_room']} of 300",
            f"{after['refused_after_ms']['20']} of 30 pages were refused when 20 milliseconds",
            f"{after['refused_after_ms']['50']} of 30 after 50 milliseconds",
        ):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
