"""Keep the public build and the disposable fault tests in step with their callers."""
import sys
import unittest

import controls
from steps import REALM, REFERENCE, ROOT, trials

sys.path.append(str(ROOT))
from online.reference import timings


class Hosting(unittest.TestCase):
    def test_hosting_trial(self):
        self.assertIn("near.py", trials())
        self.assertIn("near.py", (ROOT / "scripts/verify-server.sh").read_text(encoding="utf8"))
        guide = (REALM / "online/HOSTING.md").read_text(encoding="utf8")
        results = (REALM / "online/trial/STATEMENTS.md").read_text(encoding="utf8")
        cases = {
            "boss 40": "Boss round, 40 fighters",
            "boss 64": "Boss round, 64 fighters",
            "expedition 64": "Expedition, 64 members clearing room one",
            "merge 1": "Season merge, one character",
            "merge 2": "Season merge, two characters",
            "merge 3": "Season merge, three characters",
        }
        for name, label in cases.items():
            row, = (line for line in results.splitlines() if line.startswith(f"| {name} |"))
            count = int(row.split("|")[2])
            self.assertIn(f"| {label} | {count} | {count * .020:.2f} s |", guide.splitlines())
        for phrase in ("same region", "9.5", "Alpha Wolf", "Ancient Spirit", "theme"):
            self.assertIn(phrase, guide)

    def test_machine_sizes(self):
        """The numbers are those of the published measurements, or the guide calls them provisional."""
        guide = (REALM / "online/HOSTING.md").read_text(encoding="utf8")
        runs = {size: [REFERENCE / f"measurements/people/{name}-{n}" for n in (1, 2)]
                for size, name in [("Half a processor, 512 MB", "half"), ("One processor, 2 GB", "one")]}
        measured = all(run.is_dir() for pair in runs.values() for run in pair)
        self.assertEqual("provisional" in guide, not measured)
        if not measured:
            self.skipTest("not measured yet")
        for size, pair in runs.items():
            people, memory = timings.bears(pair, "candidate")
            self.assertIn(f"| {size} | {people:,} | {memory:.0f} MiB |", guide.splitlines())

    def test_session(self):
        for path in ("base/src/lib.rt", "HOSTING.md"):
            with self.subTest(path=path):
                text = (REALM / "online" / path).read_text(encoding="utf8").lower()
                self.assertIn("transaction pooling", text)
                self.assertIn("time zone", text)

    def test_runtime(self):
        helper = controls.trial_faults()
        self.assertFalse(hasattr(helper, "files"))
        self.assertIn("controls.py runtime", helper.__doc__)
        changes = dict(controls.trial_edits())
        self.assertIn(helper.switch("stop") + " || (sent && workers.finished()", changes["app/src/lib.rt"])
