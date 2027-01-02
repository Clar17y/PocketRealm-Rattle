"""Regression tests use short invented logs and the real exception inventory."""
import ast
from contextlib import redirect_stdout
import gzip
import io
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback
import unittest
from unittest.mock import Mock, patch

import check
import controls
import exercise
import record
import steps
from steps import REALM, RECOVERY, RESULTS, STEPS, WITH_POSTGRES, digest, expected, named, read, stated, trial_cases, trials


def storm_log(players=40, seed=51):
    return ["lost COMMIT probes 2",
            *(f"audit {n} kills 3 waves 22 requests 0 faults" for n in (0, 0, 1, 2, 2)),
            f"seed {seed} players {players} requests 22 max 1.5 events {{}} SIGKILL 2 abandoned 4 faults 0"]


IMAGE = "sha256:" + "c"*64
PROGRAMS = {"online": "a"*64, "standstill": "b"*64, "discordbot": "d"*64, "botstandstill": "e"*64}


CORE = {
    "strangers": ["  while one player waited, 50 actions of another took at most 106 ms, a read 5 ms"],
    "lost": [f"  cut {cut} the COMMIT: one action, one receipt, 75 ms" for cut in ("before", "after", "late")],
    "killed": ["  killed inside the COMMIT: undone, done again, 1900 ms"],
    "gone": ["  away for 1.5 s: found the receipt after 1910 ms",
             "  away for good: the answer after 15 s is that the result is unknown",
             "  ready again 101 ms after it came back"],
    "outage": ["  22 connections ended, 1290 of 1291 actions saved and all counted right"],
    "circle": ["  server retried a deadlock after 1130 ms"],
}


BOOTSTRAP = [
    "game-bootstrap status, 15 projections and 87 public tables match",
    "premium-status-before status, 1 projections and 87 public tables match",
    "premium-status-after status, 1 projections and 87 public tables match",
    "Bootstrap filters by zone and returns the complete recorded event",
    "Bootstrap clears a stale encounter site and writes nothing else",
    "Bootstrap keeps equipped stash and overflow, 200 visible items and 9 wild zones in order",
]


def trial_log():
    cases = trial_cases()
    counts = {label: "| " + " | ".join(map(str, [label, *row])) + " |" for label, row in stated().items()}
    log = []
    for cmd in trials():
        script = cmd.split()[0]
        log.append("BEGIN " + cmd)
        log.extend(RECOVERY.get(cmd, []))
        if script == "jobs.py":
            log.append("ok expired and live fight sessions, loot, attempts, cooldowns and latency retention")
        elif script == "outside_fields.py":
            log.append("106 recorded field refusals, 0 different")
        elif script in cases and script != "statements.py":
            for name in cases[script]:
                if script == "check.py":
                    log.extend(CORE.get(name, []))
                if script == "rounds.py":
                    log.append("trial " + name)
                log.append(f"ok {name} (1.0 s)")
        elif script == "bootstrap.py":
            log.extend(BOOTSTRAP)
        elif script == "statements.py":
            log.extend(counts[name] for name in cases[script])
        elif script == "near.py":
            log.extend(row for label, row in counts.items() if label == "boss 40" or label not in cases["statements.py"])
        elif script == "awards_scale.py":
            size, mode = cmd.split()[2:]
            if cmd.endswith(" end"):
                log.extend(["end 0 remaining 3 seconds 0.2", "end 1 remaining 0 seconds 1.2"])
            else:
                log.extend([size + " characters", "public-summary 64.2 ms"])
                if size == "1000":
                    log.extend(["public-summary 61.4 ms", "8 ranking reads, one worker waiting, ordinary action alone / busy ms 1.4 2.3"])
                if mode == "weekly":
                    log.extend(["weekly job 123 1.2 s", "weekly job 456 3.4 s"])
        elif cmd == "office.py ./online integration":
            log.append("startup objects [['t', 't', 't']] delayed merge 200 "
                       "{'merged': 0, 'errors': ['1 characters remaining']} seconds 6.5")
        elif cmd == "office.py ./online winners":
            log.append("3000 winners, only new peaks unlock, statements 24 seconds 2.4")
        elif cmd == "office.py ./online":
            log.extend(["large portion 30 remaining 970 seconds 0.2", "large portion 970 remaining 0 seconds 1.2"])
        elif cmd == "office.py ./online repairs":
            log.extend(["free characters merged 10 remaining 40 seconds 0.25",
                        "free characters merged 40 remaining 0 seconds 1.75",
                        "3000 blocked before 50 free, 6500 expeditions, 5000 logs beside 10000 sites, seconds 2.0",
                        "all blocked, expedition lock observed, statements 14"])
        elif script == "storm.py":
            log.extend(storm_log(40, 51) if "players=40" in cmd else storm_log(200, 202))
        elif script == "measure.py":
            kind = "read" if " read " in cmd else "write"
            log.append(json.dumps(dict(workers=8, clients=10, kind=kind, seconds=2, p50=1, p95=3, p99=4, max=5, requests=7, statuses={"200": 7})))
        log.append("PASS " + cmd)
    return "\n".join(log)


class Records(unittest.TestCase):
    def setUp(self):
        self.base = read(RESULTS / "baseline.json")

    def replay_fixture(self):
        self.groups = [g for g in expected() if g["suite"] == "outside"]
        self.lines = ["outside 40 steps, 6 differences in 2 cases", "draining 3 steps, 0 differences in 0 cases"]
        for group in self.groups:
            for field in group["fields"]:
                row = dict(field, suite="outside", case=group["step"], path="/" + group["step"] + field["path"])
                self.lines.append(json.dumps(row))
        self.suites = {key: self.base["suites"][key] for key in ("outside", "draining")}

    def test_changed_number(self):
        text = check.render(self.base, {})
        check.check_report(text, self.base, {})
        with self.assertRaisesRegex(ValueError, "report differs"):
            n = len(self.base["suites"])
            check.check_report(text.replace(f"{n} suites", f"{n - 1} suites"), self.base, {})

    def test_a_draft_has_no_unfilled_results(self):
        self.assertEqual(check.pending("a\n\n@@B@@ c\n\nd @@E@@\n\nf\n\n@@G@@\n"), "a\n\n{0}\n\nf\n\n{0}".format(check.PENDING))
        draft = check.render(self.base, {})
        self.assertNotIn("@@", draft)
        self.assertIn(f"\n\n{check.PENDING}\n\nThe logs must contain", draft)
        self.assertNotIn("writes succeeded", draft)

    def test_draft_checks_links_in_pending_paragraphs(self):
        with TemporaryDirectory() as folder, patch.object(check, "HERE", Path(folder)):
            template = check.HERE / "REPORT.in.md"
            template.write_text("See [results](missing.md) for @@WRITES@@ writes.", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "missing link missing[.]md"):
                check.check_report(check.PENDING, self.base, {})
            (check.HERE / "missing.md").touch()
            check.check_report(check.PENDING, self.base, {})

    def test_the_link_says_whether_the_report_is_a_draft(self):
        text = f"# Name\n\n{check.LINK} replaces it.\n"
        draft = check.labelled(text, True)
        self.assertEqual(draft, f"# Name\n\n{check.LINK}{check.DRAFT} replaces it.\n")
        self.assertEqual((check.labelled(draft, True), check.labelled(draft, False)), (draft, text))
        with self.assertRaises(ValueError):
            check.labelled("# Name\n", True)

    def test_the_table_keeps_a_remark_on_its_own_step(self):
        locked = [row.split(" | ") for row in check.table(expected()).splitlines() if "The original ran out of retries." in row]
        self.assertEqual(len(locked), 5)
        alone = {steps: reason for _, steps, reason in locked if "," not in steps}
        self.assertIn("names what the defender wears.", alone["`pvp-challenge-a-vs-b-retry-2`"])
        self.assertIn("in reversed deletion order in this run.", alone["`crafting-forge-upgrade-no-turns-retry-3`"])
        self.assertIn("names the monster without its role.", alone["`travel-wild-travel`"])
        self.assertIn("The bonus follows the rule in GEAR.md.", alone["`crafting-forge-reroll-no-turns-retry-3`"])

    def test_the_counts_of_the_earlier_run_name_what_came_out_in_the_other_order(self):
        suites = {"casino": dict(fields=16, changed=1, other_order=["simultaneous bets", "stored bets"]),
                  "guild": dict(fields=55, changed=4)}
        self.assertEqual(check.seen(suites),
                         "71 at 5, with `casino` (simultaneous bets, stored bets) in the other order")
        del suites["casino"]["other_order"]
        self.assertEqual(check.seen(suites), "71 at 5")

    def test_a_release_counts_every_run(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)

            def run(number, text, passed=True, step="prove"):
                (out / f"{step}-{number}.log").write_text(text)
                if passed:
                    (out / f"{step}-{number}.json").touch()

            def fails():
                with self.assertRaisesRegex(ValueError, "last run of prove"):
                    record.runs_of("prove", out)

            fails()
            run(1, "broken", passed=False)
            run(1, "of another step", step="faults")
            fails()
            run(2, "good")
            self.assertEqual([log.name for log in record.runs_of("prove", out)], ["prove-1.log", "prove-2.log"])
            run(3, "broken again", passed=False)
            fails()
            for number in range(4, 12):
                run(number, "good")
            self.assertEqual(len(record.runs_of("prove", out)), 11)
            (out / "prove-1.log").unlink()
            fails()

    def test_the_earlier_run_names_its_commit_and_logs(self):
        with TemporaryDirectory() as temp, patch.object(record, "replay", lambda *_: {}):
            desk = Path(temp)
            full, out, storm = (desk / name for name in ("full-1.txt", "out-1.txt", "storm.txt"))
            for path in (full, out):
                path.write_text(path.name)
            storm.write_text("\n".join(["seed 51 players 40 requests 22 max 1.5 events {} SIGKILL 2 abandoned 20 faults 0",
                                        *(f"caught {name} 1" for name in self.base["plan"]["storm.py"])]))
            seen = record.observe(record.dated([f"one={full}", f"one={storm}"]))
            self.assertEqual((seen["commit"], seen["logs"]), ("one", {path.name: digest(path) for path in (full, out, storm)}))
            with self.assertRaisesRegex(ValueError, "of several commits"):
                record.observe(record.dated([f"one={full}", f"two={storm}"]))
            (desk / "again").mkdir()
            again = (desk / "again" / storm.name)
            again.write_text("another run")
            with self.assertRaisesRegex(ValueError, "two logs are named storm.txt"):
                record.observe(record.dated([f"two={storm}", f"two={again}"]))
            sample = record.storm_sample("two", storm)
            self.assertEqual((sample["commit"], sample["log"]), ("two", digest(storm)))
        observed = read(RESULTS / "observations.json")
        check.check_observations(observed)
        self.assertEqual(len(observed["suites"]), 71)
        suites = observed["suites"].copy()
        name, totals = suites.popitem()
        for changed in (dict(observed, suites=suites), dict(observed, differences="0"*64),
                        dict(observed, suites={**suites, name: dict(totals, steps=0)})):
            with self.assertRaisesRegex(ValueError, "historical observations"):
                check.check_observations(changed)
        for logs in ({}, {"full-1.txt": "unknown"}):
            with self.subTest(logs=logs), self.assertRaisesRegex(ValueError, "historical"):
                check.check_observations(dict(observed, logs=logs))

    def test_both_storm_runs_are_of_one_commit(self):
        def mixed(path):
            data = read(path)
            if path.name == "storm-sample.json":
                data[1]["commit"] = "another"
            return data

        self.assertEqual(record.baseline(), self.base)
        with patch.object(record, "read", mixed), self.assertRaisesRegex(ValueError, "busy expedition sample"):
            record.baseline()

    def test_nothing_is_published_without_a_report(self):
        # A folder without the results of a release, which no draft may replace.
        with TemporaryDirectory() as empty, patch.object(record, "RESULTS", Path(empty)), \
                patch.object(record, "baseline", return_value=self.base), \
                patch.object(check, "render", side_effect=ValueError("no report")), \
                patch.object(Path, "write_text") as write, self.assertRaisesRegex(ValueError, "no report"):
            record.publish(None)
        write.assert_not_called()

    def test_an_earlier_run_cannot_stand_for_the_new_suites(self):
        observed = read(RESULTS / "observations.json")
        earlier = dict(observed, suites={k: v for k, v in observed["suites"].items() if k in {"guild", "casino"}})
        with patch.object(check, "read", lambda p: earlier if p.name == "observations.json" else read(p)):
            draft = check.render(self.base, {})
            self.assertIn("[earlier run](results/observations.json) of 2 suites on", draft)
        with TemporaryDirectory() as folder, patch.object(record, "RESULTS", Path(folder)), \
                patch.object(record, "baseline", return_value=self.base), patch.object(Path, "write_text") as write:
            with patch.object(record, "read", return_value=earlier), self.assertRaisesRegex(ValueError, "historical observations"):
                record.publish(None)
            write.assert_not_called()

    def test_every_recording_is_required(self):
        with patch("steps.ARCHIVES") as archives:
            archives.glob.return_value = [p for p in record.ARCHIVES.glob("*.json.gz") if p.name != "ranks.json.gz"]
            with self.assertRaisesRegex(ValueError, "ranks"):
                record.catalogue(expected())

    def test_installed_files_texts_and_speed_are_no_inputs(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("realm/online/hosting/online", "realm/online/hosting/ca-certificates.crt",
                         "realm/online/hosting/notices.txt", "realm/online/HOSTING.md",
                         "realm/online/hosting/Dockerfile", "lab/measurements/1.json", "lab/bench.mjs"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).touch()
            with patch.multiple(steps, ROOT=root, REALM=root / "realm", REFERENCE=root / "lab", HERE=root / "here",
                                fingerprint=lambda files: [name for name, _ in files]):
                names = steps.inputs()
        self.assertEqual([name for name in names if name.startswith(("realm/", "lab/"))],
                         ["realm/online/hosting/Dockerfile", "lab/bench.mjs"])

    def test_a_log_begins_with_what_ran(self):
        self.replay_fixture()
        head = [f"image {IMAGE}", *(f"{value}  {name}" for name, value in PROGRAMS.items())]
        with TemporaryDirectory() as temp, patch.multiple(record, inputs=lambda: "now", expected=lambda: self.groups,
                                                          catalogue=lambda _: self.suites, later_catalogue=lambda _: {}):
            log = Path(temp) / "replay-1.log"

            def capture(lines):
                log.write_text("\n".join([*lines, *self.lines]))
                return record.capture("replay", log, "now")

            entry = capture(head)
            self.assertEqual((entry["image"], entry["programs"], set(entry["result"])), (IMAGE, PROGRAMS, set(self.suites)))
            for lines in ([], head[1:], head[:2], head[:3], head[:-1], head[::-1], ["image postgres:16-alpine", *head[1:]]):
                with self.subTest(lines=lines), self.assertRaisesRegex(ValueError, "does not begin"):
                    capture(lines)

    def test_missing_suite(self):
        self.replay_fixture()
        self.assertEqual(len(record.replay(self.lines, self.groups, self.suites)), 2)
        with self.assertRaisesRegex(ValueError, "missing suite"):
            record.replay(self.lines[:1] + self.lines[2:], self.groups, self.suites)
        with self.assertRaisesRegex(ValueError, "wrong step count"):
            record.replay([self.lines[0].replace("40 steps", "39 steps"), *self.lines[1:]], self.groups, self.suites)

    def test_extra_difference(self):
        self.replay_fixture()
        self.lines[0] = self.lines[0].replace("6 differences", "7 differences")
        self.lines.append(json.dumps(dict(suite="outside", case="link", path="/link/responses/0/json/new", expected=0, actual=1)))
        with self.assertRaisesRegex(ValueError, "unnamed"):
            record.replay(self.lines, self.groups, self.suites)

    def test_replaced_and_repeated(self):
        self.replay_fixture()
        for entry in (json.dumps(dict(named.decode(self.lines[2]), actual=409)), self.lines[3]):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, "exceptions changed"):
                record.replay([*self.lines[:2], entry, *self.lines[3:]], self.groups, self.suites)

    def test_season_tie_is_one_decision_for_both_rows_and_the_reply(self):
        groups = [g for g in expected() if g["suite"] == "seasons"]
        rows = [dict(f, suite="seasons", case=g["step"], path=f"/{g['step']}{f['path']}") for g in groups for f in g["fields"]]
        self.assertEqual(len(rows), 51)

        def run():
            lines = ["seasons 39 steps, 51 differences in 2 cases", *map(json.dumps, rows)]
            return record.replay(lines, groups, {"seasons": self.base["suites"]["seasons"]})["seasons"]

        self.assertNotIn("other_order", run())
        for row in rows:
            row["actual"] = 3 - row["actual"]
        self.assertEqual(run()["other_order"], ["season tie"])
        for index in (0, 17, 34):
            old = rows[index]
            for edit in ({"actual": 3 - old["actual"]}, {"actual": 0}, {"expected": 0}):
                rows[index] = dict(old, **edit)
                with self.assertRaisesRegex(ValueError, "exceptions changed"):
                    run()
            rows[index] = old
        rows[0]["primaryKey"] = rows[17]["primaryKey"]
        with self.assertRaisesRegex(ValueError, "exceptions changed"):
            run()

    def test_a_race_in_the_other_order_has_its_own_counts(self):
        groups = [g for g in expected() if g["suite"] == "casino"]
        for orders, fields, changed in ((("fields", "fields"), 31, 2), (("other", "fields"), 22, 2),
                                        (("fields", "other"), 25, 1), (("other", "other"), 16, 1)):
            rows = [dict(f, suite="casino", case=g["step"], path=f"/{g['step']}{f['path']}")
                    for g, order in zip(groups, orders) for f in g[order]]
            lines = [f"casino 32 steps, {fields} differences in {changed} cases", *map(json.dumps, rows)]
            seen = record.replay(lines, groups, {"casino": self.base["suites"]["casino"]})
            with self.subTest(orders=orders):
                self.assertEqual(seen["casino"], check.totals_for(self.base, seen)["casino"])
        self.assertNotEqual(seen["casino"], check.totals_for(self.base)["casino"])
        # In the recorded order the grant to a guild and its upgrade change nothing, so the step only counts in the other one.
        plain = check.totals_for(self.base)["guild"]
        self.assertEqual((plain["fields"], plain["changed"]), (55, 4))
        turned = check.totals_for(self.base, dict(seen, guild={"other_order": ["grant and upgrade"]}))["guild"]
        self.assertEqual((turned["fields"], turned["changed"]), (68, 5))
        for wrong in ([], ["season tie"], ["simultaneous bets"] * 2, ["another race"]):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "race"):
                check.totals_for(self.base, {"casino": {"other_order": wrong}})

    def test_item_order_uses_the_shared_row_comparison(self):
        step = "crafting-forge-reroll-no-turns-retry-3"
        rows = [dict(suite="versions", case=step, path=f"/{step}/rows/{i}", expected={"$absent": True},
                     actual=dict(table="items", before=dict(id=i, quantity=1), after=None)) for i in (1, 2)]
        fields = [dict(named.observation(row), path=f"/rows/{i}") for i, row in enumerate(rows, 1)]
        groups = [dict(suite="versions", step=step, fields=fields, reference="test", reason="test")]

        def run():
            lines = ["versions 1 steps, 2 differences in 1 case", *map(json.dumps, rows)]
            return record.replay(lines, groups, {"versions": {"steps": 1}})

        original = run()
        a, b = rows
        a["path"], b["path"] = b["path"], a["path"]
        self.assertEqual(run(), original)
        a["actual"]["before"]["quantity"] = 2
        with self.assertRaisesRegex(ValueError, "exceptions changed"):
            run()
        a["actual"]["before"]["quantity"] = 1
        a["path"] = b["path"]
        with self.assertRaisesRegex(ValueError, "exceptions changed"):
            run()

    def test_a_reference_quotes_its_contract(self):
        group = next(g for g in expected() if g["reference"].startswith("works/"))
        for words in ("", ", ", ", one board key runs at a time", ", no such words"):
            changed = [{**group, "reference": "works/CONTRACT.md" + words}]
            with self.subTest(words=words), patch("steps.read", return_value=changed), \
                    self.assertRaisesRegex(ValueError, "does not say"):
                expected()

    def test_a_slow_statement_hides_the_password(self):
        with patch.dict(exercise.os.environ, DATABASE_URL="postgres://trial:private-marker@db.invalid/trial"):
            sql = runpy.run_path(str(REALM / "online/trial/check.py"))["sql"]

        def slow(command, timeout, **more):
            self.assertIn("private-marker", str(command))
            raise subprocess.TimeoutExpired(command, timeout)

        with patch.object(subprocess, "run", slow):
            try:
                sql("SELECT pg_sleep(61)")
            except subprocess.TimeoutExpired as error:
                shown = repr(error) + traceback.format_exc()
        self.assertIn("60", shown)
        self.assertNotIn("private-marker", shown)

    def test_shared_read_quota_and_trial_writes(self):
        samples = [dict(kind=kind, clients=10, workers=8, requests=20, statuses={"200": 20},
                        seconds=2, p50=1, p95=3, p99=4, max=5) for kind in ("read", "write")]
        for counts in ({"429": 20}, {"200": 5, "429": 15}, {"200": 20}):
            samples[0]["statuses"] = counts
            check.check_load(samples)
        for index, counts in ((1, {"429": 20}), (0, {"200": 19}), (0, {"503": 20})):
            with self.subTest(counts=counts), self.assertRaisesRegex(ValueError, "load errors"):
                check.check_load([dict(row, statuses=counts) if i == index else row for i, row in enumerate(samples)])

    def test_controls(self):
        plan = controls.plan()
        self.assertEqual(self.base["plan"], plan)
        self.assertEqual(plan["harmless"], sorted(set(plan["harmless"])))
        for root in ("lib", "main", "standstill"):
            self.assertIn(f"app/src/{root}.rt", plan["harmless"])
        log = ["harmless " + package for package in plan["harmless"]]
        log += ["refused " + " ".join(name.rsplit("/", 1)) for name in plan["proof"]]
        log += [f"{fault} detected by {case}" for script in controls.trial_faults().CASES for fault, case in plan[script].items()]
        log += ["second_reward detected by a used reward", "letter detected by deferred refusal"]
        log += ["settlement clean", "settlement twice detected", "settlement reverse detected", "settlement other_guild detected"]
        log += storm_log()
        log += [f"caught {key} 1" for key in plan["storm.py"]]
        self.assertEqual(record.faults("\n".join(log)), plan)
        with self.assertRaisesRegex(ValueError, "incomplete fault"):
            record.faults("\n".join(log[:-1]))
        with self.assertRaisesRegex(ValueError, "incomplete fault"):
            record.faults("\n".join(log).replace("settlement reverse detected", "settlement twice detected"))

    def test_a_fault_needs_its_own_failure(self):
        faults = controls.trial_faults()
        # Exercise the failure matcher without preparing a live trial database.
        faults.fresh_players = Mock()
        failures = {
            "release": "AssertionError('wrong release')",
            "lost_grant": "AssertionError('lost grant during shutdown')",
            "disband": "AssertionError(('disband count', []))",
            "unarmed": "AssertionError(('ranged', 'damageByScalingStat', {}, {}))",
            "unpaid_win": "AssertionError([['0'], ['1']])",
            "idle_quests": "AssertionError(('quests', 2, {193: [3, 0], 194: [90, 1]}, {193: [3, 0], 194: [180, 2]}))",
            "player_friend": "AssertionError(('recovering', (404, 'NOT_FOUND', 'Friendship not found')))",
            "bare_gear": "AssertionError(('a broken item', ('Trial144', {})))",
            "unplanned_friend": "AssertionError([['0']])",
            "stored_order": "AssertionError(('the list', [0, 1, 2]))",
            "own_target": "AssertionError(('the jump', 'encounter-mob-1'))",
            "unheard_loser": "AssertionError('no word to the beaten player')",
            "tick": "AssertionError(('first tick skill', []))",
            "reward": "AssertionError('ambush XP')",
            "balance": "AssertionError(('INSUFFICIENT_POINTS', 200, {'totalPointsSpent': 9, 'availablePoints': -4, 'allocations': {}}))",
            "expired": "AssertionError(('character_level', 500, {'code': 'INTERNAL_ERROR'}, 0.01))",
            "link": "AssertionError(500)",
            "double_grant": "AssertionError('second grant')",
            "siblings": "AssertionError('overlapping grants')",
            "wrong_owner": "AssertionError('wrong owner')",
            "changed_bytes": "AssertionError('valid signature rejected')",
            "bot_key": "AssertionError('bot key ignored')",
            "reuse_code": "AssertionError('used code accepted')",
            "season_rank": "AssertionError('missing season rank')",
            "pending": "AssertionError('pending notice deleted')",
            "late_code": "AssertionError('expired code accepted')",
            "repeat_duel": "AssertionError('duel resolved twice')",
            "push_player": "AssertionError('parallel sends for one player')",
            "push_service": "AssertionError('sixth send started')",
            "push_rest": "AssertionError('device did not rest')",
            "push_limit": "AssertionError('wrong devices')",
            "push_page": "AssertionError('lost later page')",
            "empty_page": "AssertionError('lost guild continuation')",
            "bot_device": "AssertionError('bot lookup undid wipe')",
            "push_early": "AssertionError('uncommitted push')",
            "private_push": "AssertionError('private address reached')",
            "gone_push": "AssertionError('subscription kept after 410')",
            "twice_scout": "AssertionError('scout notice count')",
            "lost_notice": "AssertionError('lost notice after commit')",
            "twice_ticket": "AssertionError('ticket posted twice')",
            "over_cap": "AssertionError('daily limit')",
            "unlinked": "AssertionError('unlinked preferences')",
            "warning": "AssertionError('boss warning at error')",
            "optional": "AssertionError('silent')",
            "deadline": "AssertionError(('broken run', 200, {'status': 'in_progress'}))",
            "status": "AssertionError(('saved status', 200, {'status': ''}))",
            "signup": "AssertionError((500, {'code': 'INTERNAL_ERROR'}))",
            "unlocked": "AssertionError([200, 200])",
            "bank": "AssertionError({'previousTurns': 1000, 'spent': 5, 'currentTurns': 995})",
            "repeat": "AssertionError(('after', 994, 2))",
            "assume": "AssertionError(('before', 1000, 0))",
            "early": "AssertionError(('late', 994, 2))",
            "busy": "AssertionError(3.02)",
            "deadlock": "AssertionError((500, {'error': {'code': 'INTERNAL_ERROR'}}, 1.01))",
            "wake": "TimeoutExpired(['./bin/faulty'], 10)",
            "stop": "RemoteDisconnected('Remote end closed connection without response')",
            "visit": "AssertionError([['f']])",
            "kept_names": "AssertionError(['panicked at trials/src/main.rt:93:17:', 'assertion `left == right` failed: 1 15'])",
            "one_part": "AssertionError(['panicked at base/trials/src/main.rt:70:42:', 'called `Result::unwrap()` on an `Err` value: Timeout'])",
            "gone_fighter": "AssertionError(('points', [['0'], ['0']]))",
            "later_answers": "AssertionError(['panicked at trials/src/main.rt:93:17:', 'assertion `left == right` failed: 0 9'])",
            "kept_answer": "AssertionError(('packet', 'assertion `left == right` failed\\n  left: 0\\n right: 5\\n'))",
            "first_question": "AssertionError(['run packet 11 7 2', 'first 0', 'error Broken unsent WITH hit AS (UPDATE'])",
            "missed_refusal": "AssertionError(['run packet-missed 11 7 2', 'first 0', 'error Broken 22012 WITH hit AS (UPDATE'])",
            "kept_question": "AssertionError(('random', 'panicked'))",
            "kept_lock": "AssertionError(('random', 'panicked'))",
            "late_failure": "AssertionError(('random', 'panicked'))",
            "kept_draws": "AssertionError(('random', 'panicked'))",
            "late_page": "AssertionError(['run kept-told 11 7 2', 'error Busy 55P03 SELECT pg_advisory_xact_lock(42::bigint)'])",
            "refused_times": "AssertionError([['60', 'rattle', 'DELETE /friends/block/:id', '1', '0', '79'], "
                             "['60', 'rattle', 'DELETE /inventory/:id', '1', '0', '79'], ['60', 'rattle', 'GET', '1', '1', '79']])",
            **dict.fromkeys(("old_places", "second_stack", "first_drop", "last_drop", "last_wear"),
                            "AssertionError('other rows in activity_logs, items')"),
            **dict.fromkeys(("last_xp", "endless_scroll"), "AssertionError('other rows in player_skills, players')"),
            "one_charge": "AssertionError('other rows in player_buffs')",
            "last_kill": "AssertionError('other rows in player_bestiary, player_bestiary_prefixes')",
            "last_step": "AssertionError('other rows in player_quests')",
            "done_quest": "AssertionError('other answers in questProgress')",
            "undone": "AssertionError((409, {'error': {'code': 'CONCURRENT_MODIFICATION'}}))",
            "second_round": "AssertionError('more than one round')",
            "any_draw": "AssertionError('drawn without the lock')",
            "second_crowns": "AssertionError([['character_level', '1', 'a'], ['character_level', '1', 'e'], ['character_xp', '1', 'e']])",
            "own_count": "AssertionError(0)",
            "any_round": "AssertionError((200, {'encounter': {'roundNumber': 1, 'id': 'a'}}))",
            "two_fights": "AssertionError((200, {'roundNumber': 0}))",
            "old_values": "AssertionError('old values stayed')",
            "old_bonus": "AssertionError(([2, 0], {'guild:modifiers:b': 'old'}))",
            "early_room": "AssertionError(('auto-resolve', 200, {'success': True}, [['1']]))",
            "no_marks": "AssertionError(('not once in each week', [[('1', 'a')]]))",
            "ten_minutes": "AssertionError('an old round stays unpaid')",
            "endless_look": "AssertionError(('no end after', 423))",
            "endless_count": "AssertionError(('no end after', 401))",
            "double_credit": "AssertionError([['5', 'red', '100', '200', 'f'], ['5', 'black', '100', '0', 'f']])",
            "old_clothes": "AssertionError(('old clothes', 57, 57))",
            "kept_clothes": "AssertionError(('an original keeps old clothes', ['expedition:r:room:0:player:a:combat']))",
            "stray_round": "AssertionError(('stray round', 400, {'error': {'code': 'NO_COMBAT_SESSION'}}))",
            "phase_back": "AssertionError(('the phase went back', 'betting', 'betting'))",
            "repeat_phase": "AssertionError('repeated phase announcement')",
            "frozen_bank": "AssertionError('bank still hours ahead')",
            "earlier_clothes": "AssertionError(('old clothes from an earlier attempt', ['expedition:r:room:0:player:a:combat']))",
            "blind_round": "AssertionError(('round without Redis', 400, {'error': {'code': 'NO_COMBAT_SESSION'}}))",
            "seen_number": "AssertionError('reused an old round number')",
            "solo_bindings": "AssertionError('solo round changed its five bindings')",
            "solo_expiry": "AssertionError(('chat rolled back expiry', 200, [['active']]))",
            "rewind": "AssertionError(('bank went back', '990', -888))",
            "fourth_daily": "AssertionError(('replaced twice', 'player_quests', 200, {'quest': {}}))",
            "fourth_contract": "AssertionError(('replaced twice', 'guild_contracts', 200, {'success': True, 'newBalance': 20, 'contract': {}}))",
            "two_seasons": "AssertionError(('competing activations', [['spring'], ['summer']], ['00000']))",
            "one_realm": "AssertionError(('crowns by realm', [['permanent', 'character_level', '49b2bb4e-beef-4000-8000-000000000001']]))",
            "late_bet": "AssertionError(('late bet saved', 200, {'roundId': 'x'}))",
            "slow_page": "AssertionError('slow page reversed the phase')",
            "any_bonus": "AssertionError('a bonus that is not on offer')",
            "flat_loot": "AssertionError((6, [('tail', 4), ('tooth', 2)]))",
            "foreign_loot": "AssertionError((1, [('tail', 8), ('tooth', 1)]))",
            "cheap_start": "AssertionError({'run': {'state': 'fighting'}, 'turns': {'previousTurns': 1000, 'spent': 1, 'currentTurns': 999}})",
            "quiet_hand": "AssertionError({'outcome': 'ongoing', 'floor': 1, 'byHand': False, 'found': [], 'payout': None})",
            "quiet_monsters": "AssertionError(('announced before the first round', {'telegraphs': [], 'rounds': [], 'byHand': False}))",
            "blind_view": "AssertionError(('the next move', {'actionId': 'normal_attack', 'intendedActionId': 'normal_attack'}))",
            "stubborn_plan": "AssertionError(('a move by hand', {'action': 'light_attack'}))",
            "unseen_plan": "AssertionError(('another template', [(False, False), (False, False), (False, False), (False, False)]))",
            "early_plan": "AssertionError(('another template', [(True, True), (True, True), (True, True), (True, True)]))",
            "fixed_floor": "AssertionError(('the next floor', {'floor': 1, 'mobFamilyName': 'Rats', 'turnCost': 100}))",
            "fixed_run": "AssertionError(('the table', [170, 103, 53]))",
            "bare_hero": "AssertionError(('start', None, 500, 'INTERNAL_ERROR'))",
            "endless_potions": "AssertionError(('bottles', 1))",
            "drunk_twice": "AssertionError({'outcome': 'ongoing', 'stateUpdates': {'inventoryUsedSlots': 0, 'inventoryRemoved': ['bottles']}})",
            "whole_flight": "AssertionError(('fighting', {'payout': {'loot': [{'itemTemplateId': 'tail', 'quantity': 9}], 'pendingLootSessionId': None}}))",
            "spared_gear": "AssertionError((False, 50.0, 50.0))",
            "lost_rest": "AssertionError({'payout': {'loot': [], 'pendingLootSessionId': None}, 'stateUpdates': {}})",
            "whole_defeat": "AssertionError({'loot': [{'itemTemplateId': 'tail', 'quantity': 9}], 'pendingLootSessionId': None})",
            "full_repeats": "AssertionError({'loot': [{'itemTemplateId': 'tail', 'quantity': 8}], 'pendingLootSessionId': None})",
            "second_answer": "AssertionError(('round', {'outcome': 'ongoing'}, (200, {'outcome': 'ongoing'})))",
            "foreign_fight": "AssertionError(('', None, 500, 'INTERNAL_ERROR'))",
            "lost_leader": "AssertionError(('the leader', 10, []))",
            "own_floors": "AssertionError(({'floor': 2, 'turnCost': 150}, {'floor': 2, 'turnCost': 100}))",
            "weary_hero": "AssertionError(('enter', (409, 'DUNGEON_RUN_EXISTS')))",
            "unpaid_kills": "AssertionError(\"the guild's contract\")",
            "last_floor": "AssertionError([(1, '49b2bb4e-0003', False, 99), (2, '49b2bb4e-0125', True, 28)])",
            "plain_loot": "AssertionError('white')",
            "any_monster": "AssertionError(('spiders', ['coin', 'fur', 'potion', 'sac', 'shell', 'silk']))",
            "gone_monsters": "AssertionError(('spiders', ['coin', 'fur', 'potion', 'sac', 'shell', 'silk']))",
            "foreign_zone": "AssertionError(('spiders', ['fur', 'potion', 'sac', 'silk']))",
            "foreign_family": "AssertionError(('spiders', ['coin', 'potion', 'sac', 'silk']))",
            "first_monster": "AssertionError(('both', ['coin', 'fur', 'potion', 'sac', 'silk']))",
            "bare_monster": "AssertionError(('oozes', ['potion']))",
            "any_guarantee": "AssertionError(('silk', 17))",
            "unchecked_seat": "AssertionError(('unchecked seat', 200, 800))",
            "wait_expiry": "AssertionError('kill waits behind expiry')",
            "old_room": "AssertionError(('old room', 200, 950))",
            "displaced": "AssertionError(('displaced', 'round', 200))",
            "blind_delete": "AssertionError('deleted a replacement fight')",
            "whole_fight": "AssertionError('long fight left in Redis')",
            "unlock_other": "AssertionError(('lost fight', 'round'))",
            "abandon_other": "AssertionError(('lost fight', 'abandon'))",
            "switch_site": "AssertionError(('changed sites', 'start-room'))",
            "open_deadline": "AssertionError('forced from the temporary number')",
            "no_resume": "AssertionError(('no first fight in the new room', [['0', '2']]))",
            "stale_membership": "AssertionError(('stale after write', 'guild/49b2bb4e-beef-4000-8000-000000000010/join', {'guild:member:49b2bb4e-beef-4000-8000-000000000001': 'old', 'player:zone:49b2bb4e-beef-4000-8000-000000000001': 'old'}))",
            "wide_numbers": "AssertionError(('EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN', -1e-09))",
            "silent_check": "AssertionError((0, []))",
            "fixed_road": "AssertionError((214748364, 0.03))",
            "free_gear": "AssertionError(('axe', 200))",
            "other_share": "AssertionError(('axe', (400, 'INSUFFICIENT_ATTRIBUTE', 'Insufficient strength to equip item (requires 18)')))",
            "kept_gear": "AssertionError(('after the scroll', {'shield', 'plate', 'ring', 'boots', 'hood', 'staff', 'wraps'}))",
            "bare_reset": "AssertionError(('after the scroll', set()))",
            "second_look": "AssertionError([(500, None, 110), (500, None, 110)])",
            "first_level": "AssertionError(('sign-up at level', 14, 200))",
            "plain_texts": "AssertionError('other percentages')",
            "bare_signup": "AssertionError(('sign-up', {'57a944dd': (580, 580), 'b24582f5': (540, 540)}))",
            "broken_sets": "AssertionError(('sign-up', {'57a944dd': (725, 725), 'b24582f5': (675, 675)}))",
            "old_health": "AssertionError(('a round', {'57a944dd': (723, 725), 'b24582f5': (538, 540)}))",
            "full_return": "AssertionError(('the return', (174, 580)))",
            "new_sets": "AssertionError(('the same room', 4, 0))",
            "carried_sets": "AssertionError(('the next room', 4, 4))",
            "idle_counter": "AssertionError(('threat', 140, 0.0))",
            "fixed_fight": "AssertionError(('too few turns', 70, 200, 19))",
            "fixed_list": "AssertionError(('the list', 300))",
            "fixed_room": "AssertionError(('too few turns', 210, 200, 59))",
            "late_price": "AssertionError(('by hand', 70, [180]))",
            "older_price": "AssertionError(('by hand', 50, [180]))",
            "fixed_gathering": "AssertionError(('an offer below', 40))",
            "base_price": "AssertionError(('gathering', 40, (4, 30, 120)))",
            "fixed_spar": "AssertionError(('too few turns', 210, 200, 9))",
            "fixed_scout": "AssertionError(('too few turns', 120, 200, 19))",
            "fixed_challenge": "AssertionError(('too few turns', 620, 200, 119))",
            "same_price": "AssertionError(('enough turns', 310, 400, 315))",
            "match_price": "AssertionError(('the matches', [['500', 'f'], ['500', 't']]))",
            "fixed_factor": "AssertionError(('points', 100, 36, 12))",
            "fixed_boss": "AssertionError(('too few turns', 350, 200, 149))",
            "old_note": "AssertionError(('the place', [['1', '200']]))",
            "fixed_stay": "AssertionError(('the next round', [['a', '200'], ['b', '200']], 255, 249))",
            "fixed_raid": "AssertionError(('too few turns', 620, 200, 319))",
            "fixed_finds": "AssertionError(('other finds', (0.02, 0, 0, 0)))",
            "plain_choice": "AssertionError(('other finds', (0.007, 0.003, 0.002, 0.001)))",
            "fixed_estimate": "AssertionError(('the estimate', (0.02, 0, 0, 0)))",
            "program_sets": "AssertionError(('heals', 100, [('Heal Ally', '57a944dd', 150), ('Heal Ally (splash)', 'b24582f5', 45)]))",
            "no_mana": "AssertionError(('mana', 100, 33))",
            "no_crit": "AssertionError(('critical', 4, 4, 1))",
            "no_companions": "AssertionError(('without the tables', ''))",
            "free_companions": "AssertionError(('the price', (30000, 0)))",
            "blind_order": "AssertionError('fought twice')",
            "full_pay": "AssertionError(('the pay', 6, (20000, 6)))",
            "any_raid": "AssertionError('fought in a newer raid')",
            "open_raid": "AssertionError(('open again', 201))",
            "blind_save": "AssertionError(('paid for a raid that was over', (20000, 2)))",
            "ghost_guard": "AssertionError(('who has gone holds the room', 200, 'undecided'))",
            "first_bots": "AssertionError('bots of another level')",
            "any_season": "AssertionError('NULL')",
            "no_season": "AssertionError(\"'frost'\")",
            "program_foes": "AssertionError(\"not the room's numbers\")",
            "program_guards": "AssertionError([{'id': 'mob-summon-5-0', 'name': 'Bandit Grunt', 'hp': 90}])",
            "blind_tables": "AssertionError('a scene from nowhere')",
            "blind_effects": "AssertionError((500, {'code': 'INTERNAL_ERROR'}))",
            "one_right": "AssertionError((500, {'code': 'INTERNAL_ERROR'}))",
            "second_scene": "AssertionError('a second scene')",
            "tutorial_scene": "AssertionError('a scene in the tutorial')",
            "town_scene": "AssertionError('a scene in the town')",
            "flat_chance": "AssertionError(('the scene of a journey', 0, 'bridge'))",
            "unpaid_gold": "AssertionError(('rich', (409, 'SCENE_IS_OVER')))",
            "early_gold": "AssertionError(('a refusal changed something', 'slow', ['50', '600', '300', '0', '0', '1']))",
            "even_odds": "AssertionError(('the coin', 0))",
            "deadly_scene": "AssertionError((600, [-300, -300, 0]))",
            "shared_effect": "AssertionError(([('Drums', True), ('Fog', None)], [('Drums', True), ('Fog', None)]))",
            "endless_effect": "AssertionError('an effect after its end')",
            "endless_story": "AssertionError(('revenge', 'rob'))",
            "silent_scene": "AssertionError('left out in silence')",
            "plain_gear": "AssertionError(('uncommon', None, False))",
            "epic_rolls": "AssertionError(('common', (('health', 9), ('luck', 3)), False))",
            "level_one": "AssertionError('not from these dice')",
            "twice_rolled": "AssertionError('not from these dice after the wait')",
            "last_recipe": "AssertionError('not from these dice')",
            "first_recipe": "AssertionError('not from these dice')",
            "bare_waiting": "AssertionError(('rare', None, True))",
            "lost_cache": "AssertionError('other finds')",
            "untold_spare": "AssertionError('a spare item without its name')",
            "unlisted": "AssertionError('an item without a row')",
            "foreign_row": "AssertionError(('another row', ['Vanguard Helm', 'Arcanist Robes']))",
            "permanent_first": "AssertionError(('another row', ['Vanguard Helm']))",
            "other_twin": "AssertionError(('another row', ['Arcanist Wraps']))",
            "twice_counted": "AssertionError('bonuses beside those of the row')",
            "unknown_gear": "AssertionError('15 unknown items')",
            "unknown_jewels": "AssertionError('9 unknown pieces')",
            "blind_parts": "AssertionError((500, {'error': {'message': 'Internal server error', 'code': 'INTERNAL_ERROR'}}))",
            "silent_loss": "AssertionError(('lost in silence', 500, {'error': {'code': 'INTERNAL_ERROR'}}))",
            "late_rules": "AssertionError(('a room changed its rules', [{'mobId': 'encounter-mob-0', 'actionId': 'mini_boss_crushing_blow'}]))",
            "one_part_right": "AssertionError((500, {'error': {'message': 'Internal server error', 'code': 'INTERNAL_ERROR'}}))",
            "lost_reactions": "AssertionError(('reactions after a new name', []))",
            "high_threshold": "AssertionError(('no reaction at its threshold', [{'entryType': 'attack', 'actionId': 'normal_attack'}]))",
            "deaf_hand": "AssertionError(('the strongest, the chosen one, the weakest', ['0', '0', '1']))",
            "old_hunt": "AssertionError('an enemy that announces nothing')",
            "open_attributes": "AssertionError('a closed attribute took points')",
            "hidden_points": "AssertionError(('the names', {'vitality': 0}, {'vitality': 2}))",
            "fixed_health": "AssertionError(('the recovery', {'currentHp': 75, 'maxHp': 300, 'turnsSpent': 10}))",
            "old_rest": "AssertionError(('the health', 240, 20, {'currentHp': 28, 'maxHp': 240, 'regenPerSecond': 2}))",
            "fixed_wells": "AssertionError(('the wells', 5, 0.3, [103, 10.2, 5.3, 1.02], (253, 19.2, 14.3, 1.02)))",
            "blind_finds": "AssertionError(('the finds', 1.3))",
            "blind_estimate": "AssertionError(('the estimate', 1.3))",
            "gear_luck": "AssertionError(('the workshop', 0.51, ['common']))",
            "gear_gems": "AssertionError(('the rock', 0.49, {'gemsFound': 6, 'critChance': 0.03}))",
            "small_sets": "AssertionError(('a set', (\"Death Knight's Ring\", 'Wolf Fang Necklace', 'Spectral Lantern'), (30, 0, 0, 0)))",
            "one_set": "AssertionError(('a set', ('Golem Band', 'Primordial Shard Necklace'), (30, 0, 0, 0)))",
            "broken_jewels": "AssertionError(('a broken piece', ('Golem Band', 'Primordial Shard Necklace'), (70, 0, 0, 0)))",
            "plain_health": "AssertionError(('the health in a fight', ('Golem Band', 'Primordial Shard Necklace'), 100, 111, 100))",
            "plain_opponent": "AssertionError(('the blows', (\"Death Knight's Ring\", 'Wolf Fang Necklace'), 30, [5, 2, 0, 2]))",
            "plain_rock": "AssertionError(('Luck', ('Pixie Dust Ring', 'Clover Pendant'), 0, 4, 'uncommon'))",
            "plain_forge": "AssertionError(('Luck', ('Pixie Dust Ring', 'Clover Pendant'), 4, 0, 'uncommon'))",
            "plain_workshop": "AssertionError(('Luck', ('Pixie Dust Ring', 'Clover Pendant'), 4, 4, 'common'))",
            "gear_crit": "AssertionError(('a fight', 8, 7, 2))",
            "plain_training": "AssertionError(('training', 18, 0, 0))",
            "plain_room": "AssertionError(('a room', 9, 0, 9))",
            "one_sided": "AssertionError(('a friend', 69, 37, 106))",
            "plain_duel": "AssertionError(('Discord', 163, 0, 5))",
            "sure_room": "AssertionError(('the numbers of its start', [58, 53, 48, 61], [], 16))",
            "dry_signup": "AssertionError(('sign-up', [[340, 199, 110]]))",
            "old_helpers": "AssertionError(('the helpers', [[200, 130, 80]]))",
            "plain_raid": "AssertionError(('the first room', 0.05, 3, 0, 3))",
            "sure_raid": "AssertionError(('the spray', 0.5, 40, {(False, 40)}))",
            "plain_boss": "AssertionError(('second hits', [(139, 110, 6, 0, 12)], [(139, 110, 6, 0, 12)]))",
            "calm_boss": "AssertionError(('its strength', [(139, 110, 6, 0, 12)], [(139, 110, 6, 0, 117)]))",
            "sure_boss": "AssertionError('no blow missed')",
            "free_hand": "AssertionError(('the move of the template', False))",
            "free_target": "AssertionError(('a target', False))",
            "free_switch": "AssertionError(('another template', False))",
            "early_switch": "AssertionError(('another template in time', True))",
            "tired_promise": "AssertionError(('the next move', {'actionId': 'heavy_attack', 'intendedActionId': 'heavy_attack'}, {'actionId': 'defend', 'intendedActionId': 'heavy_attack'}))",
            "deaf_promise": "AssertionError(('the next move', {'actionId': 'heavy_attack', 'intendedActionId': 'heavy_attack'}, {'actionId': 'counter', 'intendedActionId': 'counter'}))",
            "bare_hand": "AssertionError('no potion for the hand')",
            "full_bag": "AssertionError(('potions left', {'hp': 3}))",
            "fresh_start": "AssertionError('the fight began again')",
            "short_story": "AssertionError(('all rounds', [3, 4, 5]))",
            "risen": "AssertionError(('the monsters after a defeat', [['alive'], ['alive']]))",
            "late_hand": "AssertionError(('picked', 'normal_attack', 200, {'roundNumber': 1}))",
            "any_move": "AssertionError(('picked', 'power_strike', 200, {'roundNumber': 1}))",
            "blind_auto": "AssertionError(('a room that has ended elsewhere', 409))",
            "left_behind": "AssertionError('what waited for the database is lost')",
            "surplus_auth": "AssertionError('a surplus OK granted a lock')",
            "late_join": "AssertionError('still listening during stop')",
            "solo_setting": "IndexError('list index out of range')",
            "closed_board": "AssertionError('last chat lost during shutdown')",
            "early_logout": "AssertionError('early logout reply')",
            "lost_logout": "AssertionError('lost logout during Redis rest')",
            "replay_logout": "AssertionError('repeated logout after lost reply')",
            "rejoin": "AssertionError('subscribed after stop')",
            "held_messages": "AssertionError('a message waits for refused keys', [['PUBLISH', 'a', '1'], ['DEL', 'k']])",
            "resting_farewell": "AssertionError(('no last try during the rest', 0, [['GET', 'b']]))",
            "last_before_stop": "AssertionError(('no try after the stop', 280, [['DEL', 'k']]))",
            "short_question": "AssertionError('a short question sent everybody to rest: away')",
            "stray_ear": "AssertionError('a connection that was given up still listens')",
            "refused_ping": "AssertionError(('the listener gave up a living connection', ['joined', 'chat first', 'joined'], []))",
        }

        def run(**changed):
            def answer(command, env, **_):
                fault, cases = env["TRIAL_FAULT"], command[4:]
                lines = [f"FAILED {case}: {({**failures, **changed})[fault]}" for case in cases] if fault else []
                return subprocess.CompletedProcess(command, int(bool(fault)), "\n".join(lines), "")

            with patch("subprocess.run", answer), redirect_stdout(io.StringIO()) as said:
                faults.check()
            return said.getvalue().splitlines()

        detected = [f"{fault} detected by {case}" for script in faults.CASES.values() for fault, (case, _) in script.items()]
        self.assertEqual(set(failures), {name for group in faults.CASES.values() for name in group})
        self.assertEqual(run(), detected)
        self.assertEqual(run(wake="TimeoutExpired(['./bin/faulty'], 5)"), detected)
        others = ["RuntimeError('no server')", "AssertionError('nobody waits')", "AssertionError()", "AssertionError(0.4)",
                  "AssertionError('only the test session was chosen as the victim in four attempts')"]
        for fault, failure in failures.items():
            for other in [*others, f"{failure}\nFAILED health: AssertionError()"]:
                with self.subTest(fault=fault, other=other), self.assertRaisesRegex(SystemExit, f"\\['{fault}'\\]"):
                    run(**{fault: other})

    def test_wrong_theorem_or_compile_failure(self):
        message = "error executing RattleTheorem\nerror: `rules-level` has goals\n    goal returns-clause-bounded, line 1\n"
        self.assertTrue(controls.rejected(message, "level.bounded"))
        self.assertFalse(controls.rejected(message, "level.exact"))
        self.assertFalse(controls.rejected(message, "other.bounded"))
        self.assertFalse(controls.rejected(message + "error: unrelated\n", "level.bounded"))
        self.assertFalse(controls.rejected(message.replace("RattleTheorem", "Rust"), "level.bounded"))

    def test_settlement_needs_the_intended_failure(self):
        settle = Mock()
        settle.done.return_value = ["contract_completed"]
        with patch.dict(sys.modules, settle=settle), patch.dict(exercise.os.environ), patch.object(exercise.os, "chdir"), \
                patch("builtins.print"):
            exercise.settlement("clean")
            with self.assertRaisesRegex(ValueError, "missed"):
                exercise.settlement("twice")
            settle.rise.side_effect = AssertionError([5, 41, 250, 7])
            exercise.settlement("twice")
            with self.assertRaises(AssertionError):
                exercise.settlement("reverse")
            settle.rise.side_effect = AssertionError([["guild_level_up", "Guild reached level 5", None], ["contract_completed"]])
            exercise.settlement("reverse")
            settle.rise.side_effect = AssertionError("unrelated")
            with self.assertRaisesRegex(AssertionError, "unrelated"):
                exercise.settlement("twice")
            with self.assertRaisesRegex(ValueError, "missed"):
                exercise.settlement("other_guild")
            settle.moved.side_effect = AssertionError([1, 5, 0, 0])
            exercise.settlement("other_guild")

    def test_build_evidence(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            files = {name: root / "realm/online" / ("bot" if "bot" in name else "app") / name for name in PROGRAMS}
            for name, path in files.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                path.with_suffix(".verdict").write_bytes(name.encode())
            events = root / "events.json"
            rows = [json.dumps({"id": {"testSummary": {"label": label}}, "testSummary": {"overallStatus": "PASSED"}})
                    for label in record.test_labels()]
            events.write_text("\n".join(rows))
            proof = record.proof(events, root, 75, False)
            self.assertEqual(proof["tests"], record.test_labels())
            self.assertEqual(proof["bytes"], {name: len(name) for name in PROGRAMS})
            record.save(root / "prove.json", proof)
            for earlier, words in ((False, ""), (True, "1")):
                with self.subTest(earlier=earlier), redirect_stdout(io.StringIO()) as said:
                    record.main("prove", events, root, "75", words)
                    self.assertEqual(json.loads(said.getvalue()), dict(proof, earlier_results=earlier))
            with redirect_stdout(io.StringIO()) as said:
                record.main("programs", root / "prove.json")
            self.assertEqual(said.getvalue(), "".join(f"{digest(path)}  {name}\n" for name, path in files.items()))
            axioms = root / "other.verdict.axioms"
            axioms.touch()
            with self.assertRaisesRegex(ValueError, "axioms"):
                record.proof(events, root, 75, False)
            axioms.unlink()
            for name, path in files.items():
                path.write_bytes(b"different")
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "verdict mismatch"):
                    record.proof(events, root, 75, False)
                path.write_bytes(name.encode())
            events.write_text("\n".join(rows[1:]))
            with self.assertRaisesRegex(ValueError, "missing"):
                record.proof(events, root, 75, False)

    def test_rules_require_distinct_complete_comparisons(self):
        summary = dict(different=0, routes=246, generated=5, rules=7, compared=6, requests=19,
                       needsState=5, deferred=4, unreadable=1, codes={"FORBIDDEN": 6})
        lines = ["10 native comparisons passed", "2 letters equal to those of the later original"]
        rules = record.rule_records()
        rows = list(rules.values())

        def run(results, **changes):
            return record.comparison("\n".join([json.dumps(dict(summary, **changes)), *lines, *map(json.dumps, results)]))

        self.assertEqual(run(rows)["deferred"], 4)
        self.assertEqual(run(rows, deferred=0)["deferred"], 0)
        self.assertEqual(run(rows)["friends"], rules["friends"]["rows"])
        for changes in (dict(deferred=6), dict(deferred=-1), dict(requests=15), dict(rules=5), dict(codes={"FORBIDDEN": 5}), dict(different=1)):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "comparison"):
                run(rows, **changes)
        for other in (dict(rows[0], compared=False), dict(rows[0], output_sha256="0"*64), rows[1]):
            with self.assertRaisesRegex(ValueError, "comparison"):
                run([other, *rows[1:]])

    def test_partial_trial_output(self):
        good = trial_log()
        for line in ("ok lost (1.0 s)", "trial periodic", "ok bad_run (1.0 s)",
                     "audit 1 kills 3 waves 22 requests 0 faults", "lost COMMIT probes 2", "PASS check.py ./online",
                     "public-summary 61.4 ms", "weekly job 123 1.2 s", "end 1 remaining 0 seconds 1.2",
                     "end 0 remaining 3 seconds 0.2", "delayed merge 200"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                record.trial_results(good.replace(line, "", 1))
        with self.assertRaisesRegex(ValueError, "storm audit"):
            record.trial_results(good.replace("22 requests 0 faults", "22 requests 1 faults", 1))
        start, finish = "trial bad_run", "ok bad_run (1.0 s)"
        for changed in (start, finish, start + "\n" + start, finish + "\n" + start, "trial bad_boss\n" + finish):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                record.trial_results(good.replace(start + "\n" + finish, changed))

    def test_the_listed_trial_cases_are_those_that_the_scripts_run(self):
        for script in ("payments.py", "push.py", "discord_links.py", "hosted.py", "discord_desk.py", "outside.py"):
            start = ast.parse((REALM / "online/trial" / script).read_text(encoding="utf8")).body[-1]
            run = []
            for node in ast.walk(start):
                if isinstance(node, (ast.List, ast.Tuple)):
                    run += [item.id for item in node.elts if isinstance(item, ast.Name)]
                elif isinstance(node, ast.Dict):
                    run += [key.value for key in node.keys]
            self.assertEqual(trial_cases()[script], run, script)

    def test_service_cases_must_pass_in_their_own_trials(self):
        good = trial_log()
        cases = record.trial_results(good)["cases"]
        for script, case in (("outside", "scheduled"), ("hosted", "outside_settings"), ("payments", "recovery"), ("push", "disabled"),
                             ("discord_links", "conflicts"), ("discord_desk", "concurrent_receipts")):
            with self.subTest(script=script):
                self.assertIn(case, cases.get(script + ".py", []))
                line = f"ok {case} (1.0 s)"
                start = good.index(f"BEGIN {script}.py ./online\n")
                end = good.index(f"PASS {script}.py ./online", start)
                missing = good[:start] + good[start:end].replace(line, "") + good[end:]
                duplicate = good[:end] + line + "\n" + good[end:]
                moved = missing.replace("PASS hall.py", line + "\nPASS hall.py")
                for reason, bad in (("missing", missing), ("duplicate", duplicate), ("moved", moved)):
                    with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, "trial case"):
                        record.trial_results(bad)

    def test_discord_field_refusals_match_the_recordings(self):
        good = trial_log()
        line = "106 recorded field refusals, 0 different"
        for change in ("", line + "\n" + line, line.replace("106", "105"), line.replace("0 different", "1 different")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "field refusals"):
                record.trial_results(good.replace(line, change))
        self.assertEqual(record.trial_results(good)["discord_refusals"], 106)
        with TemporaryDirectory() as folder, patch.object(record, "ARCHIVES", Path(folder)):
            refusal = {"status": 400, "json": {"error": {"code": "VALIDATION_ERROR"}}}
            step = {"responses": [refusal, {"status": 400}, refusal, {"status": 401}]}
            data = gzip.compress(json.dumps({"steps": [step]}).encode())
            for name in ("discord-one", "discord-two", "push-one"):
                (Path(folder) / (name + ".json.gz")).write_bytes(data)
            with self.assertRaisesRegex(ValueError, "field refusals"):
                record.trial_results(good)
            self.assertEqual(record.trial_results(good.replace("106 recorded", "4 recorded"))["discord_refusals"], 4)

    def test_statement_counts_are_those_of_the_documents(self):
        good = trial_log()
        self.assertEqual(record.trial_results(good)["statements"], stated())
        # One of statements.py, one of near.py and the one of both.
        for label in ("explore", "expedition 64", "boss 40"):
            total, waits, *others = stated()[label]
            row, more, longer = ("| " + " | ".join(map(str, [label, *numbers, *others])) + " |"
                                 for numbers in ((total, waits), (total + 1, waits), (total, waits + 1)))
            for change in ("", more, longer, row + "\n" + row):
                with self.subTest(row=row, change=change), self.assertRaises(ValueError):
                    record.trial_results(good.replace(row, change, 1))

    def test_first_page(self):
        text = "\n".join(BOOTSTRAP)
        self.assertEqual(record.bootstrap_results(text), self.base["bootstrap"])
        for line in BOOTSTRAP:
            for change in ("", line + "\n" + line):
                with self.subTest(line=line, change=change), self.assertRaises(ValueError):
                    record.bootstrap_results(text.replace(line, change))
        with self.assertRaisesRegex(ValueError, "first page"):
            record.bootstrap_results(text.replace("87 public", "86 public", 1))

    def test_browser_sample(self):
        text = check.render(self.base, {})
        self.assertIn("87 steps and 80 checks", text)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            record.save(folder / "journey.json", [dict(number="01", name="page", ok=True)])
            record.save(folder / "checks.json", [dict(what="note"), dict(what="price", ok=True)])
            self.assertEqual(record.browser_checks(folder), ([("01", "page")], ["price"]))
            for name in ("journey", "checks"):
                record.save(folder / (name + ".json"), [dict(number="01", name="page", what="price", ok=False)])
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "failed website"):
                    record.browser_checks(folder)
                record.save(folder / (name + ".json"), [dict(number="01", name="page", what="price", ok=True)])

    def test_core_results_belong_to_each_case(self):
        good = trial_log()
        core = record.trial_results(good)["core"]
        self.assertEqual(core["cut_ms"], {"before": 75, "after": 75, "late": 75})
        self.assertEqual((core["other_actions"], core["slowest_ms"], core["unknown_seconds"]), (50, 106, 15))
        self.assertEqual((core["ended"], core["saved"], core["asked"]), (22, 1290, 1291))
        for lines in CORE.values():
            for line in lines:
                with self.subTest(line=line), self.assertRaisesRegex(ValueError, "core"):
                    record.trial_results(good.replace(line + "\n", ""))
        # Both check.py and hosted.py run a case named outage.
        outage, = CORE["outage"]
        hosted = good.index("BEGIN hosted.py ./online")
        misplaced = good[:hosted].replace(outage, "") + good[hosted:].replace("ok outage", outage + "\nok outage", 1)
        cut = CORE["lost"][-1]
        for bad in (misplaced, good.replace(cut, cut + "\n" + cut), good.replace("cut late", "cut before"),
                    good.replace("cut late", "cut after").replace("cut after", "cut late", 1),
                    good.replace(cut, "").replace("ok alone", cut + "\nok alone")):
            with self.assertRaisesRegex(ValueError, "core"):
                record.trial_results(bad)

    def test_office_trial_evidence(self):
        good = trial_log()
        locked = "all blocked, expedition lock observed, statements 14"
        wheel = "3000 winners, only new peaks unlock, statements 24 seconds 2.4"
        for line in (locked, wheel):
            for replacement in ("", line + "\n" + line):
                with self.subTest(line=line, replacement=replacement), self.assertRaises(ValueError):
                    record.trial_results(good.replace(line, replacement))
        swapped = good.replace(locked, "placeholder").replace(wheel, locked).replace("placeholder", wheel)
        with self.assertRaises(ValueError):
            record.trial_results(swapped)
        for old, new in (("'merged': 0", "'merged': 1"), ("1 characters remaining", "2 characters remaining"),
                         ("'t', 't', 't'", "'t', 'f', 't'"), ("delayed merge 200", "delayed merge 503")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                record.delayed_merge(good.replace(old, new))

    def test_jobs_requires_retention(self):
        line = "ok expired and live fight sessions, loot, attempts, cooldowns and latency retention"
        good = trial_log()
        self.assertEqual(good.count(line), 1)
        missing = good.replace(line, "")
        for bad in (missing, good.replace(line, line + "\n" + line),
                    missing.replace("PASS hall.py", line + "\nPASS hall.py")):
            with self.assertRaisesRegex(ValueError, "retention"):
                record.trial_results(bad)

    def test_recovery_evidence_belongs_to_each_command(self):
        good = trial_log()
        self.assertEqual(record.trial_results(good)["recovery"], RECOVERY)
        for cmd, lines in RECOVERY.items():
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError, "recovery"):
                record.trial_results(good.replace(lines[-1], ""))
        cut = "late COMMIT, one receipt, 250 turns spent, 20 XP granted"
        for bad in (good.replace(cut, cut + "\n" + cut),
                    good.replace(cut, "").replace("BEGIN world.py lost", "BEGIN world.py lost\n" + cut)):
            with self.assertRaisesRegex(ValueError, "recovery"):
                record.trial_results(bad)
        with self.assertRaisesRegex(ValueError, "backlog"):
            record.trial_results(good.replace("free characters merged 10 remaining 40 seconds 0.25", ""))

    def test_the_report_names_checks_that_run(self):
        text = (record.HERE / "REPORT.in.md").read_text(encoding="utf8")
        ran = {run.split()[0] for run in trials()}
        for names, file in re.findall(r"((?:`\w+` (?:and|in) )*)\[`(\w+[.]py)`\]", text):
            self.assertIn(file, ran)
            source = (REALM / "online/trial" / file).read_text(encoding="utf8")
            for name in re.findall(r"`(\w+)`", names):
                self.assertRegex(source, rf'(?m)^def {name}\(|"{name}": ')
                # Something else in the file has to name the function too.
                self.assertRegex(re.sub(rf"(?m)^def {name}\(", "", source), rf"\b{name}\b")
        for names in re.findall(r"Suites? (`\w+`(?: and `\w+`)?)", text):
            for name in re.findall(r"`(\w+)`", names):
                self.assertIn(name, self.base["suites"])

    def test_no_page_has_an_unfilled_gap(self):
        pages = [check.ROOT / "README.md", *(page for folder in ("online", "realm") for page in (check.ROOT / folder).rglob("*.md"))]
        for page in pages:
            if not page.name.endswith(".in.md"):
                self.assertNotIn("@@", page.read_text(encoding="utf8"), page.relative_to(check.ROOT).as_posix())

    def test_speed_tests_of_no_program_or_of_several_are_refused(self):
        for programs in ([None], ["a", "b"], ["a", None, "b"]):
            runs = iter([{"servers": {"candidate": {"sha256": one}} if one else {"original": {}}} for one in programs])
            with self.subTest(programs), patch.object(check, "read", lambda path: next(runs, {"servers": {}})):
                with self.assertRaisesRegex(ValueError, "speed tests of no program or of several"):
                    check.measured("a")

    def test_complete_report(self):
        self.assertEqual(self.base["bot"], steps.bot_catalogue())
        groups = expected()
        replay = {name: dict(steps=item["steps"], fields=0, changed=0)
                  for name, item in (self.base["suites"] | self.base["later"]).items()}
        for group in groups:
            entry = replay[group["suite"]]
            entry["changed"] += bool(group["fields"])
            entry["fields"] += len(group["fields"])
        sizes = dict(online=9950456, standstill=9940000, discordbot=2233445, botstandstill=2345678)
        proof = dict(tests=record.test_labels(), axioms=[], programs=PROGRAMS, bytes=sizes,
                     seconds=5400, earlier_results=False)
        fake = {"sources": self.base["client"], "prove": proof,
                "trials": record.trial_results(trial_log()),
                "compare": dict(api=3, generated=6, live=5, letters=4, routes=self.base["routes"], state=5, deferred=4, unreadable=1,
                                routed=sum(s["requests"] for s in self.base["suites"].values()) - 9,
                                **{name: row["rows"] for name, row in record.rule_records().items()}),
                "replay": replay, "bot": steps.bot_catalogue(), "faults": self.base["plan"]}
        entries = {k: record.seal(dict(input="test", log="0"*64, result=v), runs=1, failed=[]) for k, v in fake.items()}
        entries["trials"] = record.seal(entries["trials"], runs=3, failed=["1"*64])
        for step in WITH_POSTGRES:
            entries[step] = record.seal(entries[step], image=IMAGE, programs=PROGRAMS)

        def seal(step):
            entries[step] = record.seal(entries[step])

        check.validate(entries, self.base, "test")
        report = check.render(self.base, entries)
        self.assertNotIn(check.PENDING, report)
        self.assertIn("`sources` 1, `prove` 1, `compare` 1, `trials` 3 (1 failed), `replay` 1, `bot` 1, `faults` 1.", report)
        self.assertIn("`discordbot` with 2,233,445 bytes", report)
        self.assertIn("`botstandstill` with 2,345,678 bytes", report)
        self.assertIn("bash scripts/verify-server.sh bot", report)
        self.assertIn("72 suites", report)
        self.assertIn("106 recorded field refusals", report)
        self.assertIn("666 pure calls", report)
        self.assertIn("166 paired steps", report)
        self.assertIn("named changes in 5 steps of `pair-notices` and `pair-trouble`", report)
        old = {k: v for k, v in entries.items() if k != "bot"}
        with self.assertRaisesRegex(ValueError, "incomplete release"):
            check.validate(old, self.base, "test")
        for bad in ({}, dict(fake["bot"], start={"steps": 1}), dict(fake["bot"], extra={"calls": 5}),
                    {**fake["bot"], "pair-notices": {"steps": 30}},
                    {**fake["bot"], "pair-trouble": {"steps": 13}},
                    {**fake["bot"], "pair-trouble": {"steps": 13, "named": 3}}):
            with patch.dict(entries, bot=record.seal(entries["bot"], result=bad)), self.assertRaisesRegex(ValueError, "bot"):
                check.validate(entries, self.base, "test")
        old_programs = {k: v for k, v in PROGRAMS.items() if "bot" not in k}
        with patch.dict(proof, programs=old_programs), self.assertRaisesRegex(ValueError, "missing program"):
            seal("prove")
            check.validate(entries, self.base, "test")
        seal("prove")
        with patch.dict(fake["trials"], discord_refusals=105):
            seal("trials")
            with self.assertRaisesRegex(ValueError, "field refusals"):
                check.validate(entries, self.base, "test")
        seal("trials")
        for invalid in ("", "sha256:", "sha256:" + "x"*64, "a"*64):
            shared = {k: record.seal(entries[k], image=invalid) for k in WITH_POSTGRES}
            with self.subTest(image=invalid), patch.dict(entries, shared), self.assertRaisesRegex(ValueError, "image"):
                check.validate(entries, self.base, "test")
        trial = fake["trials"]
        pages, *_, weekly, end = trial["scale"]
        for row, change in ((trial["load"][1], dict(p95=-1)), (trial["load"][0], dict(p50=True)),
                            (pages, dict(summary_ms=[-50, 1])), (pages, dict(summary_ms=[1])),
                            (weekly, dict(weekly_seconds=[-1, 0])), (end, dict(seconds=[0, -1]))):
            with self.subTest(change=change), patch.dict(row, change), self.assertRaises(ValueError):
                seal("trials")
                check.validate(entries, self.base, "test")
        seal("trials")
        self.assertIn(f"`{IMAGE}`", report)
        self.assertIn("took 5,400 seconds in an empty folder.\nIts programs `online` with 9,950,456 bytes", report)
        self.assertIn("used another build of `standstill`.", report)
        self.assertIn("It has another SHA-256 than\nthe program of the trials.", report)
        with patch.dict(proof, programs=dict(PROGRAMS, online=check.EVENING)):
            self.assertIn("It has the same SHA-256 as\nthe program of the trials.", check.render(self.base, entries))
        run = check.read(check.ROOT / "online/reference/measurements/people/whole-1/run.json")
        self.assertEqual(check.measured(run["servers"]["candidate"]["sha256"]), "the same")
        with patch.dict(proof, earlier_results=True):
            self.assertIn("took 5,400 seconds in a folder with results of earlier builds", check.render(self.base, entries))
        for changes in (dict(seconds=0), dict(seconds=None), dict(earlier_results=None), dict(bytes={}),
                        dict(bytes=dict(online=0, standstill=1))):
            with self.subTest(changes=changes), patch.dict(proof, changes):
                seal("prove")
                with self.assertRaisesRegex(ValueError, "incomplete build"):
                    check.validate(entries, self.base, "test")
        seal("prove")
        for step in WITH_POSTGRES:
            for changes in (dict(image="sha256:" + "d"*64), dict(programs=dict(PROGRAMS, online="d"*64))):
                with self.subTest(step=step, changes=changes), patch.dict(entries, {step: record.seal(entries[step], **changes)}), \
                        self.assertRaisesRegex(ValueError, "other programs|another PostgreSQL image"):
                    check.validate(entries, self.base, "test")
        equal = sum(replay[name]["steps"] - replay[name]["changed"] for name in self.base["suites"])
        self.assertIn(f"In the replay {equal} steps match completely.", report)
        # Two later versions lack the gear of the opponent, in seven duels. Four fill the chests of camps by the original's rule.
        later = self.base["later"]
        self.assertEqual({name: replay[name]["changed"] for name in later},
                         {"later-announced": 16, "later-attributes": 5, "later-bonuses": 0, "later-chests": 0, "later-companions": 0,
                          "later-costs": 11, "later-dungeon": 0, "later-dungeon-attributes": 0, "later-jewellery": 0, "later-raid-sets": 0,
                          "later-scenes": 6})
        steps_of_later = sum(case["steps"] for case in later.values())
        self.assertIn(f"Of their {steps_of_later} steps {steps_of_later - 38} match completely", report)
        self.assertIn("The other 38 have two reasons.", report)
        self.assertIn("steps, and 993 more for the [later versions](#shared-numbers)", report)
        for name in later:
            more = {key: replay[name][key] + 1 for key in ("fields", "changed")}
            with self.subTest(name=name), patch.dict(replay, {name: replay[name] | more}):
                seal("replay")
                with self.assertRaisesRegex(ValueError, "extra difference"):
                    check.validate(entries, self.base, "test")
        # The second race of the casino leaves no difference when the bets are stored in the other order.
        casino = dict(replay["casino"], fields=replay["casino"]["fields"] - 6, changed=1, other_order=["stored bets"])
        with patch.dict(replay, casino=casino):
            seal("replay")
            check.validate(entries, self.base, "test")
            self.assertIn(f"In the replay {equal + 1} steps match completely.", check.render(self.base, entries))
        seal("replay")
        self.assertIn("another completed 50 actions. The slowest took about 106 ms", report)
        self.assertIn("unknown result after about 15 seconds", report)
        self.assertIn("ended 22 connections in five cuts. 1,290 of the actions", report)
        self.assertIn("ran 14 statements", report)
        self.assertIn("paying 3,000 winners\ntook 24 statements and 2.4 seconds", report)
        for section, key, bad in (("bootstrap", "zones", 8), ("bootstrap", "visible", 199), ("bootstrap", "projections", {}),
                                  ("backlog", "blocked_statements", 30), ("backlog", "blocked_statements", 0),
                                  ("roulette", "statements", 40), ("roulette", "winners", 2999),
                                  ("delayed_merge", "seconds", 5), ("delayed_merge", "merged", 1)):
            with self.subTest(section=section, key=key, bad=bad), patch.dict(fake["trials"][section], {key: bad}):
                seal("trials")
                with self.assertRaisesRegex(ValueError, "first page|blocked merge|roulette|admission delay"):
                    check.validate(entries, self.base, "test")
        core = fake["trials"]["core"]
        for key, value in (("other_actions", 49), ("unknown_seconds", 1), ("cut_ms", {"late": 16}),
                           ("ended", 4), ("asked", 999), ("saved", 1286), ("saved", 1292)):
            with self.subTest(key=key), patch.dict(core, {key: value}):
                seal("trials")
                with self.assertRaisesRegex(ValueError, "core trial"):
                    check.validate(entries, self.base, "test")
        with patch.dict(fake["trials"]["statements"], {"explore": [72, 5, 70, 247]}):
            seal("trials")
            with self.assertRaisesRegex(ValueError, "STATEMENTS.md"):
                check.validate(entries, self.base, "test")
        seal("trials")
        for changes in (dict(runs=1), dict(failed=["1"*64]*3), dict(failed=["none"])):
            with self.subTest(changes=changes), patch.dict(entries, trials=record.seal(entries["trials"], **changes)), \
                    self.assertRaisesRegex(ValueError, "number of runs"):
                check.validate(entries, self.base, "test")
        with patch.dict(entries["trials"], runs=2), self.assertRaisesRegex(ValueError, "altered trials"):
            check.validate(entries, self.base, "test")
        with self.assertRaisesRegex(ValueError, "report differs"):
            check.check_report(report.replace("22 requests", "23 requests"), self.base, entries)
        with self.assertRaisesRegex(ValueError, "stale"):
            check.validate(entries, self.base, "other")
        for change in (dict(deferred=3), dict(state=2, routed=fake["compare"]["routed"] + 3)):
            with patch.dict(fake["compare"], change), self.assertRaisesRegex(ValueError, "incomplete comparison"):
                seal("compare")
                check.validate(entries, self.base, "test")
        seal("compare")
        fake["compare"]["api"] += 1
        with self.assertRaisesRegex(ValueError, "altered compare"):
            check.validate(entries, self.base, "test")
        fake["compare"]["api"] -= 1
        fake["compare"]["routed"] -= 1
        seal("compare")
        with self.assertRaisesRegex(ValueError, "incomplete comparison"):
            check.validate(entries, self.base, "test")
        fake["compare"]["routed"] += 1
        seal("compare")
        merge = fake["trials"]["merge"]
        first = merge.pop(0)
        seal("trials")
        with self.assertRaisesRegex(ValueError, "season merge"):
            check.validate(entries, self.base, "test")
        merge.insert(0, first)
        queue = fake["trials"]["backlog"]
        queue["portions"][0]["left"] += 1
        seal("trials")
        with self.assertRaisesRegex(ValueError, "inconsistent season merge"):
            check.validate(entries, self.base, "test")
        queue["portions"][0]["left"] -= 1
        seal("trials")
        del replay["guards"]
        seal("replay")
        with self.assertRaisesRegex(ValueError, "missing suite"):
            check.validate(entries, self.base, "test")


if __name__ == "__main__":
    unittest.main()
