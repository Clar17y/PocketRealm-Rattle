"""Run functions of scripts/verify-server.sh with stand-ins for the programs that they call."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from steps import ROOT

BASH = shutil.which("bash")


# A program of this name in the Windows folder starts a virtual machine.
@unittest.skipUnless(BASH and "windows" not in BASH.lower(), "needs Bash")
class Script(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.box = Path(folder.name)

    def run_script(self, text, code=0):
        start = 'source scripts/verify-server.sh\nbox=$1 tree=$1 log=$1/log\n'
        done = subprocess.run([BASH, "-c", start + text, "test", self.box.as_posix()], cwd=ROOT,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, code, done.stderr)
        return done

    # Like docker exec -i, the stand-in for the lab reads all the input that it can get.
    LAB = '''record() { printf 'admin\\ndraining\\n'; }
             python3() {
                 cat > /dev/null
                 echo "$*" >> "$box/calls"
                 echo "${*: -1} 3 steps, 1 differences in 1 cases" >&2
                 echo '{"row": 1}'
                 return "$answer"
             }
          '''

    def test_every_suite_is_replayed(self):
        # 1 says that there are differences. The record decides whether they are named.
        self.run_script(self.LAB + "answer=1 replays")
        self.assertEqual((self.box / "log").read_text().splitlines(),
                         ["admin 3 steps, 1 differences in 1 cases", '{"row": 1}',
                          "draining 3 steps, 1 differences in 1 cases", '{"row": 1}'])
        calls = (self.box / "calls").read_text().splitlines()
        self.assertEqual([call.split(" replay ")[1] for call in calls], ["admin", "draining"])
        self.assertEqual(["REFERENCE_DRAINING=1" in call for call in calls], [False, True])
        for call in calls:
            self.assertIn("--server-env RANKING_SECONDS=0 ", call)

    def test_a_broken_replay_ends_the_run(self):
        self.run_script(self.LAB + "answer=2 replays", code=2)
        self.assertEqual(len((self.box / "calls").read_text().splitlines()), 1)

    # The call that contains $broken fails.
    SOURCES = '''python3() {
                     echo "$*" >> "$box/calls"
                     [[ -z $broken || $* != *"$broken"* ]]
                 }
              '''

    def test_the_sources_are_checked_without_a_build(self):
        self.run_script(self.SOURCES + "broken= sources")
        calls = (self.box / "calls").read_text().splitlines()
        self.assertEqual(calls, ["-B -m unittest discover -s realm/online/compare",
                                 "-B -m unittest discover -s realm/online/tools",
                                 "-B realm/online/tools/private.py --check",
                                 "-B realm/online/tools/rows.py --check --schema game/packages/database/prisma/schema.prisma"])
        for number, broken in enumerate(("online/compare", "online/tools", "private.py", "rows.py"), 1):
            with self.subTest(broken=broken):
                (self.box / "calls").unlink()
                self.run_script(self.SOURCES + f"broken={broken}\nsources", code=1)
                self.assertEqual((self.box / "calls").read_text().splitlines(), calls[:number])


if __name__ == "__main__":
    unittest.main()
