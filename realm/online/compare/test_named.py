"""Run with python -B -m unittest discover -s realm/online/compare."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import named


class StrictNames(unittest.TestCase):
    def setUp(self):
        self.row = {"path": "/rows/2/after/treasury_turns", "table": "guilds",
                    "primaryKey": {"id": "A"}, "expected": -5000, "actual": 0}
        self.answer = {"path": "/responses/1/status", "expected": 200, "actual": 400}
        self.group = {"suite": "guild", "step": "race", "reason": "One debit only",
                      "reference": "hall/CONTRACT.md", "fields": [self.row, self.answer]}

    def lines(self, *fields):
        return [f"guild 4 steps, {len(fields)} differences in {int(bool(fields))} cases",
                *(json.dumps({**field, "suite": "guild", "case": "race", "path": "/race" + field["path"]}) for field in fields)]

    def run_check(self, *fields, groups=None):
        return named.check(self.lines(*fields), [self.group] if groups is None else groups)

    def test_exact_and_other_suite(self):
        self.assertEqual(self.run_check(self.row, self.answer, groups=[self.group, dict(self.group, suite="other")]), [])

    def test_wrong_row(self):
        for wrong in [dict(self.row, table="players"), dict(self.row, primaryKey={"id": "B"}),
                      dict(self.row, path="/rows/2/after/renown")]:
            self.assertTrue(self.run_check(wrong, self.answer))

    def test_wrong_answer(self):
        self.assertTrue(self.run_check(self.row, dict(self.answer, actual=500)))
        self.assertTrue(self.run_check(self.row, dict(self.answer, path="/responses/0/status")))

    def test_unused(self):
        self.assertTrue(self.run_check(self.row))
        self.assertTrue(self.run_check())

    def test_ambiguous_and_broad_names(self):
        with self.assertRaises(ValueError):
            self.run_check(self.answer, groups=[self.group, self.group])
        for path in ["/responses/*/status", "/responses/1/.*", "/responses/1/statu?", "/rows/2/after/[ab]"]:
            with self.assertRaises(ValueError):
                self.run_check(self.answer, groups=[dict(self.group, fields=[dict(self.answer, path=path)])])

    def test_extra_row_checks_all_values(self):
        extra = {"path": "/rows/3", "expected": {"$absent": True},
                 "actual": {"table": "items", "before": None, "after": {"id": "item", "quantity": 2}}}
        field = dict(extra, actual=named.compact(extra["actual"]), insert="items")
        group = dict(self.group, fields=[field])
        self.assertEqual(self.run_check(extra, groups=[group]), [])
        changed = dict(extra, actual=dict(extra["actual"], after={"id": "item", "quantity": 3}))
        self.assertTrue(self.run_check(changed, groups=[group]))

    def test_extra_deletion_binds_original_id(self):
        value = {"table": "items", "before": {"id": "item", "quantity": 2}, "after": None}
        extra = {"path": "/rows/3", "expected": {"$absent": True}, "actual": value}
        group = dict(self.group, fields=[dict(extra, delete="items", actual=named.compact(value))])
        self.assertEqual(self.run_check(extra, groups=[group]), [])
        value["before"]["id"] = "another"
        self.assertTrue(self.run_check(extra, groups=[group]))

    def test_unordered_item_mutations(self):
        first = {"id": "A", "durability": 4}
        second = {"id": "B", "durability": 8}

        def change(slot, before, after):
            return {"path": f"/rows/{slot}", "expected": {"$absent": True},
                    "actual": {"table": "items", "before": before, "after": after}}

        for a, b in [(None, None), (None, dict(second, durability=7)),
                     (dict(first, durability=3), dict(second, durability=7))]:
            left, right = change(1, first, a), change(2, second, b)
            rules = [dict(row, actual=named.compact(row["actual"]),
                          **{"delete" if row["actual"]["after"] is None else "update": "items"})
                     for row in (left, right)]
            groups = [dict(self.group, fields=rules)]
            swapped = change(1, second, b), change(2, first, a)
            with self.subTest(after=(a, b)):
                self.assertEqual(self.run_check(*swapped, groups=groups), [])
                self.assertTrue(self.run_check(change(1, dict(second, durability=9), b), swapped[1], groups=groups))
                self.assertTrue(self.run_check(change(1, second, dict(second, durability=6)), swapped[1], groups=groups))
                self.assertTrue(self.run_check(swapped[0], groups=groups))
                self.assertTrue(self.run_check(swapped[0], change(2, second, b), groups=groups))
                self.assertTrue(self.run_check(*swapped, change(3, first, a), groups=groups))

    def test_move_whole_recorded_rows_only(self):
        other = dict(self.row, path="/rows/3/after/treasury_turns", primaryKey={"id": "B"})
        before = dict(self.row, path="/rows/2/before/treasury_turns", expected=0, actual=1)
        groups = [dict(self.group, fields=[self.row, before, other])]
        swapped = dict(self.row, path=other["path"]), dict(other, path=self.row["path"])
        self.assertEqual(self.run_check(*swapped, dict(before, path="/rows/3/before/treasury_turns"), groups=groups), [])
        self.assertTrue(self.run_check(*swapped, before, groups=groups))
        self.assertTrue(self.run_check(self.row, before, dict(other, path="/late/rows/3/after/treasury_turns"), groups=groups))

    def test_reordered_inserts_keep_response_and_row_references(self):
        first = "11111111-1111-4111-8111-111111111111"
        second = "22222222-2222-4222-8222-222222222222"

        def insert(slot, identity, parent):
            return {"path": f"/rows/{slot}", "expected": {"$absent": True},
                    "actual": {"table": "logs", "before": None, "after": {"id": identity, "parent": parent}}}

        a, b = {"$generatedAt": "/rows/1"}, {"$generatedAt": "/rows/2"}
        response = {"path": "/responses/0/json/logId", "expected": {"$absent": True}, "actual": second}
        rules = [dict(row, insert="logs", actual=named.compact(row["actual"]))
                 for row in (insert(1, a, None), insert(2, b, a))]
        groups = [dict(self.group, fields=[*rules, dict(response, actual=named.compact(b))])]
        swapped = insert(1, second, first), insert(2, first, None)
        self.assertEqual(self.run_check(*swapped, response, groups=groups), [])
        self.assertTrue(self.run_check(swapped[0], insert(1, first, None), response, groups=groups))
        self.assertTrue(self.run_check(*swapped, dict(response, actual=first), groups=groups))
        self.assertTrue(self.run_check(insert(1, second, second), swapped[1], response, groups=groups))

    def test_reordered_rows_preserve_nested_array_order(self):
        fields = [dict(self.row, path=f"/rows/{i}/after/log/0", primaryKey={"id": i})
                  for i in range(3)]
        groups = [dict(self.group, fields=fields)]
        moved = [dict(row, path=target["path"]) for row, target in zip(fields, fields[1:] + fields[:1])]
        self.assertEqual(self.run_check(*moved, groups=groups), [])
        moved[0]["path"] = "/rows/1/after/log/1"
        self.assertTrue(self.run_check(*moved, groups=groups))

    def test_new_log_must_refer_to_the_exact_extra_insert(self):
        first = "11111111-1111-4111-8111-111111111111"
        second = "22222222-2222-4222-8222-222222222222"
        value = {"table": "logs", "before": None, "after": {"id": first, "owner": "A"}}
        extra = {"path": "/rows/3", "expected": {"$absent": True}, "actual": value}
        response = {"path": "/responses/0/json/logId", "expected": {"$absent": True}, "actual": first}
        marker = {"$generatedAt": "/rows/3"}
        log = named.compact(dict(value, after={"id": marker, "owner": "A"}))
        group = dict(self.group, fields=[dict(response, actual=named.compact(marker)), dict(extra, insert="logs", actual=log)])
        self.assertEqual(self.run_check(response, extra, groups=[group]), [])
        value["after"]["id"] = second
        self.assertTrue(self.run_check(response, extra, groups=[group]))
        self.assertEqual(self.run_check(dict(response, actual=second), extra, groups=[group]), [])

    def test_another_step_must_refer_to_the_exact_extra_insert(self):
        first = "11111111-1111-4111-8111-111111111111"
        second = "22222222-2222-4222-8222-222222222222"

        def log(shown, *saved):
            rows = [("race", f"/rows/{slot}", {"table": "letters", "before": None, "after": {"id": identity, "to": to}})
                    for slot, (identity, to) in enumerate(saved, 3)]
            rows += [("inbox", "/responses/0/json/id", shown), ("inbox", "/responses/0/json/all", [shown])]
            return [f"guild 4 steps, {len(rows)} differences in 2 cases", *(json.dumps(
                {"suite": "guild", "case": step, "path": f"/{step}{path}", "expected": {"$absent": True}, "actual": actual})
                for step, path, actual in rows)]

        def field(path, actual, **more):
            return {"path": path, "expected": {"$absent": True}, "actual": named.compact(actual), **more}

        shown = {"$generatedAt": "/race/rows/3"}
        groups = [dict(self.group, fields=[field(f"/rows/{slot}", {"table": "letters", "before": None,
                                                                   "after": {"id": {"$generatedAt": f"/rows/{slot}"}, "to": to}},
                                                 insert="letters") for slot, to in ((3, "A"), (4, "B"))]),
                  dict(self.group, step="inbox", fields=[field("/responses/0/json/id", shown), field("/responses/0/json/all", [shown])])]
        # The inbox has to show the letter to A, whichever ID and place it has this time.
        other = "33333333-3333-4333-8333-333333333333"
        for right, wrong, *saved in ((first, second, (first, "A"), (second, "B")), (second, first, (second, "A"), (first, "B")),
                                     (second, first, (first, "B"), (second, "A"))):
            with self.subTest(saved=saved):
                self.assertEqual(named.check(log(right, *saved), groups), [])
                for shown in (wrong, other):
                    self.assertEqual(len(named.check(log(shown, *saved), groups)), 4)

    def test_equal_rows_keep_their_order_while_others_move(self):
        """In their own step nothing tells two equal letters apart, but the inbox shows them in order."""
        first, second = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"

        def rows(letters, *turns):
            return [(f"/rows/{slot}", {"table": table, "before": None, "after": after}) for slot, (table, after) in enumerate(
                [*(("letters", {"id": letter}) for letter in letters), *(("banks", {"turns": n}) for n in turns)], 9)]

        def log(inbox, *turns):
            found = [("race", *row) for row in rows((first, second), *turns)] + [("inbox", "/responses/0/json/ids", inbox)]
            return [f"guild 2 steps, {len(found)} differences in 2 cases", *(json.dumps(
                {"suite": "guild", "case": step, "path": f"/{step}{path}", "expected": {"$absent": True}, "actual": actual})
                for step, path, actual in found)]

        places = [{"$generatedAt": f"/rows/{slot}"} for slot in (9, 10)]
        groups = [dict(self.group, fields=[{"path": path, "expected": {"$absent": True}, "actual": named.compact(row), "insert": row["table"]}
                                           for path, row in rows(places, 1, 2)]),
                  dict(self.group, step="inbox", fields=[{"path": "/responses/0/json/ids", "expected": {"$absent": True}, "actual": named.compact(
                      [{"$generatedAt": f"/race{place['$generatedAt']}"} for place in places])}])]
        for turns in ((1, 2), (2, 1)):
            with self.subTest(turns=turns):
                self.assertEqual(named.check(log([first, second], *turns), groups), [])
                self.assertEqual(len(named.check(log([second, first], *turns), groups)), 2)

    def test_one_order_of_a_race_can_match_the_recording(self):
        race = dict(self.group, race="grant and upgrade", fields=[], other=self.group["fields"])
        for fields, errors, turned in (((), 0, {}), ((self.row, self.answer), 0, {"guild": ["grant and upgrade"]}),
                                       # Half of the other order belongs to neither, and so does a wrong field.
                                       ((self.row,), 1, {}), ((self.row, dict(self.answer, actual=409)), 2, {})):
            with self.subTest(fields=len(fields), errors=errors):
                found = named.compare(self.lines(*fields), [race])
                self.assertEqual((len(found[0]), found[1]), (errors, turned))
        # Turned twice it is as before, whichever list is empty.
        self.assertEqual(named.other_order(named.other_order([race], race["race"]), race["race"]), [race])
        with self.assertRaisesRegex(ValueError, "empty"):
            named.names([dict(race, other=[])])

    def test_escaped_step(self):
        row = dict(self.answer, suite="guild", case="path/a~b", path="/path~1a~0b/responses/1/status")
        groups = [dict(self.group, step=row["case"], fields=[self.answer])]
        self.assertEqual(named.check(["guild 1 steps, 1 differences in 1 cases", json.dumps(row)], groups), [])

    def test_duplicate_observation(self):
        self.assertTrue(self.run_check(self.row, self.answer, self.answer))

    def test_same_path_different_nested_answer(self):
        expected = {"error": {"code": "ITEM_STATE_CHANGED"}}
        actual = {"repaired": False, "totalTurnCost": 0}
        reply = {"path": "/responses/1/json", "expected": expected, "actual": actual}
        rule = dict(reply, expected=named.compact(expected), actual=named.compact(actual))
        groups = [dict(self.group, fields=[rule])]
        self.assertEqual(self.run_check(reply, groups=groups), [])
        self.assertTrue(self.run_check(dict(reply, actual=dict(actual, totalTurnCost=50)), groups=groups))

    def test_split_lab_result_requires_every_requested_suite(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "full-1.txt"
            path.write_text("guild 4 steps, 0 differences in 0 cases\n", encoding="utf-8")
            path.with_name("out-1.txt").write_text("", encoding="utf-8")
            request = path.with_name("ask-1.txt")
            request.write_text("replay guild", encoding="utf-8")
            self.assertEqual(named.check(named.records(path), []), [])
            request.write_text("replay guild tax", encoding="utf-8")
            with self.assertRaises(ValueError):
                named.check(named.records(path), [])

    def test_incomplete(self):
        for lines in [[], ["guild 4 steps, 1 differences in 1 cases"], ["guild stopped at setup"]]:
            with self.assertRaises(ValueError):
                named.check(lines, [])


class Replay(unittest.TestCase):
    def test_implicit_suites(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "full-4.txt"
            path.write_text("one 2 steps, 0 differences in 0 cases\ntwo 1 steps, 0 differences in 0 cases\n")
            path.with_name("out-4.txt").write_text("")
            request = path.with_name("ask-4.txt")
            request.write_text("replay\n")
            self.assertEqual(named.check(named.records(path), []), [])
            request.write_text("replay two one\n")
            self.assertEqual(named.check(named.records(path), []), [])
            for invalid in ("replay one", "replay one two three", "quick", ""):
                request.write_text(invalid)
                with self.assertRaises(ValueError):
                    named.records(path)
            request.write_text("replay")
            for bad in ("", "one 1 steps, 1 differences in 1 cases", "one 1 steps, 0 differences in 1 cases"):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    named.check(named.records(path), [])

    def test_opening(self):
        for path in ("/connect", "/connect/a~1b/0/1"):
            field = dict(path=path, expected=1, actual=2)
            row = dict(field, suite="one", case="opening")
            group = dict(suite="one", step="opening", reason="Test", reference="Test", fields=[field])
            lines = ["one 1 steps, 1 differences in 1 cases", json.dumps(row)]
            self.assertEqual(named.check(lines, []), [("unnamed", "one", "opening", path)])
            self.assertEqual(named.check(lines, [group]), [])
            self.assertTrue(named.check(lines, [dict(group, fields=[dict(field, actual=3)])]))
            for wrong in (dict(row, case="later"), dict(row, path="/connected"), dict(row, path="/connect/*"),
                          dict(row, path="/connect/a~2"), dict(row, path="/later/connect/a"), dict(row, path="/opening/connect/a")):
                with self.assertRaises(ValueError):
                    named.check([lines[0], json.dumps(wrong)], [])

    def test_opening_beside_every_step(self):
        first = dict(suite="one", case="opening", path="/connect/player/0", expected=1, actual=2)
        step = dict(first, case="visit", path="/visit/responses/0/status")
        summary = "one 1 steps, 2 differences in 2 cases"
        self.assertEqual(len(named.check([summary, json.dumps(first), json.dumps(step)], [])), 2)
        with self.assertRaises(ValueError):
            named.check([summary, json.dumps(dict(step, case="last", path="/last/responses/0/status")), json.dumps(step)], [])


class ReleaseList(unittest.TestCase):
    """This command and the release accept the same differences."""

    def run_command(self, rows, suite="seasons"):
        steps = len({row["case"] for row in rows})
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / "log.txt"
            log.write_text("\n".join([f"{suite} 39 steps, {len(rows)} differences in {steps} cases", *map(json.dumps, rows)]),
                           encoding="utf-8")
            with patch.object(sys, "argv", ["named.py", str(log)]), redirect_stderr(io.StringIO()) as said, \
                    redirect_stdout(io.StringIO()) as count:
                code = named.main()
            self.assertEqual(count.getvalue(), "1 suites with 39 steps\n")
            return code, said.getvalue().splitlines()

    def test_there_is_one_list(self):
        folder = Path(named.__file__).resolve().parent
        self.assertEqual(named.DEFAULT, folder.parents[2] / "online/server/differences.json")
        self.assertEqual(list(folder.glob("*.json")), [])

    def test_either_of_two_simultaneous_bets_can_come_first(self):
        groups = [group for group in named.decode(named.DEFAULT.read_text(encoding="utf-8")) if group["suite"] == "casino"]
        self.assertEqual([len(group["fields"]) for group in groups], [25, 6])
        self.assertEqual([len(group["other"]) for group in groups], [16, 0])

        def rows(*orders):
            return [dict(field, suite="casino", case=group["step"], path=f"/{group['step']}{field['path']}")
                    for group, order in zip(groups, orders) for field in group[order]]

        # The bet that is stored first can be confirmed last.
        for orders, races in ((("fields", "fields"), []), (("other", "fields"), ["simultaneous bets"]),
                              (("fields", "other"), ["stored bets"]), (("other", "other"), ["simultaneous bets", "stored bets"])):
            with self.subTest(orders=orders):
                note = [f"casino: {', '.join(races)} in the other order"] if races else []
                self.assertEqual(self.run_command(rows(*orders), "casino"), (0, note))
        # Half of one order and half of the other is neither.
        self.assertEqual(self.run_command(rows("fields", "fields")[:12] + rows("other", "other")[12:], "casino")[0], 1)
        for index in (0, 15):
            wrong = rows("other", "other")
            wrong[index]["actual"] = "somebody else"
            with self.subTest(index=index):
                self.assertEqual(self.run_command(wrong, "casino")[0], 1)
        for damaged in (dict(groups[0], other=None), {k: v for k, v in groups[0].items() if k != "other"},
                        # A broken name in the order that didn't come out is refused too.
                        dict(groups[0], other=[{"path": "/*"}]), dict(groups[0], other=groups[0]["other"][:1] * 2),
                        {k: v for k, v in groups[0].items() if k != "race"}, dict(groups[0], race=" ")):
            with self.subTest(keys=len(damaged)), self.assertRaises(ValueError):
                named.names([damaged])
        with self.assertRaisesRegex(ValueError, "twice"):
            named.races([groups[0], dict(groups[1], race=groups[0]["race"])])

    def test_either_character_can_win_the_season_tie(self):
        groups = named.decode(named.DEFAULT.read_text(encoding="utf-8"))
        rows = [dict(field, suite="seasons", case=group["step"], path=f"/{group['step']}{field['path']}")
                for group in groups if group["suite"] == "seasons" for field in group["fields"]]
        self.assertEqual(self.run_command(rows), (0, []))
        for row in rows:
            row["actual"] = 3 - row["actual"]
        note = "seasons: season tie in the other order"
        self.assertEqual(self.run_command(rows), (0, [note]))
        # One category in the listed order is one wrong field, not a reason to report all the others.
        rows[0]["actual"] = 3 - rows[0]["actual"]
        where = f"{rows[0]['suite']}{rows[0]['path']}"
        self.assertEqual(self.run_command(rows), (1, [note, f"unnamed {where}", f"unused {where}"]))


if __name__ == "__main__":
    unittest.main()
