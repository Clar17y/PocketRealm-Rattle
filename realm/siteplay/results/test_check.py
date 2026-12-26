"""Offline controls for the manifest of the site rooms, three saved observations and the timings."""
from copy import deepcopy
from itertools import count
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.siteplay.results import check
from realm.field.results.check import read
from realm.results.offline import Recorded


class SiteRooms(Recorded, unittest.TestCase):
    check, added = check, 19
    needed = ("realm/app/src/shared_files.rt", "realm/app/src/pvp_ledger.rt", "realm/app/src/world.rt", "realm/app/src/state.rt",
              "realm/app/src/attire.rt", "realm/app/src/event_log.rt", "realm/tactics/src/lib.rt")

    def test_accounting(self):
        rules, _, played = (read(name, check.HERE) for name in (*check.PROBES, *check.GAMES))
        counts = rules["counts"]
        self.assertTrue(rules["compared"] and all(counts.values()) and all(rules["drunk"]))
        self.assertEqual(counts["settled"], counts["cleared"] + counts["defeated"] + counts["bothFell"])
        self.assertEqual(counts["potionReplaced"],
                         sum(n for name, n in counts.items() if name.startswith("replacedBy_")))
        for condition in range(1, 9):
            for result in ("met", "unmet"):
                self.assertIn(f"condition{condition}{result}", counts)
        self.assertGreater(played["rounds"], played["fights"])
        self.assertGreater(played["starts"], played["rounds"])
        self.assertEqual(len(played["passed"]), len(set(played["passed"])))
        self.assertTrue(all(played["damaged"].values()))
        self.assertEqual(set(played["killed"]), {"unfinished", "saved"})
        self.assertTrue(all(n >= 8 for n in played["killed"].values()))

    def test_only_the_pages_of_the_earlier_path_changed(self):
        now, before = (read("arrival_compare", check.REALM / area / "results") for area in ("siteplay", "worldevents"))
        self.assertEqual({key for key in now.keys() | before.keys() if now.get(key) != before.get(key)}, {"replay_sha256"})


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        part = lambda rounds, modes: [
            dict(rounds=n, record_bytes=1000 + n, saves_sha256=f"{i}"*64, samples_ns={mode: [next(time) for _ in range(20)] for mode in modes})
            for i, n in enumerate(rounds)]
        return dict(binary_sha256="a"*64, repeats=20, fights=part((1, 10, 100, 998), check.MODES),
                    ends=part((100, 1000), check.AFTER))

    def test_workload(self):
        self.assertEqual((check.bench.ROUNDS, check.bench.LIMIT, check.bench.REPEATS), ((1, 10, 100, 998), 1000, 20))
        binary, saves = check.validate(self.recording())
        self.assertEqual((binary, [n for n, *_ in saves]), ("a"*64, [1, 10, 100, 998, 100, 1000]))

    def test_timing_mutations(self):
        run = self.recording()
        fight, end = run["fights"][1], run["ends"][1]
        samples = fight["samples_ns"]
        for target, wrong in (
                (run, dict(binary_sha256="bad", repeats=19, fights=run["fights"][::-1], ends=run["ends"][::-1])),
                (run, dict(repeats=True, fights=run["fights"][:3], ends=run["ends"][:1], extra=1)),
                (fight, dict(rounds=11, record_bytes=0, saves_sha256="bad", samples_ns=[])),
                (fight, dict(rounds=10.0, record_bytes=True, samples_ns=dict(samples, extra=[1]), csrf=token_hex(32))),
                (end, dict(rounds=100, samples_ns=samples)),
                (samples, dict(first=samples["first"][1:], page=samples["page"]*2, action=[0]*20)),
                (samples, dict(first=[1.5]*20, page=[2**63]*20, action=None))):
            for key, value in wrong.items():
                with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate timings"):
            check.table(first, repeat)
        for fight in (*repeat["fights"], *repeat["ends"]):
            for times in fight["samples_ns"].values():
                times[0] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2 + 4*len(check.MODES) + 2*len(check.AFTER))
        self.assertIn("| First page after a start, 1 round before it (ms) | 20 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        for fight in (*repeat["fights"], *repeat["ends"]):
            for wrong in (dict(saves_sha256="d"*64), dict(record_bytes=1)):
                with patch.dict(fight, wrong), self.assertRaisesRegex(ValueError, "saves on repeat"):
                    check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
