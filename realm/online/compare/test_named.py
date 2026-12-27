"""Run with python -B -m unittest discover -s realm/online/compare."""
import json
from pathlib import Path
import tempfile
import unittest

import named


class StrictNames(unittest.TestCase):
    def setUp(self):
        self.row = {"path": "/rows/2/after/treasury_turns", "table": "guilds",
                    "primaryKey": {"id": "A"}, "expected": -5000, "actual": 0}
        self.answer = {"path": "/responses/1/status", "expected": 200, "actual": 400}
        self.group = {"suite": "guild", "step": "race", "reason": "One debit only",
                      "reference": "hall/CONTRACT.md", "fields": [self.row, self.answer]}

    def run_check(self, *fields, groups=None):
        lines = [f"guild 4 steps, {len(fields)} differences in {int(bool(fields))} cases"]
        for field in fields:
            lines.append(json.dumps({**field, "suite": "guild", "case": "race", "path": "/race" + field["path"]}))
        return named.check(lines, [self.group] if groups is None else groups)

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
