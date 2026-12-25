"""Offline controls for the guild manifest, seven saved observations and the timings."""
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
    from realm.guilds.results import check
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Guilds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        cls.binaries = dict(zip((*check.PROBES, *check.GAMES), "bcdefaa"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256={name: cls.binaries[name]*64 for name in check.PROBES},
                         contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, letter in cls.binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=99, added_witnesses=33,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.ADDED), len(sources)), (39, len(check.PRIOR) + 39))
        for path in (*check.ADDED, "realm/app/src/party.rt", "realm/app/src/bosses.rt", "realm/app/src/account_store.rt",
                     "realm/save/src/lib.rt", "realm/tokens/src/lib.rt", "realm/checks/friend_restart.py"):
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
                       dict(probe_sha256=dict(probes, guildworks_replay="b"*64)),
                       dict(probe_sha256=dict(probes, rank_replay="9"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="9"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "guild_restart" if name == "guild_stress" else "guild_stress"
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
        reports = {name: read(name, check.HERE) for name in check.PROBES}
        self.assertTrue(all(report["compared"] for report in reports.values()))
        for name in check.PROBES[:3]:
            report, source = reports[name], (check.REALM / f"checks/{name}.mjs").read_text(encoding="utf-8")
            self.assertTrue(all(report[stream] in source for stream in ("input_sha256", "output_sha256")))
            self.assertEqual(len(set(report["negativeControls"])), len(report["negativeControls"]))
            self.assertTrue(all(n > 0 for n in report["coverage"].values()))
            self.assertEqual(report["source_sha256"], reports["guild_replay"]["source_sha256"])
        for name in check.PROBES[:2]:
            self.assertEqual(sum(reports[name]["coverage"].values()), reports[name]["rows"])
        # 41 groups play, somebody looks at all three lists at once, and each item is asked for once.
        whole = reports["guildhall_replay"]["coverage"]
        self.assertEqual(sum(check.acts(whole)) + whole["lists"] // 3 + whole["materials"] + whole["other items"] + 41,
                         reports["guildhall_replay"]["rows"])
        self.assertEqual(whole["lists"] % 3, 0)
        # Every act also succeeds in these histories, except the expensive change to another path.
        verbs = {name.removesuffix(" refused") for name in whole if name.removesuffix(" refused").isupper()}
        self.assertEqual(verbs - whole.keys(), {"CHANGE"})
        fights, trips = reports["guild_fight_replay"]["counts"], reports["guild_gather_replay"]["counts"]
        self.assertEqual(fights["hunts"] + fights["journeys"] + fights["explorations"], reports["guild_fight_replay"]["rows"])
        self.assertTrue(all(n > 0 for n in (*fights.values(), *trips.values())))

    def test_the_campaign_reports_hold_only_counts(self):
        played, storms = (read(name, check.HERE) for name in check.GAMES)
        self.assertIs(played.pop("http"), True)
        self.assertRegex(played.pop("damaged_sha256"), "^[0-9a-f]{64}$")
        self.assertTrue(all(type(value) is int and value > 0 for value in (*played.values(), *storms.values())))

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
        counts = {n: dict.fromkeys(check.MODES, 20) | dict.fromkeys(("page", "trip", "plain_trip"), 20*n) for n in (2, 16, 64)}
        return dict(binary_sha256="a"*64, repeats=20, sizes=[
            dict(members=n, saves_sha256=str(i)*64, counts=counts[n],
                 samples_ns={mode: [next(time) for _ in range(size)] for mode, size in counts[n].items()})
            for i, n in enumerate(counts)])

    def test_workload(self):
        bench = check.bench
        self.assertEqual((bench.SIZES, bench.REPEATS), ((2, 16, 64), 20))
        self.assertEqual(check.validate(self.recording()), ("a"*64, [str(i)*64 for i in range(3)]))

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, changes in (
                (run, dict(binary_sha256="bad", repeats=19, sizes=run["sizes"][::-1], extra=1)),
                (run, dict(repeats=True, sizes=run["sizes"][:2])),
                (size, dict(members=17, saves_sha256="bad", counts={}, samples_ns=[], csrf=token_hex(32))),
                (size, dict(members=16.0, counts=dict(size["counts"], page=20), samples_ns=dict(samples, extra=[1]))),
                (samples, dict(page=samples["page"][1:], trip=samples["trip"]*2, start=[0]*20, decision=[1.5]*20)),
                (samples, dict(page=[True]*320, start=[2**63]*20, plain_start=["1"]*20, plain_trip=None, extra=[1]*20))):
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
        self.assertIn("| Guild page, 2 members (ms) | 40 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        # One set of equal samples is enough to refuse the second run.
        with patch.dict(repeat["sizes"][2]["samples_ns"], start=first["sizes"][2]["samples_ns"]["start"]):
            with self.assertRaisesRegex(ValueError, "duplicate timings"):
                check.table(first, repeat)
        with patch.dict(repeat["sizes"][0], saves_sha256="d"*64), self.assertRaisesRegex(ValueError, "saves on repeat"):
            check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
