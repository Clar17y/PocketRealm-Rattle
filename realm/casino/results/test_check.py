"""Offline controls for the casino manifest, five saved observations, the timings and the driver's forecasts."""
from copy import deepcopy
from fractions import Fraction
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
    from realm.casino.results import check
    import casino_restart as casino
    import friend_restart as party
from realm.field.results.check import read

NOW = casino.NOW


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Casino(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        binaries = dict(zip((*check.PROBES, *check.GAMES), "bbaaa"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256="b"*64, contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, letter in binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=40, added_witnesses=26,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.ADDED), len(sources)), (25, len(check.PRIOR) + 25))
        # Another area of the same release adds a file, and the count has to follow.
        with patch.dict(sources, {"other.rt": "1"*64}):
            check.verify_build(dict(self.build, source_count=len(sources)))
            with self.assertRaisesRegex(ValueError, "inputs"):
                check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build({k: v for k, v in self.build.items() if k != "source_count"})
        for path in (*check.ADDED, "realm/app/src/party.rt", "realm/app/src/state.rt", "realm/save/src/lib.rt",
                     "roulette/src/lib.rt"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        for path in check.ADDED:
            wrong = {path: "0"*64, **{k: v for k, v in sources.items() if k != path}}
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        for change in (dict(contract_commit="f"*40), dict(source_count=824), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="c"*64), dict(probe_sha256=dict(casino_replay="b"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="e"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "casino_replay" if name == "casino_restart" else "casino_restart"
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
            for wrong in (*changes(read(name, check.HERE)), dict(read(name, check.HERE), csrf=token_hex(32))):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, wrong)

    def test_accounting(self):
        rules, goals, played = (read(name, check.HERE) for name in (*check.PROBES, "casino_restart"))
        self.assertTrue(rules["compared"] and goals["compared"])
        self.assertEqual(set(rules["refused"]), {"1", "2", "10", "11", "12", "13"})
        self.assertGreater(min(rules["lostStakes"], rules["lateBets"], rules["bigWins"]), 0)
        # Sixteen pages and three refused forms for each player at four moments, one more form after betting closed.
        self.assertEqual(played["comparedReplies"], 3 * (4*19 + 2))
        # The table and the page that waits.
        self.assertEqual(played["tableViews"], 2 * 3 * 8)
        self.assertEqual(rules["places"], played["places"])
        self.assertEqual(set(goals["unlocked"]), {str(goal) for goal in range(121, 131)})
        self.assertEqual(goals["rows"], sum(goals[kind] for kind in (
            "exchanges", "bets", "payments", "emptyPayments", "boards", "exactBoards")))
        # The records of the first releases stay with their areas. The same plans now draw from the larger pool.
        for area, name in (("quests", "quest_restart"), ("tokens", "token_restart")):
            before, after = read(name, check.REALM / area / "results"), read(name, check.HERE)
            self.assertEqual(before["planned"], after["planned"])
            self.assertNotEqual(before["saves_sha256"], after["saves_sha256"])

    def test_report_table_and_figures(self):
        # The draft already states what does not depend on the build.
        draft = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        check.check_report(draft, check.statements())
        lines, sentences = check.coverage_table(), check.statements() + check.figures(self.build)

        def observe(text, build=self.build):
            with patch.object(Path, "read_text", return_value="\n".join(text)):
                check.observations(build)
        with patch.object(check, "read", side_effect=lambda name, root: json.loads((root / f"{name}.json").read_bytes())):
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
            changed += [dict(successful_builds=[dict(builds[0], wall_s=1.6), builds[1]]),
                        dict(successful_builds=[builds[0], dict(builds[1], revision="3"*40)])]
            # Both builds can also be of one revision.
            same = [builds[0], dict(builds[1], revision=builds[0]["revision"])]
            single = dict(self.build, successful_builds=same)
            told = lines + check.statements() + check.figures(single)
            observe(told, single)
            for other in (builds, [dict(build, revision="3"*40) for build in same]):
                with self.assertRaisesRegex(ValueError, "stale figure"):
                    observe(told, dict(single, successful_builds=other))
            # With an example for every fault the sentence says "each".
            every = self.build | dict(added_witnesses=self.build["added_faults"])
            told = lines + check.statements() + check.figures(every)
            self.assertEqual(sum("were refused, each with" in sentence for sentence in told), 1)
            observe(told, every)
            for change in changed:
                with self.subTest(keys=list(change)), self.assertRaisesRegex(ValueError, "stale figure"):
                    observe(lines + sentences, self.build | change)


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        counts = [dict(page=20*n, bet=20*n, payment=20, idle_start=20, opening=20) for n in (2, 8, 32)]
        return dict(binary_sha256="a"*64, repeats=20, sizes=[
            dict(players=n, saves_sha256=str(i)*64, counts=c, samples_ns={k: [next(time) for _ in range(v)] for k, v in c.items()})
            for i, (n, c) in enumerate(zip((2, 8, 32), counts))])

    def test_workload(self):
        self.assertEqual((check.bench.SIZES, check.bench.REPEATS), ((2, 8, 32), 20))
        self.assertEqual(check.validate(self.recording()), ("a"*64, ["0"*64, "1"*64, "2"*64]))
        # The forecast pays everybody and leaves the table alone.
        names, before, full, paid = check.bench.forecast(2)
        self.assertEqual((len(names), len(before)), (2, 4))
        self.assertTrue(before[casino.TABLE] == full[casino.TABLE] == paid[casino.TABLE])
        for member in casino.MEMBERS[:2]:
            r, _ = casino.record(paid[member])
            self.assertEqual((r["bets"], len(r["past"]), r["placed"]), ([], 50, 62))
            self.assertEqual(casino.purse(paid[member]) + r["wagered"], r["exchanged"] + r["paid"])

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, changes in (
                (run, dict(binary_sha256="bad", repeats=19, sizes=run["sizes"][::-1])),
                (run, dict(repeats=True, sizes=run["sizes"][:2], extra=1)),
                (size, dict(players=9, saves_sha256="bad", counts=dict(size["counts"], page=161), samples_ns=[])),
                (size, dict(players=8.0, counts={}, samples_ns=dict(samples, extra=[1]), csrf=token_hex(32))),
                (samples, dict(page=samples["page"][1:], bet=samples["bet"] * 2, payment=[0]*20, idle_start=[1.5]*20)),
                (samples, dict(page=[True]*160, bet=[2**63]*160, payment=["1"]*20, opening=None))):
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
        self.assertIn("| Page of a full table, 2 players (ms) | 40 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        for size in repeat["sizes"]:
            with patch.dict(size, saves_sha256="d"*64), self.assertRaisesRegex(ValueError, "saves on repeat"):
                check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


def save(bets, word, gold=1_800):
    """A group member with 2,000 gold exchanged and these bets in round one."""
    r, rest = casino.record(party.campaign("Alder"))
    outer, base = casino.player(rest)
    staked = sum(amount for _, amount in bets)
    r |= dict(exchanges=1, exchanged=2_000, placed=len(bets), wagered=staked, peak=2_000, round=1, begun=NOW, word=word, bets=bets)
    return casino.recorded(r, outer + casino.patch(base, {0: 2 + len(bets), casino.GOLD: gold}))


class Forecasts(unittest.TestCase):
    """The driver works out numbers and payments itself. These are its own checks."""
    def test_the_number_is_the_original_formula(self):
        for word in (0, 116_080_197, 116_080_198, 2**31, 2**32-1):
            self.assertEqual(casino.lands(word), int(Fraction(word, 2**32) * 37))
        self.assertEqual((casino.lands(116_080_197), casino.lands(116_080_198), casino.lands(2**32-1)), (0, 1, 36))

    def test_places_pay_as_named_and_zero_only_where_named(self):
        for place, (numbers, multiple) in casino.WINS.items():
            self.assertEqual(0 in numbers, place in (0, casino.PAIR))
            # Every place returns 36 for each stake on average over its numbers.
            self.assertEqual(len(numbers) * multiple, 36)

    def test_a_button_promises_the_numbers_it_names(self):
        for text, numbers in (("0", {0}), ("#17", {17}), ("Split 0,1", {0, 1}), ("32, 33, 35, 36", {32, 33, 35, 36}),
                              ("Col 3", set(range(3, 37, 3))), ("Column 1", casino.WINS[casino.COLUMN][0]),
                              ("1st 12", casino.WINS[casino.DOZEN][0]), ("Black", casino.WINS[casino.BLACK][0])):
            self.assertEqual(casino.promised(text), numbers)

    def test_a_payment_happens_once_and_changes_nothing_else(self):
        raw = save([(casino.RED, 100), (casino.BLACK, 100)], 116_080_198)
        self.assertEqual(casino.recorded(*casino.record(raw)), raw)
        after = casino.settled(raw)
        r, rest = casino.record(after)
        self.assertEqual((casino.purse(after), r["paid"], r["peak"], r["bets"]), (2_000, 200, 2_000, []))
        self.assertEqual(r["past"], [(1, 1, casino.BLACK, 100), (1, 1, casino.RED, 100)])
        self.assertEqual(casino.settled(after), after)
        self.assertEqual(rest.replace(b" 2000 ", b" 1800 ", 1), casino.record(raw)[1])
        self.assertEqual(casino.purse(casino.settled(save([(casino.RED, 100)], 0))), 1_800)


if __name__ == "__main__":
    unittest.main()
