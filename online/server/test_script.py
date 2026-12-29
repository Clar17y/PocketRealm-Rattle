"""Run functions of scripts/verify-server.sh with stand-ins for the programs that they call."""
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from steps import ROOT, STEPS, WITH_POSTGRES, digest

BASH = shutil.which("bash")
PROGRAMS = ("online", "standstill", "discordbot", "botstandstill")
# The caller's own folder is never used. scripts/common.sh has fail, and Git Bash lacks flock.
START = """unset SERVER_WORK
source scripts/verify-server.sh
box=$1 tree=$1 log=$1/log
fail() { echo "$*" >&2; exit 1; }
type flock > /dev/null 2>&1 || flock() { :; }
"""


def names(folder):
    return sorted(path.name for path in folder.iterdir())


# A program of this name in the Windows folder starts a virtual machine.
NEEDS_BASH = unittest.skipUnless(BASH and "windows" not in BASH.lower(), "needs Bash")


class Sequence(unittest.TestCase):
    def test_default_run_and_database_steps_match_the_records(self):
        script = (ROOT / "scripts/verify-server.sh").read_text(encoding="utf8")
        defaults, = re.findall(r"then set -- (.+); fi", script)
        self.assertEqual(defaults.split(), [*STEPS, "records"])
        database, = re.findall(r"uses_postgres\(\).*?@\((.*?)\)", script)
        self.assertEqual(database.split("|"), list(WITH_POSTGRES))


@NEEDS_BASH
class Script(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.box = Path(folder.name)
        self.work = self.box / "pocketrealm-verify"

    def command(self, text):
        return [BASH, "-c", START + text, "test", self.box.as_posix()]

    def run_script(self, text, code=0):
        done = subprocess.run(self.command(text), cwd=ROOT,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, code, done.stderr)
        return done

    def refused(self, reason):
        self.assertIn(reason, self.run_script("SERVER_WORK=$1 workplace", code=1).stderr)

    def test_only_a_folder_of_its_own_is_emptied(self):
        parts = ["bin", "cache", "postgres", "tree"]

        def fill(folder):
            for name in parts:
                (folder / name).mkdir(parents=True)
                (folder / name / "file").touch()

        fill(self.box)
        fill(self.work)
        self.refused("made-by-verify-server")
        self.assertEqual(names(self.work), parts)
        shutil.rmtree(self.work)
        text = 'SERVER_WORK=$1 workplace\nprintf "%s, earlier results: %s" "${box##*/}" "$earlier"'
        self.assertEqual(self.run_script(text).stdout, f"{self.work.name}, earlier results: ")
        fill(self.work)
        self.assertEqual(self.run_script(text).stdout, f"{self.work.name}, earlier results: 1")
        self.assertEqual(names(self.work), ["cache", "made-by-verify-server"])
        self.assertEqual(names(self.box), sorted([*parts, self.work.name]))
        self.run_script("SERVER_WORK=$1/missing workplace", code=1)

    def test_only_a_temporary_folder_is_deleted_at_the_end(self):
        (self.box / "work.old").mkdir()
        self.run_script("out=$1\nSERVER_WORK=$1/work.old workplace\ncleanup")
        self.assertEqual(names(self.box / "work.old"), [self.work.name])
        # Even if Docker has ended.
        self.run_script('out=$1\nworkplace\ntouch "$box/file"\ncontainer=one\ndocker() { return 1; }\ncleanup')
        self.assertEqual(names(self.box), ["work.old"])

    def test_a_container_is_removed_even_if_docker_did_not_answer(self):
        # With the client and the context of the lab, which this stand-in for Python names.
        self.run_script("""python3() { printf '%s\\n' lab.exe --context "a b"; }
                           lab.exe() { printf '%s|' "$@" >> "$box/calls"; echo >> "$box/calls"; [[ $3 != create ]]; }
                           lab_client
                           trap cleanup EXIT
                           image=known prepare_trials""", code=1)
        create, remove = (self.box / "calls").read_text().splitlines()
        name = remove.removeprefix("--context|a b|rm|-v|")
        self.assertEqual(create, f"--context|a b|create|--pull=never|--network|none|--name|{name}known|")

    @unittest.skipIf(os.name == "nt", "needs links")
    def test_nothing_behind_a_link_is_changed(self):
        other = self.box / "other"
        (other / "tree").mkdir(parents=True)
        (other / "made-by-verify-server").touch()
        self.work.symlink_to(other)
        self.refused("is a link")
        self.assertEqual(names(other), ["made-by-verify-server", "tree"])
        self.work.unlink()
        self.run_script("SERVER_WORK=$1 workplace")
        (self.work / "tree").symlink_to(other)
        other.chmod(0o500)
        self.run_script("SERVER_WORK=$1 workplace")
        self.assertEqual(names(self.work), ["made-by-verify-server"])
        self.assertEqual((names(other), other.stat().st_mode & 0o777), (["made-by-verify-server", "tree"], 0o500))

    @unittest.skipUnless(shutil.which("flock"), "needs flock")
    def test_a_kept_folder_has_one_user(self):
        text = 'SERVER_WORK=$1 workplace\nmkdir "$box/tree"\necho ready\ncat\n:'
        with subprocess.Popen(self.command(text), cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as first:
            self.assertEqual(first.stdout.readline(), b"ready\n")
            for _ in range(2):
                self.refused("Another run is using")
                self.assertTrue((self.work / "tree").is_dir())
                # Its last program goes on without the script.
                first.kill()
                first.wait()
            first.stdin.close()
            first.stdout.read()
        self.run_script("SERVER_WORK=$1 workplace")
        self.assertFalse((self.work / "tree").exists())

    def test_only_the_proved_programs_run(self):
        run = self.box / "run"
        run.mkdir()
        for name in PROGRAMS:
            (run / name).write_text(name)
        proved = "\n".join(f"{digest(run / name)}  {name}" for name in PROGRAMS)
        for command in ("trial check.py", "replay admin", "step_bot"):
            text = f"""programs='{proved}'
                       docker() {{ :; }}
                       python3() {{ echo ran >> "$box/ran"; }}
                       {command}"""
            with self.subTest(command=command):
                self.run_script(text)
                (self.box / "ran").unlink()
                for name in PROGRAMS:
                    (run / name).write_text("of another build")
                    self.assertIn("were proved", self.run_script(text, code=1).stderr)
                    (run / name).unlink()
                    self.assertIn("were proved", self.run_script(text, code=1).stderr)
                    (run / name).write_text(name)
                self.assertFalse((self.box / "ran").exists())

    def test_build_compares_and_copies_every_program(self):
        build = '''inside() { :; }
                   record() { :; }
                   build'''
        (self.box / "run").mkdir()
        for name in PROGRAMS:
            source = self.box / "bazel-bin/realm/online" / ("app" if name in PROGRAMS[:2] else "bot") / name
            source.parent.mkdir(parents=True, exist_ok=True)
            if name == "discordbot":
                self.assertIn("discordbot", self.run_script(build, code=1).stderr)
            source.write_bytes(f"#!/bin/sh\n# {name}\n".encode())
            source.chmod(0o700)
            verdict = source.with_suffix(".verdict")
            verdict.write_text("different")
            self.run_script(build, code=1)
            verdict.write_bytes(source.read_bytes())
        self.run_script(build)
        self.assertEqual({p.name: p.read_text() for p in (self.box / "run").iterdir()},
                         {name: f"#!/bin/sh\n# {name}\n" for name in PROGRAMS})

    def test_missing_bot_is_reported_before_preparation(self):
        script = self.box / "scripts/verify-server.sh"
        script.parent.mkdir()
        shutil.copyfile(ROOT / "scripts/verify-server.sh", script)
        done = subprocess.run([BASH, script.as_posix(), "bot"], cwd=self.box, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(done.returncode, 2)
        for name in ("discordbot", "botstandstill"):
            self.assertIn(name, done.stderr)

    # Like docker exec -i, the stand-in for the lab reads all the input that it can get.
    LAB = '''check_programs() { :; }
             image=known
             postgres_image() { echo "${tag:-known}"; }
             docker() { echo "docker $*" >> "$box/calls"; return "${asleep:-0}"; }
             record() { printf 'admin\\ndraining\\n'; }
             python3() {
                 cat > /dev/null
                 echo "$*" >> "$box/calls"
                 echo "${*: -1} 3 steps, 1 differences in 1 cases" >&2
                 echo '{"row": 1}'
                 return "$answer"
             }
          '''

    def lab_calls(self):
        # Docker wakes up before the lab looks for its images.
        wake, *calls = (self.box / "calls").read_text().splitlines()
        self.assertEqual(wake, "docker run --rm --pull=never --network none known true")
        return calls

    def test_every_suite_is_replayed(self):
        # 1 says that there are differences. The record decides whether they are named.
        self.run_script(self.LAB + "answer=1 step_replay")
        self.assertEqual((self.box / "log").read_text().splitlines(),
                         ["admin 3 steps, 1 differences in 1 cases", '{"row": 1}',
                          "draining 3 steps, 1 differences in 1 cases", '{"row": 1}'])
        calls = self.lab_calls()
        self.assertEqual([call.split(" replay ")[1] for call in calls], ["admin", "draining"])
        self.assertEqual(["REFERENCE_DRAINING=1" in call for call in calls], [False, True])
        for call in calls:
            self.assertIn("--server-env RANKING_SECONDS=0 ", call)

    def test_services_are_scoped_to_their_suites(self):
        suites = ["pay-access", "outside", "push-races", "degraded", "discord-link", "walk-office-1"]
        self.run_script(self.LAB + "record() { printf '%s\\n' " + " ".join(suites) + "; }\nanswer=0 step_replay")
        calls = self.lab_calls()
        self.assertEqual([call.split(" replay ")[1] for call in calls], suites)
        for suite, call in zip(suites, calls):
            services = suite in {"pay-access", "push-races", "discord-link"}
            self.assertEqual("--services" in call, services)
            self.assertEqual("--server-env APP_URL=http://127.0.0.1:3002" in call, services)
            self.assertEqual("APP_URL=" in call, services)
            self.assertEqual("REFERENCE_DEGRADED=1" in call, suite == "degraded")

    def test_standalone_then_paired_bot(self):
        self.run_script(self.LAB + "uses_postgres bot\nanswer=0 step_bot")
        single, pair, tickets = self.lab_calls()
        bot = f"--bot {self.box.as_posix()}/run/botstandstill"
        self.assertIn(f"-m online.server.bot_replay --game game {bot} replay", single)
        self.assertNotIn("--server", single)
        self.assertIn("-m online.bot.pair", pair)
        self.assertIn(bot, pair)
        self.assertIn(f"--server {self.box.as_posix()}/run/standstill", pair)
        self.assertIn("--server-env APP_URL=http://127.0.0.1:3002", pair)
        self.assertIn("--server-env RANKING_SECONDS=0", pair)
        self.assertTrue(single.endswith(" replay") and pair.endswith(" replay"))
        self.assertTrue(tickets.endswith(f"-m online.reference.lab --game game --server {self.box.as_posix()}/run/online replay tickets"))
        self.assertEqual((self.box / "log").read_text().count('{"row": 1}'), 3)

    def test_failed_bot_comparison_stops_the_run(self):
        self.run_script(self.LAB + "answer=1 step_bot", code=1)
        self.assertEqual(len(self.lab_calls()), 1)
        self.assertIn("1 differences", (self.box / "log").read_text())
        (self.box / "calls").unlink()
        self.run_script(self.LAB + "answer=0 tag=changed step_bot", code=1)
        self.assertEqual(len(self.lab_calls()), 3)

    def test_bot_rechecks_the_pair(self):
        self.run_script(self.LAB + '''
            check_programs() { [[ ! -e "$box/calls" ]] || ! grep -q 'online.server.bot_replay' "$box/calls"; }
            answer=0 step_bot''', code=1)
        self.assertEqual(len(self.lab_calls()), 1)

    def test_no_suite_is_replayed_without_docker(self):
        self.run_script(self.LAB + "answer=0 asleep=125 step_replay", code=125)
        self.assertEqual(self.lab_calls(), [])

    def test_a_broken_replay_ends_the_run(self):
        self.run_script(self.LAB + "answer=2 step_replay", code=2)
        self.assertEqual(len(self.lab_calls()), 1)

    def test_a_replay_with_another_image_ends_the_run(self):
        self.assertIn("no longer has the image known", self.run_script(self.LAB + "answer=0 tag=other step_replay", code=1).stderr)
        self.assertEqual(len(self.lab_calls()), 1)

    # The call that contains $broken fails. Tests write to stderr.
    SOURCES = '''python3() {
                     if [[ $* == *PINNED_COMMIT* ]]; then echo pinned; return; fi
                     echo "$*" >> "$box/calls"
                     if [[ $* == *record.py* ]]; then echo record; else echo "says $*" >&2; fi
                     if [[ $* == */dev/stdin ]]; then [[ $(cat) == "model of pinned:"* ]] || return 3; fi
                     [[ -z $broken || $* != *"$broken"* ]]
                 }
                 git() { echo "model of ${*: -1}"; [[ $broken != git ]]; }
              '''

    def test_the_sources_are_checked_without_a_build(self):
        self.run_script(self.SOURCES + "broken= step_sources")
        calls = (self.box / "calls").read_text().splitlines()
        self.assertEqual(calls, ["-B -m unittest discover -s online/server",
                                 "-B -m unittest discover -s online/original_tests",
                                 "-B -m unittest discover -s realm/online/compare",
                                 "-B -m unittest discover -s realm/online/tools",
                                 "-B realm/online/tools/private.py --check",
                                 "-B realm/online/tools/rows.py --check --schema /dev/stdin",
                                 "-B online/server/record.py sources"])
        self.assertEqual((self.box / "log").read_text(), "record\n")
        for number, broken in enumerate(("-s online/server", "original_tests", "online/compare", "online/tools", "private.py", "rows.py", "record.py"), 1):
            with self.subTest(broken=broken):
                (self.box / "calls").unlink()
                self.run_script(self.SOURCES + f"broken='{broken}'\nstep_sources", code=1)
                self.assertEqual((self.box / "calls").read_text().splitlines(), calls[:number])
                if broken != "record.py":
                    self.assertEqual((self.box / "log").read_text().splitlines(), ["says " + call for call in calls[:number]])
        (self.box / "calls").unlink()
        self.run_script(self.SOURCES + "broken=git\nstep_sources", code=1)
        self.assertFalse((self.box / "calls").exists())

    def test_every_test_passes_before_a_report_is_published(self):
        head = '''out=$box
                  python3() { echo "$*" >> "$box/calls"; [[ -z $broken || $* != *"$broken"* ]]; }
               '''
        calls = ["-B -m unittest discover -s online/server", "-B -m unittest discover -s online/original_tests",
                 f"-B online/server/record.py publish {self.box.as_posix()}", "-B online/server/check.py"]
        for number, broken in enumerate(("", "-s online/server", "original_tests", "publish", "check.py")):
            with self.subTest(broken=broken):
                (self.box / "calls").unlink(missing_ok=True)
                self.run_script(head + f"broken='{broken}'\nstep_records", code=1 if broken else 0)
                self.assertEqual((self.box / "calls").read_text().splitlines(), calls[:number or 4])

    # A step whose log says what became of it, and a record only of a good log.
    STEP = '''out=$box checks=digest image=known
              prepare() { :; }
              inside() { echo "the build of $says"; [[ $says != "no proof" ]]; }
              test() { :; }; cmp() { :; }; cp() { :; }
              step_trials() { echo "$says" >> "$log"; [[ $says != "no trial" ]]; }
              record() {
                  case $1 in
                  programs) echo both ;;
                  capture) [[ $(< "$3") == $'image known\\nboth\\ngood' ]] && echo "$2 ${3##*/} $4" ;;
                  esac
              }
           '''

    def test_every_run_of_a_step_keeps_its_log(self):
        for says, code in (("no proof", 1), ("no trial", 1), ("no record", 1), ("good", 0), ("good", 0)):
            self.run_script(self.STEP + f"says='{says}'\nrun trials", code)
        files = {path.name: path.read_text().strip() for path in self.box.glob("trials-*")}
        head = "image known\nboth\n"
        self.assertEqual(files, {"trials-1.log": "the build of no proof", "trials-2.log": head + "no trial",
                                 "trials-3.log": head + "no record",
                                 "trials-4.log": head + "good", "trials-4.json": "trials trials-4.log digest",
                                 "trials-5.log": head + "good", "trials-5.json": "trials trials-5.log digest"})

    def test_a_refused_start_is_no_run(self):
        self.run_script(self.STEP + "prepare() { return 1; }\nsays=good\nrun trials", code=1)
        self.assertEqual(names(self.box), [])

    def test_two_runs_never_share_a_log(self):
        # Another run takes the number between the search for a free one and the first write.
        other = """set -T
                   trap '[[ $BASH_COMMAND != log=* ]] || echo other > "$out/trials-1.log"' DEBUG
                """
        self.run_script(self.STEP + other + "says=good\nrun trials", code=1)
        self.assertEqual({path.name: path.read_text() for path in self.box.iterdir()}, {"trials-1.log": "other\n"})

    @unittest.skipIf(os.name == "nt", "needs links")
    def test_a_full_disk_leaves_no_record(self):
        (self.box / "trials-1.part").symlink_to("/dev/full")
        self.run_script(self.STEP + "says=good\nrun trials", code=1)
        self.assertTrue((self.box / "trials-1.log").read_text().endswith("good\n"))
        self.assertFalse((self.box / "trials-1.json").exists())


if __name__ == "__main__":
    unittest.main()
