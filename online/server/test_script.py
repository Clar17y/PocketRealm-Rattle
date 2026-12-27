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

    def test_only_a_folder_of_its_own_is_emptied(self):
        work = self.box / "pocketrealm-verify"
        for folder in (self.box, work):
            for name in ("tree", "bin", "postgres", "cache"):
                (folder / name).mkdir(parents=True)
                (folder / name / "file").touch()
        done = self.run_script('SERVER_WORK=$1 workplace\nprintf %s "$box"')
        self.assertEqual(Path(done.stdout).name, work.name)
        self.assertEqual(sorted(p.name for p in self.box.iterdir()), ["bin", "cache", work.name, "postgres", "tree"])
        self.assertEqual([p.name for p in work.iterdir()], ["cache"])
        self.run_script("SERVER_WORK=$1/missing workplace", code=1)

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
        self.run_script(self.LAB + "answer=1 step_replay")
        self.assertEqual((self.box / "log").read_text().splitlines(),
                         ["admin 3 steps, 1 differences in 1 cases", '{"row": 1}',
                          "draining 3 steps, 1 differences in 1 cases", '{"row": 1}'])
        calls = (self.box / "calls").read_text().splitlines()
        self.assertEqual([call.split(" replay ")[1] for call in calls], ["admin", "draining"])
        self.assertEqual(["REFERENCE_DRAINING=1" in call for call in calls], [False, True])
        for call in calls:
            self.assertIn("--server-env RANKING_SECONDS=0 ", call)

    def test_a_broken_replay_ends_the_run(self):
        self.run_script(self.LAB + "answer=2 step_replay", code=2)
        self.assertEqual(len((self.box / "calls").read_text().splitlines()), 1)

    # The call that contains $broken fails. Tests write to stderr.
    SOURCES = '''python3() {
                     echo "$*" >> "$box/calls"
                     if [[ $* == *record.py* ]]; then echo record; else echo "says $*" >&2; fi
                     if [[ $* == */dev/stdin ]]; then [[ $(cat) == "model of HEAD:"* ]] || return 3; fi
                     [[ -z $broken || $* != *"$broken"* ]]
                 }
                 git() { echo "model of ${*: -1}"; [[ $broken != git ]]; }
              '''

    def test_the_sources_are_checked_without_a_build(self):
        self.run_script(self.SOURCES + "broken= step_sources")
        calls = (self.box / "calls").read_text().splitlines()
        self.assertEqual(calls, ["-B -m unittest discover -s realm/online/compare",
                                 "-B -m unittest discover -s realm/online/tools",
                                 "-B realm/online/tools/private.py --check",
                                 "-B realm/online/tools/rows.py --check --schema /dev/stdin",
                                 "-B online/server/record.py sources"])
        self.assertEqual((self.box / "log").read_text(), "record\n")
        for number, broken in enumerate(("online/compare", "online/tools", "private.py", "rows.py", "record.py"), 1):
            with self.subTest(broken=broken):
                (self.box / "calls").unlink()
                self.run_script(self.SOURCES + f"broken={broken}\nstep_sources", code=1)
                self.assertEqual((self.box / "calls").read_text().splitlines(), calls[:number])
                if broken != "record.py":
                    self.assertEqual((self.box / "log").read_text().splitlines(), ["says " + call for call in calls[:number]])
        (self.box / "calls").unlink()
        self.run_script(self.SOURCES + "broken=git\nstep_sources", code=1)
        self.assertFalse((self.box / "calls").exists())

    # A step whose log says what became of it, and a record only of a good log.
    STEP = '''out=$box checks=digest
              prepare() { :; }
              inside() { echo "the build of $says"; [[ $says != "no proof" ]]; }
              test() { :; }; cmp() { :; }; cp() { :; }
              step_trials() { echo "$says" >> "$log"; [[ $says != "no trial" ]]; }
              record() {
                  if [[ $1 != capture ]]; then return 0; fi
                  [[ $(< "$3") == good ]] && echo "$2 ${3##*/} $4"
              }
           '''

    def test_every_run_of_a_step_keeps_its_log(self):
        for says, code in (("no proof", 1), ("no trial", 1), ("no record", 1), ("good", 0), ("good", 0)):
            self.run_script(self.STEP + f"says='{says}'\nrun trials", code)
        files = {path.name: path.read_text().strip() for path in self.box.glob("trials-*")}
        self.assertEqual(files, {"trials-1.log": "the build of no proof", "trials-2.log": "no trial", "trials-3.log": "no record",
                                 "trials-4.log": "good", "trials-4.json": "trials trials-4.log digest",
                                 "trials-5.log": "good", "trials-5.json": "trials trials-5.log digest"})


if __name__ == "__main__":
    unittest.main()
