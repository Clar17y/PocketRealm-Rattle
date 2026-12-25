"""Offline controls for the world event manifest, four saved observations and the timings."""
from copy import deepcopy
from hashlib import sha256
from itertools import count
import json
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.worldevents.results import check
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Events(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        cls.binaries = dict(zip((*check.PROBES, *check.GAMES), "bcaa"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256={name: cls.binaries[name]*64 for name in check.PROBES},
                         contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, letter in cls.binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=34, added_witnesses=13,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.ADDED), len(sources)), (22, len(check.PRIOR) + 22))
        for path in (*check.ADDED, "events/src/lib.rt", "realm/app/src/party.rt", "realm/app/src/bosses.rt",
                     "realm/app/src/account_store.rt", "realm/save/src/lib.rt", "realm/checks/arena-reference.mjs"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        for path in check.ADDED:
            wrong = {path: "0"*64, **{k: v for k, v in sources.items() if k != path}}
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        # Another area of the same release adds a file, and the count has to follow.
        with patch.dict(sources, {"other.rt": "1"*64}):
            check.verify_build(dict(self.build, source_count=len(sources)))
            with self.assertRaisesRegex(ValueError, "inputs"):
                check.verify_build(self.build)
        probes = self.build["probe_sha256"]
        for change in (dict(contract_commit="f"*40), dict(source_count=887), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="b"*64),
                       dict(probe_sha256=dict(probes, event_effects="b"*64)), dict(probe_sha256=dict(probes, rank_replay="e"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="e"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "event_restart" if name == "arrival_compare" else "arrival_compare"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
                    check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("mail_restart", {})

    def test_changed_observations(self):
        def changes(value):
            """The value with one leaf changed, for each leaf."""
            if isinstance(value, dict):
                for key, item in value.items():
                    for wrong in changes(item):
                        yield value | {key: wrong}
                    yield {k: v for k, v in value.items() if k != key}
            elif isinstance(value, list):
                yield value[::-1] if value != value[::-1] else [*value, None]
            elif isinstance(value, str):
                yield value + "0"
            else:
                yield int(value) if type(value) is bool else value + 1
        for name in check.EXPECTED:
            data = read(name, check.HERE)
            for wrong in (*changes(data), dict(data, csrf=token_hex(32))):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, wrong)

    def test_accounting(self):
        clock, effects = (read(name, check.HERE) for name in check.PROBES)
        for name, report in zip(check.PROBES, (clock, effects)):
            source = (check.REALM / f"checks/{name}.mjs").read_text(encoding="utf-8")
            self.assertTrue(report["compared"])
            self.assertTrue(all(report[stream] in source for stream in ("input_sha256", "output_sha256")))
            self.assertEqual(len(set(report["negativeControls"])), len(report["negativeControls"]))
        self.assertTrue(all(value > 0 for value in (*clock.values(), *effects.values()) if type(value) is int))
        self.assertEqual(clock["source_sha256"], effects["source_sha256"])
        # Both libraries that gather answer for each deposit in the first zone.
        self.assertEqual(effects["rows"] - sum(effects[kind] for kind in ("rolls", "ambushes", "sites", "warriors", "deposits")),
                         3 * 120)
        played = read("event_restart", check.HERE)
        self.assertTrue(all(type(value) is int and value > 0 for value in played.values()))
        # Two members gather two resources in two lands.
        # Four kills on the way and five in the starts that finish a journey.
        self.assertEqual((played["journeys"], played["gathered"], played["kills"]), (3 * 60, 2 * 2 * 2, 4 + 5))

    def test_report_table_and_figures(self):
        # The draft already states what does not depend on the build.
        draft = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        check.check_report(draft, check.statements())
        lines, sentences = check.coverage_table(), check.statements() + check.figures(self.build)

        def observe(text, build=self.build):
            with patch.object(Path, "read_text", return_value="\n".join(text)):
                check.observations(build)
        observe(lines + sentences)
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                observe(damaged + sentences)
        for sentence in sentences:
            for damaged in (sentences + [sentence], [s for s in sentences if s != sentence]):
                with self.subTest(sentence=sentence), self.assertRaisesRegex(ValueError, "stale figure"):
                    observe(lines + damaged)
        full, builds = self.build["verification"], self.build["successful_builds"]
        changed = [{key: self.build[key]+1} for key in (
            "added_faults", "added_witnesses", "binary_bytes", "native_targets", "native_tests", "app_tests", "source_count")]
        changed += [dict(verification=dict(full, **{key: full[key]+1})) for key in full]
        changed += [dict(successful_builds=[dict(builds[0], **change), builds[1]])
                    for change in (dict(revision="3"*40), dict(wall_s=1.6), dict(peak_kib=1))]
        changed += [dict(successful_builds=[builds[0], dict(builds[1], **change)])
                    for change in (dict(revision="3"*40), dict(wall_s=1234.6))]
        for change in changed:
            with self.subTest(keys=list(change)), self.assertRaisesRegex(ValueError, "stale figure"):
                observe(lines + sentences, self.build | change)


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        return dict(binary_sha256="a"*64, repeats=20, pages=5, away=[
            dict(days=days, saves_sha256=str(i)*64, samples_ns={
                mode: [next(time) for _ in range(100 if mode == "page" else 20)] for mode in check.MODES})
            for i, days in enumerate((0, 30, 365))],
            journeys=dict(saves_sha256="3"*64, samples_ns={mode: [next(time) for _ in range(20)] for mode in check.TRIPS}))

    def test_workload(self):
        bench = check.bench
        self.assertEqual((bench.DAYS, bench.PAGES, bench.REPEATS), ((0, 30, 365), 5, 20))
        self.assertEqual(check.validate(self.recording()), ("a"*64, [str(i)*64 for i in range(4)]))
        # Five hours after the first event, between two checks of the clock.
        self.assertEqual((bench.BASE - bench.NOW) // 60_000, 300)
        self.assertNotEqual((bench.BASE - bench.NOW) % 60_000, 0)

    def test_timing_mutations(self):
        run = self.recording()
        span, trips = run["away"][1], run["journeys"]
        samples = span["samples_ns"]
        for target, changes in (
                (run, dict(binary_sha256="bad", repeats=19, pages=4, away=run["away"][::-1], journeys=[])),
                (run, dict(repeats=True, pages=5.0, away=run["away"][:2], extra=1)),
                (span, dict(days=31, saves_sha256="bad", samples_ns=[], csrf=token_hex(32))),
                (span, dict(days=30.0, samples_ns=dict(samples, extra=[1]))),
                (samples, dict(page=samples["page"][1:], action=samples["action"]*2, start=[0]*20)),
                (samples, dict(page=[True]*100, action=[2**63]*20, start=["1"]*20)),
                (samples, dict(page=None, action=[1.5]*20, find=[1]*20)),
                (trips, dict(saves_sha256=None, samples_ns=samples, extra=1)),
                (trips["samples_ns"], dict(find=[1]*19, trip=[-1]*20, page=[1]*20))):
            for key, value in changes.items():
                with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate timings"):
            check.table(first, repeat)
        for group in (*repeat["away"], repeat["journeys"]):
            for times in group["samples_ns"].values():
                times[0] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2 + 3*3 + 2)
        self.assertIn("| World Events page, nothing missed (ms) | 100 | 1.0000 | 1.0001 | 1.0000 | 1.0001 |", lines)
        self.assertTrue(lines[-1].startswith("| Same journey without room for one (ms) | 20 |"))
        # One set of equal samples is enough to refuse the second run.
        with patch.dict(repeat["away"][2]["samples_ns"], start=first["away"][2]["samples_ns"]["start"]):
            with self.assertRaisesRegex(ValueError, "duplicate timings"):
                check.table(first, repeat)
        for group in (*repeat["away"], repeat["journeys"]):
            with patch.dict(group, saves_sha256="d"*64), self.assertRaisesRegex(ValueError, "saves on repeat"):
                check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
