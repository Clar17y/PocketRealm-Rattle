"""Offline controls for the standings manifest and three saved observations."""
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.standings.results import check
    import rank_restart
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Standings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        observations = {}
        for name in ("rank_replay", "rank_restart", "arrival_compare"):
            observations[name] = dict(binary_sha256=("b" if name == "rank_replay" else "a")*64,
                                      result_sha256=digest(check.HERE / f"{name}.json"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256={"rank_replay": "b"*64},
                         contract_commit="eaa0cd378920971d6aa3237e43abc2d943154f3d",
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=824, observations=observations, binary_bytes=2345678,
                         native_targets=50, native_tests=610, app_tests=210, added_faults=14, added_witnesses=9,
                         final_check=dict(run="last"),
                         successful_builds=[
                             dict(run="trial-01", revision="1"*40, wall_s=1234.5, peak_kib=7654321),
                             dict(run="last", revision="2"*40, wall_s=12.25, peak_kib=765432)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=310))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.PRIOR), len(check.ADDED), len(sources)), (809, 15, 824))
        self.assertIn("realm/standings/proofs/Invariants.antt", check.ADDED)
        for path in (*check.ADDED, "realm/app/src/party.rt", "realm/app/src/state.rt", "realm/style.css",
                     "realm/save/src/lib.rt", "realm/checks/arrival_compare.py", "realm/checks/friends_bench.py"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        for path in check.ADDED:
            wrong = {path: "0"*64, **{k: v for k, v in sources.items() if k != path}}
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        for change in (dict(contract_commit="f"*40), dict(source_count=809), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256={"mail_replay": "b"*64}),
                       dict(probe_sha256={"rank_replay": "c"*64}), dict(probe_sha256="b"*64)):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                wrong = "a" if name == "rank_replay" else "b"
                with patch.dict(record, binary_sha256=wrong*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "rank_restart" if name == "arrival_compare" else "arrival_compare"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
                    check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("mail_restart", {})

    def test_only_the_measured_game_keeps_its_plan(self):
        run = json.loads((check.HERE / "timing.json").read_bytes())
        check.validate(run)
        with self.assertRaisesRegex(ValueError, "process history"):
            check.validate(dict(run, binary_sha256="f"*64))

    def test_probe_accounting(self):
        data = read("rank_replay", check.HERE)
        # Only the actor without a bestiary record lacks a personal score.
        self.assertEqual(data["serviceScores"], 18*64 - 1)
        # Six category reads, both windows for two orders and two score patterns,
        # then the explicitly filtered social cases.
        self.assertEqual(data["privateBoards"], 3*4 + 2*(4 + 4*4))
        self.assertEqual(data["serviceBoards"], 18*6 + 8*sum((2, 24, 25, 26, 64)) + data["privateBoards"])
        self.assertEqual(data["exactBoards"], 2*(2*data["exactScores"] + 64) + 8)
        boards = data["serviceBoards"] + data["exactBoards"]
        self.assertEqual((data["top"], data["around"]), (boards//2, boards//2))
        self.assertEqual(data["absent"], 1 + 4 + 4*4 + 4)
        self.assertEqual(data["invalidRosters"], 2*(3 + 3 + 4 + 2*(4 + 2 + 1) + 1))
        self.assertEqual(data["rows"], boards + data["serviceScores"] + data["exactScores"]
                         + data["invalidRosters"] + data["invalidMetrics"])

    def test_private_forecasts(self):
        # The campaign has changed since the measured release. Chat keeps its newest record.
        expected = read("rank_restart", check.REALM / "chat/results")
        observed = rank_restart.run(["--reference-only"])
        http = ("letters", "pages", "refused", "socialPages", "stops", "writes")
        self.assertEqual(observed, {**{k: v for k, v in expected.items() if k not in http}, "mode": "reference"})
        phases = rank_restart.plans()
        views = [v for group in phases.values() for v in group]
        defaults = sum(v.path() == "/leaderboard/character_level/party/top" for v in views)
        # Every conflict reads one view before the change and again after the repair.
        self.assertEqual(expected["pages"], len(views) + defaults + 2*expected["stops"])
        self.assertEqual(expected["letters"], len(rank_restart.LETTERS))
        self.assertEqual(phases["refused"], phases["gather"][::2])
        self.assertEqual(phases["restored"], phases["title_restart"])
        self.assertEqual([v.rank for v in phases["combat"][3::4]], [0, 1, 2])
        self.assertEqual([v.score for v in phases["combat"][3::4]], [0, 1, 0])

    def test_changed_observations(self):
        for name in check.EXPECTED:
            data = read(name, check.HERE)
            for key, value in data.items():
                if type(value) is bool:
                    wrong = int(value)
                elif type(value) is int:
                    wrong = value + 1
                elif key.endswith("_sha256"):
                    wrong = "d"*64
                elif key == "negativeControls":
                    wrong = value[::-1]
                else:
                    wrong = {"mode": "reference", "revision": "f"*40}.get(key)
                with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, dict(data, **{key: wrong}))
        replay = read("rank_replay", check.HERE)
        for a, b in (("top", "around"), ("serviceBoards", "exactBoards"), ("offscreen", "absent")):
            with self.subTest(a=a), self.assertRaisesRegex(ValueError, "rank_replay"):
                check.evidence("rank_replay", dict(replay, **{a: replay[a]+1, b: replay[b]-1}))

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
        full = self.build["verification"]
        changes = [dict(self.build, **{key: self.build[key]+1})
                   for key in ("added_faults", "added_witnesses", "binary_bytes", "native_targets",
                               "native_tests", "app_tests", "source_count")]
        changes += [dict(self.build, verification=dict(full, **{key: full[key]+1})) for key in full]
        for run, key, wrong in (("trial-01", "revision", "3"*40), ("trial-01", "wall_s", 1234.6),
                                ("trial-01", "peak_kib", 1), ("last", "revision", "3"*40), ("last", "wall_s", 12.26)):
            changes.append(dict(self.build, successful_builds=[
                dict(row, **{key: wrong}) if row["run"] == run else row for row in self.build["successful_builds"]]))
        for build in changes:
            with self.assertRaisesRegex(ValueError, "stale figure"):
                observe(lines + figures, build)


if __name__ == "__main__":
    unittest.main()
