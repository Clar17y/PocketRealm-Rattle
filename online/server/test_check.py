"""Regression tests use short invented logs and the real exception inventory."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check
import controls
import record
from steps import RESULTS, expected, named, read, trials


class Records(unittest.TestCase):
    def setUp(self):
        self.base = read(RESULTS / "baseline.json")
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
            check.check_report(text.replace("56 suites", "55 suites"), self.base, {})

    def test_missing_suite(self):
        self.assertEqual(len(record.replay(self.lines, self.groups, self.suites)), 2)
        with self.assertRaisesRegex(ValueError, "missing suite"):
            record.replay(self.lines[:1] + self.lines[2:], self.groups, self.suites)
        with self.assertRaisesRegex(ValueError, "wrong step count"):
            record.replay([self.lines[0].replace("40 steps", "39 steps"), *self.lines[1:]], self.groups, self.suites)

    def test_extra_difference(self):
        self.lines[0] = self.lines[0].replace("6 differences", "7 differences")
        self.lines.append(json.dumps(dict(suite="outside", case="link", path="/link/responses/0/json/new", expected=0, actual=1)))
        with self.assertRaisesRegex(ValueError, "unnamed"):
            record.replay(self.lines, self.groups, self.suites)

    def test_replaced_and_repeated(self):
        for entry in (json.dumps(dict(named.decode(self.lines[2]), actual=409)), self.lines[3]):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, "exceptions changed"):
                record.replay([*self.lines[:2], entry, *self.lines[3:]], self.groups, self.suites)

    def test_controls(self):
        plan = controls.plan()
        self.assertEqual(self.base["plan"], plan)
        self.assertEqual(plan["harmless"], sorted(plan["harmless"], key=lambda c: c + "/BUILD.bazel"))
        log = ["harmless " + package for package in plan["harmless"]]
        log += ["refused " + " ".join(name.rsplit("/", 1)) for name in plan["proof"]]
        log += [f"{fault} detected by {case}" for fault, case in plan["check.py"].items()]
        log += ["letter detected by deferred refusal"]
        log += [f"caught {key} 1" for key in plan["storm.py"]]
        self.assertEqual(record.faults("\n".join(log)), plan)
        with self.assertRaisesRegex(ValueError, "incomplete fault"):
            record.faults("\n".join(log[:-1]))

    def test_wrong_theorem_or_compile_failure(self):
        message = "error executing RattleTheorem\nerror: `rules-level` has goals\n    goal returns-clause-bounded, line 1\n"
        self.assertTrue(controls.rejected(message, "level.bounded"))
        self.assertFalse(controls.rejected(message, "level.exact"))
        self.assertFalse(controls.rejected(message, "other.bounded"))
        self.assertFalse(controls.rejected(message + "error: unrelated\n", "level.bounded"))
        self.assertFalse(controls.rejected(message.replace("RattleTheorem", "Rust"), "level.bounded"))

    def test_build_evidence(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            app = root / "online/app"
            app.mkdir(parents=True)
            for name in ("online", "standstill"):
                (app / name).write_bytes(name.encode())
                (app / (name + ".verdict")).write_bytes(name.encode())
            events = root / "events.json"
            rows = [json.dumps({"id": {"testSummary": {"label": label}}, "testSummary": {"overallStatus": "PASSED"}})
                    for label in record.test_labels()]
            events.write_text("\n".join(rows))
            self.assertEqual(record.proof(events, root)["tests"], record.test_labels())
            axioms = app / "other.verdict.axioms"
            axioms.touch()
            with self.assertRaisesRegex(ValueError, "axioms"):
                record.proof(events, root)
            axioms.unlink()
            (app / "online").write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "verdict mismatch"):
                record.proof(events, root)
            (app / "online").write_bytes(b"online")
            events.write_text("\n".join(rows[1:]))
            with self.assertRaisesRegex(ValueError, "missing"):
                record.proof(events, root)

    def test_reference_only_does_not_count_as_a_comparison(self):
        summary = json.dumps(dict(different=0, routes=246, generated=5, compared=6))
        lines = [summary, "10 native comparisons passed", "2 letters equal to emailService.ts"]
        for n in (3, 4, 5):
            lines.append(json.dumps(dict(compared=True, rows=n)))
        log = "\n".join(lines)
        self.assertEqual(record.comparison(log)["friends"], 5)
        with self.assertRaisesRegex(ValueError, "comparison"):
            record.comparison(log.replace("true", "false", 1))

    def test_complete_report(self):
        groups = expected()
        replay = {name: dict(steps=item["steps"], fields=0, changed=0) for name, item in self.base["suites"].items()}
        for group in groups:
            entry = replay[group["suite"]]
            entry["changed"] += 1
            entry["fields"] += len(group["fields"])
        run = [f"BEGIN {cmd}\nPASS {cmd}" for cmd in trials()]
        for cmd in trials():
            if cmd.startswith("awards_scale.py ") and not cmd.endswith(" end"):
                run += ["weekly job 123 1.2 s", "weekly job 456 3.4 s", "public-summary 64.2 ms"]
            if cmd.endswith(" end"):
                run += ["end 0 remaining 3 seconds 0.2", "end 1 remaining 0 seconds 1.2"]
        run += ["large portion 30 remaining 0 seconds 0.2",
                "| boss 40 | 300 | 294 | 595 |"]
        for players, seed in ((40, 51), (200, 202)):
            run.append(f"seed {seed} players {players} requests 22 max 1.5 events {{}} SIGKILL 2 abandoned 4 faults 0")
        for kind in ("read", "write"):
            run.append(json.dumps(dict(workers=8, kind=kind, p95=3, requests=7, statuses={"200": 7})))
        fake = {"sources": self.base["client"], "prove": dict(tests=record.test_labels(), axioms=[],
                programs={"online": "a"*64, "standstill": "b"*64}), "trials": record.trial_results("\n".join(run)),
                "compare": dict(api=3, generated=6, live=5, letters=4, mail=2, pvp=1, friends=5, routes=self.base["routes"]),
                "replay": replay, "faults": self.base["plan"]}
        entries = {k: dict(input="test", log="0"*64, result=v, checksum=record.checksum(v)) for k, v in fake.items()}
        check.validate(entries, self.base, "test")
        report = check.render(self.base, entries)
        self.assertNotIn("@@", report)
        with self.assertRaisesRegex(ValueError, "report differs"):
            check.check_report(report.replace("22 requests", "23 requests"), self.base, entries)
        with self.assertRaisesRegex(ValueError, "stale"):
            check.validate(entries, self.base, "other")
        fake["compare"]["api"] += 1
        with self.assertRaisesRegex(ValueError, "altered compare"):
            check.validate(entries, self.base, "test")
        fake["compare"]["api"] -= 1
        del replay["guards"]
        entries["replay"]["checksum"] = record.checksum(replay)
        with self.assertRaisesRegex(ValueError, "missing suite"):
            check.validate(entries, self.base, "test")


if __name__ == "__main__":
    unittest.main()
