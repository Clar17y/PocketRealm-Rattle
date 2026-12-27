"""Offline controls for the guild manifest, seven saved observations and the timings."""
from copy import deepcopy
from itertools import count
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.guilds.results import check
from realm.field.results.check import read
from realm.results.offline import Recorded


class Guilds(Recorded, unittest.TestCase):
    check, added = check, 40
    needed = ("realm/app/src/shared_files.rt", "realm/app/src/pvp_ledger.rt", "realm/app/src/site_log.rt", "realm/app/src/party.rt",
              "realm/app/src/bosses.rt", "realm/app/src/account_store.rt", "realm/save/src/lib.rt", "realm/tokens/src/lib.rt",
              "realm/checks/friend_restart.py", "realm/checks/pvp_restart.py")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Every comparison asks a program of its own.
        cls.build["probe_sha256"] = {name: digit*64 for name, digit in zip(check.PROBES, "12345", strict=True)}
        for name, binary in cls.build["probe_sha256"].items():
            cls.build["observations"][name]["binary_sha256"] = binary

    def test_probes(self):
        probes = self.build["probe_sha256"]
        for wrong in (dict(probes, guildworks_replay=probes["guild_replay"]), dict(probes, rank_replay="9"*64)):
            with self.assertRaises(ValueError):
                check.verify_build(dict(self.build, probe_sha256=wrong))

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
        self.assertEqual(whole["refusals"], sum(n for name, n in whole.items() if name.endswith(" refused")))
        self.assertEqual(whole["acts"], sum(n for name, n in whole.items() if name.isupper()))
        self.assertEqual(whole["acts"] + whole["refusals"] + whole["lists"] // 3 + whole["materials"] + whole["other items"] + 41,
                         reports["guildhall_replay"]["rows"])
        self.assertEqual(whole["lists"] % 3, 0)
        # Every act also succeeds in these histories.
        self.assertTrue(all(name.removesuffix(" refused") in whole for name in whole))
        fights, trips = reports["guild_fight_replay"]["counts"], reports["guild_gather_replay"]["counts"]
        self.assertEqual(fights["hunts"] + fights["journeys"] + fights["explorations"], reports["guild_fight_replay"]["rows"])
        self.assertTrue(all(n > 0 for n in (*fights.values(), *trips.values())))

    def test_the_campaign_reports_hold_only_counts(self):
        played, storms = (read(name, check.HERE) for name in check.GAMES)
        self.assertIs(played.pop("http"), True)
        self.assertRegex(played.pop("damaged_sha256"), "^[0-9a-f]{64}$")
        self.assertTrue(all(type(value) is int and value > 0 for value in (*played.values(), *storms.values())))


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
