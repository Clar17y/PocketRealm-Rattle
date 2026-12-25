"""The saved results are complete, and the report states the same numbers."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "checks"))
from controls import WORLD_CONTROLS

PINNED = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"


def read(name):
    return json.loads((HERE / f"{name}.json").read_bytes())


class Results(unittest.TestCase):
    def test_one_line_each(self):
        for path in HERE.glob("*.json"):
            raw = path.read_bytes()
            with self.subTest(path=path.name):
                self.assertEqual((raw.count(b"\n"), raw[-1:], raw.count(b"\r")), (1, b"\n", 0))

    def test_comparisons_reached_the_native_rules(self):
        for name in ("raid_replay", "raidfight_replay"):
            with self.subTest(name=name):
                result = read(name)
                self.assertEqual((result["revision"], result["compared"]), (PINNED, True))

    def test_every_decision_has_rows(self):
        result = read("raid_replay")
        rows = {key: n for key, n in result.items() if key.isupper()}
        self.assertEqual((len(rows), sum(rows.values())), (18, result["rows"]))
        self.assertTrue(all(rows.values()))

    def test_every_action_was_seen(self):
        seen = read("raidfight_replay")["seen"]
        named = {kind: {key for key in seen if key.startswith(kind)} for kind in ("attack ", "enemy ", "phase ", "exhausted ")}
        self.assertEqual({kind: len(keys) for kind, keys in named.items()},
                         {"attack ": 30, "enemy ": 29, "phase ": 4, "exhausted ": 3})
        self.assertTrue(all(seen.values()))

    def test_the_running_game_reports_only_counts(self):
        result = read("raid_restart")
        self.assertRegex(result.pop("record_sha256"), r"^[0-9a-f]{64}$")
        self.assertTrue(all(type(n) is int and n > 0 for n in result.values()))

    def test_the_report_states_these_numbers(self):
        rules, rounds, game = map(read, ("raid_replay", "raidfight_replay", "raid_restart"))
        report = (HERE / "REPORT.md").read_text(encoding="utf-8")
        faults = [len(WORLD_CONTROLS[area][1]) for area in ("raids", "raidfight")]
        self.assertEqual(faults[0], faults[1])
        for text in (
            f"| {rules['rows']:,} rows: launch,",
            f"| {rounds['cases']:,} cases with {rounds['rounds']:,} rounds, {rounds['members']:,} members and "
            f"{rounds['lines']:,} log lines |",
            f"| {rounds['changed_words']:,} single changed words, all noticed |",
            f"{game['recoveries']} launches finished after an interruption, and {game['damaged']} sets of damaged",
            f"We changed {sum(faults)} single places in the two crates, {faults[0]} in each.",
        ):
            with self.subTest(text=text):
                self.assertEqual(report.count(text), 1)


if __name__ == "__main__":
    unittest.main()
