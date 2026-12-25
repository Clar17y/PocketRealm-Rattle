"""Offline checks of the casino driver and of the recorded results.

Run with python3 -B -m unittest discover -s realm/casino/results.
"""
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "checks"))
import casino_restart as casino
import friend_restart as party

NOW = casino.NOW


def load(name):
    return json.loads((HERE / name).read_text("utf-8"))


def save(bets, word, gold=1_800):
    """A group member with 2,000 gold exchanged and these bets in round one."""
    r, rest = casino.record(party.campaign("Alder"))
    outer, base = casino.player(rest)
    staked = sum(amount for _, amount in bets)
    r |= dict(exchanges=1, exchanged=2_000, placed=len(bets), wagered=staked, peak=2_000, round=1, begun=NOW, word=word, bets=bets)
    return casino.recorded(r, outer + casino.patch(base, {0: 2 + len(bets), casino.GOLD: gold}))


class Records(unittest.TestCase):
    def test_both_runs_are_complete(self):
        replay, played = load("casino_replay.json"), load("casino_restart.json")
        self.assertTrue(replay["compared"])
        self.assertEqual((replay["places"], len(replay["negativeControls"])), (129, 21))
        self.assertEqual(set(replay["refused"]), {"1", "2", "10", "11", "12", "13"})
        self.assertGreater(min(replay["lostStakes"], replay["lateBets"], replay["bigWins"]), 0)
        self.assertEqual((played["interruptedPayments"], played["interruptedOpenings"], played["liveRounds"]), (4, 1, 1))
        self.assertGreater(min(played["comparedReplies"], played["damaged"]), 20)
        self.assertEqual((played["places"], played["wonBets"]), (129, 10))


class Expectations(unittest.TestCase):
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

    def test_two_words_with_the_same_number_are_still_different_files(self):
        x, y = (save([(casino.RED, 100)], word) for word in (0, 1))
        self.assertEqual(casino.lands(0), casino.lands(1))
        self.assertNotEqual(x, y)


if __name__ == "__main__":
    unittest.main()
