"""Offline controls for the manifest of the expeditions, four saved observations and the timings."""
from copy import deepcopy
from itertools import count
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.raids.results import check
from controls import WORLD_CONTROLS
from realm.field.results.check import read
from realm.results.offline import Recorded

PINNED = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
ENDINGS = {"victory", "recall", "third wipe", "too few members"}
MOVES = {"join", "leave", "promote", "demote", "disband"}


class Expeditions(Recorded, unittest.TestCase):
    check, added = check, 36
    needed = ("realm/app/src/shared_files.rt", "realm/app/src/bosses.rt", "realm/app/src/calendar.rt", "realm/app/src/party.rt",
              "realm/app/src/guild.rt", "realm/app/src/guild_log.rt", "realm/guildhall/src/lib.rt", "realm/save/src/lib.rt",
              "realm/tactics/src/lib.rt", "realm/checks/guild_restart.py", "realm/checks/boss_saves.py")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Each of the two comparisons asks a program of its own.
        cls.build["probe_sha256"] = {name: digit*64 for name, digit in zip(check.PROBES, "12", strict=True)}
        for name, binary in cls.build["probe_sha256"].items():
            cls.build["observations"][name]["binary_sha256"] = binary

    def test_accounting(self):
        rules, rounds, game = (read(name, check.HERE) for name in (*check.PROBES, "raid_restart"))
        for report in (rules, rounds):
            self.assertEqual((report["revision"], report["compared"]), (PINNED, True))
        rows = {name: n for name, n in rules.items() if name.isupper()}
        self.assertEqual((len(rows), sum(rows.values())), (18, rules["rows"]))
        kinds = {kind: sum(name.startswith(kind + " ") for name in rounds["seen"]) for kind in ("attack", "enemy", "phase", "exhausted")}
        self.assertEqual(kinds, dict(attack=30, enemy=29, phase=4, exhausted=3))
        self.assertRegex(game.pop("record_sha256"), "^[0-9a-f]{64}$")
        # Twelve orders of the campaign and two of the Arena.
        self.assertEqual(game["locked"], 14)
        self.assertTrue(all(type(n) is int and n > 0 for n in (*rows.values(), *rounds["seen"].values(), *game.values())))

    def test_whole_expeditions(self):
        whole = read("raid_campaign", check.HERE)
        self.assertTrue(all(type(n) is int and n > 0 for n in whole.values()))
        self.assertEqual(whole["keys"], 343)
        named = lambda kind: {name.removeprefix(kind + " ") for name in whole if name.startswith(kind + " ")}
        self.assertEqual((named("ended by"), named("guild")), (ENDINGS, MOVES))
        # Every order is also accepted, and refused for every reason but one. Members who recover are in the comparison of the rules.
        self.assertEqual(named("accepted"), {*check.campaign.VERBS, "target", "ally"})
        self.assertEqual(len(named("refused")), 23)
        # After the last expedition of both guilds, 150 bits of the record are changed one by one.
        self.assertEqual(whole["changed bits"], 150 * sum(runs for *_, runs in check.campaign.CAMPAIGNS))
        self.assertEqual(whole["guild disband"], len(check.campaign.CAMPAIGNS))
        self.assertEqual(whole["kit controls"], len(check.campaign.CAMPAIGNS))

    def test_changed_rules(self):
        rules, rounds = (len(WORLD_CONTROLS[area][1]) for area in ("raids", "raidfight"))
        sentence = (f"The new faults each change a single place in the two crates, {rules} in `raids` and {rounds} in `raidfight`. "
                    f"All {rules + rounds} new deliberate faults were refused,")
        self.assertEqual((check.HERE / "REPORT.md").read_text(encoding="utf8").count(sentence), 1)


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        counts = {n: dict.fromkeys(check.MODES, 20) | dict.fromkeys(("page", "signup"), 20*n) for n in (5, 16, 64)}
        return dict(binary_sha256="a"*64, repeats=20, sizes=[
            dict(members=n, record_bytes=9000*n, saves_sha256=str(i)*64, counts=counts[n],
                 samples_ns={mode: [next(time) for _ in range(size)] for mode, size in counts[n].items()})
            for i, n in enumerate(counts)])

    def test_workload(self):
        self.assertEqual((check.bench.SIZES, check.bench.REPEATS), ((5, 16, 64), 20))
        self.assertEqual(check.validate(self.recording()), ("a"*64, [(9000*n, str(i)*64) for i, n in enumerate((5, 16, 64))]))

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, wrong in (
                (run, dict(binary_sha256="bad", repeats=19, sizes=run["sizes"][::-1], extra=1)),
                (run, dict(repeats=True, sizes=run["sizes"][:2])),
                (size, dict(members=17, record_bytes=0, saves_sha256="bad", counts={}, samples_ns=[], csrf=token_hex(32))),
                (size, dict(members=16.0, record_bytes=True, counts=dict(size["counts"], page=20), samples_ns=dict(samples, extra=[1]))),
                (samples, dict(page=samples["page"][1:], signup=samples["signup"]*2, start=[0]*20, round=[1.5]*20)),
                (samples, dict(page=[True]*320, start=[2**63]*20, log=["1"]*20, signup=None, extra=[1]*20))):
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
        self.assertIn("| Start of the game, 5 members (ms) | 20 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        # One set of equal samples is enough to refuse the second run.
        with patch.dict(repeat["sizes"][2]["samples_ns"], start=first["sizes"][2]["samples_ns"]["start"]):
            with self.assertRaisesRegex(ValueError, "duplicate timings"):
                check.table(first, repeat)
        for wrong in (dict(saves_sha256="d"*64), dict(record_bytes=1)):
            with patch.dict(repeat["sizes"][0], wrong), self.assertRaisesRegex(ValueError, "saves on repeat"):
                check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
