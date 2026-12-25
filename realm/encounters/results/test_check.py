"""Offline controls for the world boss manifest, six saved observations and the timings."""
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
    from realm.encounters.results import check
    import boss_restart
    import boss_stress
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Encounters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        cls.binaries = dict(zip((*check.PROBES, *check.GAMES), "bcdaaa"))
        observations = {name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                        for name, letter in cls.binaries.items()}
        cls.build = dict(binary_sha256="a"*64, probe_sha256={name: cls.binaries[name]*64 for name in check.PROBES},
                         contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=864, observations=observations, binary_bytes=2345678,
                         native_targets=60, native_tests=710, app_tests=250, added_faults=50, added_witnesses=20,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410,
                                           binary_sha256="a"*64))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.PRIOR), len(check.ADDED), len(sources)), (824, 40, 864))
        for path in (*check.ADDED, "realm/app/src/party.rt", "realm/app/src/state.rt", "realm/http/src/lib.rt",
                     "realm/save/src/lib.rt", "realm/checks/controls.py", "realm/badges/src/lib.rt"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        for path in check.ADDED:
            wrong = {path: "0"*64, **{k: v for k, v in sources.items() if k != path}}
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        probes = self.build["probe_sha256"]
        for change in (dict(contract_commit="f"*40), dict(source_count=824), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="b"*64),
                       dict(verification=dict(self.build["verification"], binary_sha256="b"*64)), dict(probe_sha256=dict(
                           probes, bossloot_replay="b"*64)), dict(probe_sha256=dict(probes, rank_replay="e"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="e"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "boss_restart" if name == "arrival_compare" else "arrival_compare"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
                    check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("mail_restart", {})

    def test_accounting(self):
        rules = read("encounter_replay", check.HERE)
        self.assertEqual(rules["rows"], sum(rules["validByVerb"].values()) + rules["refused"])
        self.assertEqual(rules["rows"], sum(rules["provenance"].values()))
        rounds = read("bossfight_replay", check.HERE)
        self.assertEqual((rounds["actionsExecuted"], len(rounds["counts"])), (50, 67))
        self.assertTrue(all(rounds["counts"].values()))
        fights = read("boss_restart", check.HERE)
        # Eight party sizes share one story.
        self.assertEqual(fights["parties"], len(boss_restart.STORIES) + 7)
        self.assertEqual(set(boss_restart.WRONG) & boss_restart.FREE, set())
        self.assertTrue(all(fights["refused"].values()))
        stress = read("boss_stress", check.HERE)
        self.assertEqual(stress["fighters"], len(boss_stress.FIGHTERS))
        self.assertEqual(stress["storms"], boss_stress.ROUNDS*(boss_stress.STORMS + 1) + 1)
        self.assertEqual(stress["kills_between_files"], boss_stress.CAUGHT*(boss_stress.ROUNDS + 1))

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
            for wrong in changes(read(name, check.HERE)):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, wrong)

    def test_matching_hash_cannot_authorize_private_fields(self):
        for name in check.EXPECTED:
            raw = json.dumps(dict(read(name, check.HERE), csrf=token_hex(32))).encode()
            record = dict(result_sha256=sha256(raw).hexdigest())
            with patch.object(Path, "read_bytes", return_value=raw), self.assertRaises(ValueError) as failure:
                check.recorded.observations(dict(observations={name: record}), check.HERE, check.evidence)
            self.assertTrue(str(failure.exception) == name)

    def test_report_table_and_figures(self):
        def observe(lines, build=self.build):
            with patch.object(Path, "read_text", return_value="\n".join(lines)):
                check.observations(build)

        lines, figures = check.coverage_table(), check.figures(self.build)
        observe(lines + figures)
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                observe(damaged + figures)
        for figure in figures:
            for damaged in (figures + [figure], [f for f in figures if f != figure]):
                with self.subTest(figure=figure), self.assertRaisesRegex(ValueError, "stale figure"):
                    observe(lines + damaged)
        full, builds = self.build["verification"], self.build["successful_builds"]
        changed = [{key: self.build[key]+1} for key in (
            "added_faults", "added_witnesses", "binary_bytes", "native_targets", "native_tests", "app_tests", "source_count")]
        changed += [dict(verification=dict(full, **{key: full[key]+1})) for key in full if key != "binary_sha256"]
        changed += [dict(successful_builds=[dict(builds[0], **change), builds[1]])
                    for change in (dict(revision="3"*40), dict(wall_s=1.6), dict(peak_kib=1))]
        changed += [dict(successful_builds=[builds[0], dict(builds[1], **change)])
                    for change in (dict(revision="3"*40), dict(wall_s=1234.6))]
        for change in changed:
            with self.subTest(keys=list(change)), self.assertRaisesRegex(ValueError, "stale figure"):
                observe(lines + figures, self.build | change)


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        counts = [dict(page=20*n, signup=20*n, round=20, idle_start=20) for n in (1, 8, 32)]
        return dict(binary_sha256="a"*64, repeats=20, rounds_shown=10, sizes=[
            dict(fighters=n, saves_sha256=str(i)*64, counts=c, samples_ns={k: [next(time) for _ in range(v)] for k, v in c.items()})
            for i, (n, c) in enumerate(zip((1, 8, 32), counts))])

    def test_workload(self):
        self.assertEqual((check.bench.SIZES, check.bench.SHOWN, check.bench.REPEATS), ((1, 8, 32), 10, 20))
        self.assertEqual(check.validate(self.recording()), ("a"*64, ["0"*64, "1"*64, "2"*64]))

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, changes in (
                (run, dict(binary_sha256="bad", repeats=19, rounds_shown=9, sizes=run["sizes"][::-1])),
                (run, dict(repeats=True, sizes=run["sizes"][:2], extra=1)),
                (size, dict(fighters=9, saves_sha256="bad", counts=dict(size["counts"], page=161), samples_ns=[])),
                (size, dict(fighters=8.0, counts={}, samples_ns=dict(samples, extra=[1]), csrf=token_hex(32))),
                (samples, dict(page=samples["page"][1:], signup=samples["page"] * 2, round=[0]*20, idle_start=[1.5]*20)),
                (samples, dict(page=[True]*160, signup=[2**63]*160, round=["1"]*20, idle_start=None))):
            for key, value in changes.items():
                with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate timings"):
            check.table(first, repeat)
        for size in repeat["sizes"]:
            for times in size["samples_ns"].values():
                times[0] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2 + 3*len(check.MODES))
        self.assertIn("| Page with ten rounds, 1 fighter (ms) | 20 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        for size in repeat["sizes"]:
            with patch.dict(size, saves_sha256="d"*64), self.assertRaisesRegex(ValueError, "saves on repeat"):
                check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
