"""Offline controls for the Arena's manifest, two saved observations and the timings."""
from copy import deepcopy
from itertools import count
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.pvp.results import check
from realm.field.results.check import read
from realm.results.offline import Recorded

# Each count names one kind of row. Thirteen rows ask which fights stay and how many pages they fill, and one asks
# about a first attack.
KINDS = ("fights", "settled", "challenges", "clocks", "escapes", "scouts", "reports", "spars", "ladders", "invalid",
         *("saved" + end for end in check.ENDS))
OTHER = 14


class Arena(Recorded, unittest.TestCase):
    check, added = check, 21
    needed = ("realm/app/src/party.rt", "realm/app/src/bosses.rt", "realm/app/src/calendar.rt", "realm/app/src/casino_store.rt",
              "realm/app/src/post_store.rt", "realm/save/src/lib.rt", "realm/tactics/src/lib.rt", "realm/badges/src/lib.rt")

    def test_accounting(self):
        rules, played = (read(name, check.HERE) for name in (*check.PROBES, *check.GAMES))
        source = (check.REALM / "checks/pvp_replay.mjs").read_text(encoding="utf-8")
        self.assertIs(rules["compared"], True)
        self.assertTrue(all(rules[stream] in source for stream in ("input_sha256", "output_sha256")))
        self.assertEqual(len(set(rules["negativeControls"])), len(rules["negativeControls"]))
        self.assertTrue(all(rules[kind] > 0 for kind in KINDS) and all(n > 0 for n in rules["kinds"].values()))
        self.assertEqual(sum(rules[kind] for kind in KINDS) + OTHER, rules["rows"])
        # Whoever loses an own attack gets away.
        self.assertGreaterEqual(rules["savedEscapes"], rules["savedDefeats"])
        self.assertEqual(rules["limitDraws"] + rules["knockoutDraws"], rules["draws"])
        self.assertEqual(rules["attackerFirst"] + rules["defenderFirst"], rules["fights"])
        for record in (rules, played):
            self.assertEqual(record["victories"] + record["defeats"] + record["draws"], record["fights"])
        self.assertTrue(all(type(n) is int and n > 0 for name, n in played.items() if name != "saves_sha256"))
        # A fight can stop after the record and after each of two files, scouting after the record and one file.
        self.assertEqual(played["stops"], 3 * played["decisions"] - played["scouts"])
        self.assertEqual(played["refusedStarts"], 5 * played["decisions"])


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        return dict(binary_sha256="a"*64, repeats=20, sizes=[
            dict(members=n, fights=60*n, record_bytes=9000*n, saves_sha256=str(i)*64,
                 samples_ns={mode: [next(time) for _ in range(20)] for mode in check.MODES})
            for i, n in enumerate((2, 8, 32))])

    def test_workload(self):
        self.assertEqual((check.bench.SIZES, check.bench.REPEATS, check.bench.KEPT), ((2, 8, 32), 20, 100))
        binary, sizes = check.validate(self.recording())
        self.assertEqual((binary, [size["saves_sha256"] for size in sizes]), ("a"*64, ["0"*64, "1"*64, "2"*64]))

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, wrong in (
                (run, dict(binary_sha256="bad", repeats=19, sizes=run["sizes"][::-1])),
                (run, dict(repeats=True, sizes=run["sizes"][:2], extra=1)),
                (size, dict(members=9, fights=399, record_bytes=0, saves_sha256="bad", samples_ns=[])),
                (size, dict(members=8.0, fights="480", record_bytes=True, samples_ns=dict(samples, extra=[1]), csrf=token_hex(32))),
                (samples, dict(start=samples["start"][1:], ladder=samples["ladder"]*2, history=[0]*20, replay=[1.5]*20)),
                (samples, dict(start=[True]*20, ladder=[2**63]*20, history=["1"]*20, challenge=None))):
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
            for wrong in (dict(saves_sha256="d"*64), dict(fights=size["fights"] + 1), dict(record_bytes=1)):
                with patch.dict(size, wrong), self.assertRaisesRegex(ValueError, "saves on repeat"):
                    check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
