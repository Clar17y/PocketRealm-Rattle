"""Discriminating checks for the later study selection and paired comparisons."""
import copy
import unittest

from evidence.comparison import consistent
from synthesis.check import HERE, check_selection, read, require_panel
from synthesis.summary import build_rows, direct, outcomes, relative, selected, step_results


def artificial(first, second):
    def grid(rows):
        return {"warm_ns": [{"numeric": n, "rattle": r} for n,r in rows]}
    return {"blocks": 2, "rounds": 3, "ordered": grid(first), "shuffled": grid(second),
            "binary_sha256": {"numeric":"node","rattle":"rt"}}


class SummaryTests(unittest.TestCase):
    def test_equal_medians_are_not_wins(self):
        grid = [(3,3)] * 6
        result = outcomes({"same":artificial(grid,grid)}, "numeric")
        self.assertEqual(result, {"tie": 2})

    def test_group_result_differs_from_pooled_median(self):
        a = [(9,1)]*3 + [(2,3)]*3
        b = [(1,2)]*6
        data = artificial(a,b)
        result = outcomes({"mixed":data}, "numeric")
        self.assertEqual((result["rattle"],result["numeric"],result["all_rattle"],result["all_other"]),
                         (1,1,0,1))
        self.assertEqual(relative(data, "numeric"), [2.75, 0.5])
        self.assertFalse(consistent(data,"ordered","rattle","numeric"))

    def test_main_panel_and_step_panel_stay_separate(self):
        grid = [(2,1)] * 6
        main = artificial(grid,grid)
        step = copy.deepcopy(main)
        for order in ("ordered", "shuffled"):
            for row in step[order]["warm_ns"]:
                row["native"] = 3
        trials = {"assignment":{"numeric":step, "expanded":main},
                  "bridge":{"timing":{}}, "traversal":{"timing":{"binary_sha256":{"game":"x"}}}}
        series = {"assignment":{"primary":"expanded"}, "bridge":{"primary":None}, "traversal":{"primary":"timing"}}
        self.assertEqual(direct(selected(series,trials)), {"assignment":main})
        self.assertEqual(list(step_results({"assignment":trials["assignment"]}))[0],
                         ("assignment","numeric","ordered",3,1,6,6))

    def test_implementation_time_includes_split_libraries_only(self):
        series = read(HERE / "series.json")
        for area, seconds in (("bets", "771"), ("bossround", "1,212"), ("raidround", "892"),
                              ("roster", "391"), ("spellbook", "437")):
            with self.subTest(area=area):
                build = read(HERE.parent / area / "results/build.json")
                row, = build_rows({area: series[area]}, {area: {"build": build}})
                self.assertTrue(row.endswith(f"| {seconds} |"), row)

    def test_cannot_cherry_pick_a_different_panel(self):
        series = read(HERE / "series.json")
        check_selection(series)
        for area in ("assignment", "bridge", "battle"):
            changed = copy.deepcopy(series)
            changed[area]["primary"] = "timing"
            with self.assertRaises(ValueError):
                check_selection(changed)
        del series["craft"]
        with self.assertRaises(ValueError):
            check_selection(series)

    def test_missing_or_unbalanced_samples(self):
        data = read(HERE.parent / "battle/results/numeric.json")
        engines = {"rattle", "numeric", "rust"}
        require_panel(data, engines)
        first = data["ordered"]["warm_ns"]
        first[0] = first[1]
        with self.assertRaisesRegex(ValueError, "Unbalanced"):
            require_panel(data, engines)
        first.pop()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            require_panel(data, engines)

    def test_wrong_worker_or_clock(self):
        data = read(HERE.parent / "rotation/results/timing.json")
        with self.assertRaisesRegex(ValueError, "workers"):
            require_panel(data, {"native"})
        data["cpu"] += 1
        with self.assertRaisesRegex(ValueError, "CPU"):
            require_panel(data, {"numeric"})


if __name__ == "__main__":
    unittest.main()
