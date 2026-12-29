"""Offline controls for the seasons' manifest, two saved observations and the timings."""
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
    from realm.seasons.results import check
from realm.field.results.check import read
from realm.results.offline import Recorded


class Seasons(Recorded, unittest.TestCase):
    check, added = check, len(check.LIBRARY) + 16
    needed = ("realm/app/src/shared_files.rt", "realm/app/src/party.rt", "realm/app/src/pvp_ledger.rt", "realm/app/src/rankings.rt",
              "realm/app/src/account_store.rt", "realm/save/src/lib.rt", "realm/badges/src/lib.rt", "realm/standings/src/lib.rt")

    def setUp(self):
        # These tests invent the build and the report. `Release` compares the record with the saved ones.
        self.enterContext(patch.object(check.release, "tie"))

    def test_accounting(self):
        rules, played = (read(name, check.HERE) for name in (*check.PROBES, *check.GAMES))
        self.assertEqual(rules["probe"], "equal")
        self.assertTrue(all(n > 0 for n in rules["coverage"].values()))
        self.assertEqual(len(set(rules["negativeControls"])), len(rules["negativeControls"]))
        self.assertTrue(all(type(n) is int and n > 0 for name, n in played.items() if name != "saves_sha256"))
        # Every step of the host writes at least the file of the seasons.
        self.assertGreater(played["stops"], played["steps"])
        self.assertLess(played["lostNotices"], played["stops"])
        self.assertGreater(played["revisions"], played["steps"])


class Release(unittest.TestCase):
    def test_record(self):
        # The Friends tests cover the rules that every release record shares.
        build, raw = read("build", check.HERE), (check.HERE / "release.json").read_bytes()
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        record = check.release.tie(raw, check.RELEASE, build, report)
        self.assertGreater(len(record["changed_source_sha256"]), 50)
        check.observations(build)
        with patch.object(check, "RELEASE", "0"*64), self.assertRaisesRegex(ValueError, "release record"):
            check.observations(build)
        name = "realm/app/src/notices.rt"
        for change, label in (
                (dict(binary_sha256=build["binary_sha256"]), "measured program"),
                (dict(changed_source_sha256={name: build["source_sha256"][name]}), "changed inputs"),
                (dict(replay_sha256=record["replay_sha256"] | {"season_restart": "a"*64}), "release season_restart"),
                (dict(app_tests=1), "lacks 1 application tests")):
            damaged = json.dumps(record | change).encode()
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, label):
                check.release.tie(damaged, sha256(damaged).hexdigest(), build, report)
        for old, new, label in ((name, "another.rt", "lacks `realm/app/src/notices.rt`"),
                                (record["release_revision"], "0"*40, "lacks .merged game")):
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, label):
                check.release.tie(raw, check.RELEASE, build, report.replace(old, new))


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        return dict(binary_sha256="a"*64, repeats=20, sizes=[
            dict(members=n, record_bytes=900*n, saves_sha256=str(i)*64,
                 samples_ns={mode: [next(time) for _ in range(20)] for mode in check.MODES})
            for i, n in enumerate((2, 8, 32))])

    def test_workload(self):
        self.assertEqual((check.bench.SIZES, check.bench.REPEATS), ((2, 8, 32), 20))
        binary, sizes = check.validate(self.recording())
        self.assertEqual((binary, [size["saves_sha256"] for size in sizes]), ("a"*64, ["0"*64, "1"*64, "2"*64]))

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, wrong in (
                (run, dict(binary_sha256="bad", repeats=19, sizes=run["sizes"][::-1])),
                (run, dict(repeats=True, sizes=run["sizes"][:2], extra=1)),
                (size, dict(members=9, record_bytes=0, saves_sha256="bad", samples_ns=[])),
                (size, dict(members=8.0, record_bytes=True, samples_ns=dict(samples, extra=[1]), csrf=token_hex(32))),
                (samples, dict(start=samples["start"][1:], board=samples["board"]*2, switch=[0]*20, week=[1.5]*20)),
                (samples, dict(start=[True]*20, board=[2**63]*20, switch=["1"]*20, merge=None))):
            for key, value in wrong.items():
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
        self.assertIn("| Start of the game, 2 members (ms) | 20 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        for size in repeat["sizes"]:
            for wrong in (dict(saves_sha256="d"*64), dict(record_bytes=1)):
                with patch.dict(size, wrong), self.assertRaisesRegex(ValueError, "saves on repeat"):
                    check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
