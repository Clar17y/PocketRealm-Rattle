"""Do the tables and the text of README.md fit the runs?

    python -B -m unittest online.speed.test_tables
"""
import re
import unittest
from unittest import mock

from online.reference import timings
from online.speed import lab, tables

TEXT = tables.README.read_text(encoding="utf-8")
SECTIONS = dict(re.findall(r"^#+ (.+?)\n(.*?)(?=^#+ |\Z)", TEXT, re.M | re.S))
OWN = [name for name, (_, server) in tables.SERVERS.items() if server == "original"]


def above(name):
    """Both trials of the first crowd that was too large for a server, on each machine where one was."""
    for size in tables.SIZES:
        _, people = tables.bears(size, name)
        if people:
            yield from tables.trials(tables.crowds(size, name), people)


def cpu(trial, *programs):
    return sum(trial["use"][program]["cpuMs"] for program in programs if trial["use"][program])


class Page(unittest.TestCase):
    def test_the_tables_fit_the_runs(self):
        self.assertEqual(tables.page(), TEXT, "repeat python -B -m online.speed.tables --write")

    def test_a_wrong_number_is_noticed(self):
        with mock.patch.object(tables, "page", return_value=TEXT.replace("| 1,200 |", "| 1,300 |", 1)), self.assertRaises(SystemExit):
            tables.main(["--check"])

    def test_every_run_used_the_named_program(self):
        plans = {folder.name: timings.read_plan(folder)["servers"] for folder in (tables.HERE / "runs").iterdir()}
        programs = {plan["candidate"]["sha256"] for plan in plans.values() if "candidate" in plan}
        self.assertEqual(programs, set(re.findall(r"\b[0-9a-f]{64}\b", TEXT)))
        for before, commit in ((False, "760b0c8f"), (True, "bd047778")):
            images = {image for name, plan in plans.items() if ("-before-" in name) == before for image in plan["original"]["image"].items()}
            self.assertEqual([name for name, _ in images], [f"pocketrealm-hosted:{commit}"])
            self.assertIn(f"`{commit}`", SECTIONS["How fast are today's servers?"])

    def test_the_list_of_runs_is_complete(self):
        machines = {"`--cpus 0.5 --memory 512`": {"cpus": 0.5, "memoryMiB": 512}, "`--cpus 1 --memory 2048`": {"cpus": 1, "memoryMiB": 2048},
                    "the whole machine": {}}
        listed, machine = {}, None
        for folders, servers, where, steps in re.findall(r"^\| (`.+?) \| (.+?) \| (.+?) \| (.+?) \|$", SECTIONS["Repeat it"], re.M):
            machine = machine if where == "the same" else machines[where]
            numbers = [int(number.replace(",", "")) for number in re.findall(r"\d[\d,]*(?=,| |`|$)", steps.split("`, with")[0])]
            for folder in re.findall("`(.+?)`", folders):
                listed[folder] = machine, numbers
        found = {}
        for folder in (tables.HERE / "runs").iterdir():
            plan = timings.read_plan(folder)
            found[re.sub("-(1|2|disk|memory)$", "", folder.name)] = plan["lab"]["machine"], [step["size"] for step in plan["steps"]]
        self.assertEqual(listed, found)


class Claims(unittest.TestCase):
    def test_the_original_of_the_first_measurement(self):
        told = re.search(r"the original bore ([\d, and\n]+) people", TEXT)[1]
        first = [timings.bears([timings.ROOT / "people" / f"{size}-{run}" for run in (1, 2)], "original")[0] for size in tables.SIZES]
        self.assertEqual([int(number.replace(",", "")) for number in re.findall(r"\d[\d,]*\d", told)], first)

    def test_one_step_too_many(self):
        for name in OWN:
            for trial in above(name):
                self.assertTrue(0.4 < trial["successes"] / trial["requests"] < 0.55, "about half")
                failed = trial["requests"] - trial["successes"]
                told = sum(trial["statuses"].get(code, 0) for code in ("TimeoutError", "unsent", "500:INTERNAL_ERROR"))
                self.assertGreater(told / failed, 0.95)
        for trial in above("Rattle"):
            self.assertGreater(trial["successes"] / trial["requests"], 0.98, "nearly all")
            others = {status: count for status, count in trial["statuses"].items() if status != "200"}
            self.assertLessEqual(set(others), {"503:BUSY", "unsent"})
            self.assertTrue(not others or others.get("503:BUSY", 0) > others.get("unsent", 0), "it refused most of the others")

    def test_what_the_same_crowd_costs(self):
        for size in tables.SIZES:
            used = {name: tables.trials(tables.crowds(size, name), tables.common(size)) for name in tables.SERVERS}
            for other in OWN:
                for theirs, ours in zip(used[other], used["Rattle"]):
                    self.assertLess(cpu(ours, "server", "redis"), cpu(theirs, "server", "redis"))
                    self.assertLess(cpu(ours, "server", "redis", "postgresql"), cpu(theirs, "server", "redis", "postgresql"))
                    self.assertLess(ours["use"]["server"]["memoryMiB"], theirs["use"]["server"]["memoryMiB"])
            for theirs, ours in zip(used["PocketRealm"], used["Rattle"]):
                self.assertGreater(cpu(ours, "postgresql"), cpu(theirs, "postgresql"))

    def test_the_shared_world(self):
        reports = tables.runs("half-shared")[0]["candidate"]
        best, _ = timings.highest(reports)
        larger = min(n for n, _ in reports if n > best)
        self.assertEqual((best, larger), (tables.bears("half", "Rattle")[0], 1400))
        told = re.search(r"took up to ([\d,]+) and ([\d,]+) ms, where\nit had been (\d+) and (\d+) ms alone", TEXT).groups()
        took = [round(trial["p95Ms"]) for found in (reports, tables.crowds("half", "Rattle")) for trial in tables.trials(found, larger)]
        self.assertEqual([int(number.replace(",", "")) for number in told], took)
        self.assertTrue(all(trial["use"]["redis"] for trial in tables.trials(reports, best)), "it used Redis")
        self.assertFalse(any(trial["use"]["redis"] for trial in tables.trials(tables.crowds("half", "Rattle"), best)))

    def test_work_without_pauses(self):
        for storage in ("disk", "memory"):
            done = tables.hurry(storage)
            for players in done["Rattle"]:
                rates = {name: reports[players]["combined"]["successesPerSec"] for name, reports in done.items()}
                self.assertEqual(max(rates, key=rates.get), "Rattle")
            failed = {name for name, reports in done.items() for report in reports.values()
                      if report["combined"]["successes"] < report["combined"]["requests"]}
            self.assertEqual(failed, {"PocketRealm before"})
            for name in OWN:
                theirs, ours = (done[server][1000]["combined"] for server in (name, "Rattle"))
                self.assertLess(3 * theirs["p50Ms"], ours["p50Ms"], "half of the answers came much sooner")
                self.assertGreater(theirs["p95Ms"], 2 * ours["p95Ms"], "the longest took much longer")

    def test_explorations(self):
        text = " ".join(SECTIONS["Where PocketRealm's server is quicker"].split())
        told = re.search(r"took up to (\d+) ms on PocketRealm's server and (\d+) ms on the Rattle server. Before, .+? needed (\d+) ms", text)
        took = {name: round(reports[100]["routes"]["POST /api/v1/exploration/start"]) for name, reports in tables.hurry("disk").items()}
        self.assertEqual([*map(int, told.groups())], [took["PocketRealm"], took["Rattle"], took["PocketRealm before"]])
        told = re.search(r"For ([\d,]+) people on one processor, 95% of the explorations took up to (\d+) ms on PocketRealm's server and (\d+) ms on "
                         r"the Rattle server. ([\d,]+) people on half a processor are .+? Half of their explorations took up to (\d+) ms there and "
                         r"(\d+) ms on the Rattle server, but 95% of them up to (\d+) ms there and (\d+) ms on the Rattle server", text).groups()
        roomy, *few, close, half, more, slow, fast = (int(number.replace(",", "")) for number in told)

        def paused(size, people, key):
            return [round(max(trial["byRoute"]["POST /api/v1/exploration/start"][key] for trial in tables.trials(tables.crowds(size, name), people)))
                    for name in ("PocketRealm", "Rattle")]

        self.assertEqual([few, [half, more], [slow, fast]],
                         [paused("one", roomy, "p95Ms"), paused("half", close, "p50Ms"), paused("half", close, "p95Ms")])
        self.assertLess(few[0], few[1], "quicker on PocketRealm's server")
        self.assertLess(roomy, tables.bears("one", "PocketRealm")[0])
        self.assertEqual(close, tables.common("half"))
        counted = (tables.HERE.parents[1] / "realm/online/trial/STATEMENTS.md").read_text(encoding="utf-8")
        sent, waits = re.search(r"^\| explore \| (\d+) \| (\d+) ", counted, re.M).groups()
        self.assertEqual(waits, "4")
        self.assertEqual(re.search(r"It sends \[(\d+)\]\S+ and waits (\w+) times", text).groups(), (sent, "four"))


class Laboratory(unittest.TestCase):
    def test_it_adds_the_table_of_the_shared_numbers(self):
        """The database gets the table, and the container a storage.mjs that expects it and empties it with the others."""
        usual, sent = lab.lab.copy_code, []

        def run(argv):
            lab.lab.copy_code(("docker",), "node", recordings=True)
            return lab.lab.schema.validation()

        with mock.patch.object(lab.lab, "main", run), mock.patch.object(lab.lab, "copy_code") as copied, \
                mock.patch.object(lab.lab.schema, "validation", return_value=b"SELECT 1;"), \
                mock.patch.object(lab, "_run", lambda *command, data, timeout: sent.append(data)):
            sql = lab.main([])
            copied.assert_called_once_with(("docker",), "node", True)
        self.assertTrue(sql.startswith(b"SELECT 1;\n") and b'CREATE TABLE "game_numbers"' in sql)
        self.assertIn(b"assert.equal(tables.length, 88, ", sent[0])
        self.assertIn(b"const names = tables.map(", sent[0])
        self.assertIs(lab.lab.copy_code, usual)


if __name__ == "__main__":
    unittest.main()
