"""Keep the public build and the disposable fault tests in step with their callers."""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import controls
from steps import REALM, REFERENCE, ROOT, trials
from test_script import BASH, NEEDS_BASH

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
            "boss 40 renewed": "Boss round, 40 fighters who all sign up again",
            "boss 64 renewed": "Boss round, 64 fighters who all sign up again",
            "expedition 64": "Expedition, 64 members clearing room one",
            "merge 1": "Season merge, one character",
            "merge 2": "Season merge, two characters",
            "merge 3": "Season merge, three characters",
        }
        for name, label in cases.items():
            row, = (line for line in results.splitlines() if line.startswith(f"| {name} |"))
            waits = int(row.split("|")[3])
            self.assertIn(f"| {label} | {waits} | {waits * .020:.2f} s |", guide.splitlines())
        for phrase in ("same region", "9.5", "Alpha Wolf", "Ancient Spirit", "theme"):
            self.assertIn(phrase, guide)

    def test_machine_sizes(self):
        """The numbers are those of the published measurements, or the guide calls them provisional."""
        guide = (REALM / "online/HOSTING.md").read_text(encoding="utf8")
        sizes = [("Half a processor, 512 MB", "half", {"cpus": 0.5, "memoryMiB": 512}),
                 ("One processor, 2 GB", "one", {"cpus": 1, "memoryMiB": 2048})]
        runs = {name: [REFERENCE / f"measurements/people/{name}-{n}" for n in (1, 2)] for _, name, _ in sizes}
        if not all(run.is_dir() for pair in runs.values() for run in pair):
            self.assertIn("provisional", guide)
            self.skipTest("not measured yet")
        section = guide.split("### How big a machine\n")[1].split("\n## ")[0]
        rows = []
        for size, name, machine in sizes:
            people, plan, memory, postgresql = timings.bears(runs[name], "candidate")
            self.assertEqual(plan["lab"]["machine"], machine)
            self.assertEqual(plan["people"]["pauseMs"], 5000)
            # Other settings than the defaults stand beside the table.
            server = plan["servers"]["candidate"]
            self.assertFalse(server["arguments"])
            for setting, value in server["settings"].items():
                self.assertIn(f"`{setting}={value}`", section)
            rows.append(f"| {size} | {people:,} | {memory:.0f} MiB | {postgresql:.1f} times the server's |\n")
        self.assertIn("".join(rows), section)
        self.assertIn("clicked about every five seconds", " ".join(section.split()))
        self.assertNotIn("provisional", guide)

    @NEEDS_BASH
    def test_only_the_copy_is_checked(self):
        """The commands after a restore start the check only with settings that name the copy."""
        guide = (REALM / "online/HOSTING.md").read_text(encoding="utf8")
        command, = re.findall(r"^sed -E .*?^  docker run .*?$", guide, re.M | re.S)
        address = "DATABASE_URL=postgresql://realm:p%2Frealm@db.example.org:5432/realm"
        cases = {address: True, address + "?sslmode=verify-full&sslrootcert=/realm": True, address + "2": False,
                 address.replace("/realm", "/other"): False, address + "\n" + address: False,
                 "#" + address: False, 'DATABASE_URL="' + address.partition("=")[2] + '"': False}
        for settings, starts in cases.items():
            with self.subTest(settings=settings), TemporaryDirectory() as folder:
                (Path(folder) / "realm.env").write_text(f"PORT=4000\n{settings}\n", encoding="utf8", newline="\n")
                done = subprocess.run([BASH, "-c", 'docker() { echo "$*"; }\n' + command.replace("/etc/realm.env", "realm.env")],
                                      cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
                self.assertEqual((done.returncode == 0, done.stdout),
                                 (starts, "run --rm --env-file realm_copy.env realm-online check\n" if starts else ""), done.stderr)
                if starts:
                    copy = (Path(folder) / "realm_copy.env").read_text(encoding="utf8")
                    self.assertEqual(copy, "PORT=4000\n" + settings.replace(":5432/realm", ":5432/realm_copy") + "\n")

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
        # With the fault off the server must still wait for every sender, including browser push.
        path = "app/src/lib.rt"
        source = (REALM / "online" / path).read_text(encoding="utf8")
        shutdown, = [line for line in source.splitlines() if "if (sent &&" in line]
        switch = helper.switch("stop")
        forced = shutdown.replace("if (sent", "if " + switch + " || (sent")
        self.assertEqual([line for line in changes[path].splitlines() if switch in line], [forced])
