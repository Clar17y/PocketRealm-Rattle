"""Offline checks only. No binary or measurements required."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import check

sys.path.insert(0, str(check.REALM / "checks"))
from field_bench import schedule


def run_data(scale=1):
    groups = []
    for process in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16 * (process - 1) + cycle - 4) * scale * 1_000_000
            rows.append({"cycle": cycle, "node": (cycle - 1) % 3, "outward": ns,
                         "gather": ns, "return": ns, "sell": ns})
        groups.append(dict(process=process, ready_ns=1000, first_home_ns=2000,
                           peak_kib=1000 + process, final_rev=81, save_sha256=check.FINAL_SAVE,
                           responses_sha256="a" * 64, samples_ns=rows))
    return dict(binary_sha256="b" * 64, warmups=4, processes=groups)


class Samples(unittest.TestCase):
    def test_schedule(self):
        trips = list(schedule())
        self.assertEqual(len(trips), 20)
        for i, (cycle, node, steps) in enumerate(trips):
            self.assertEqual((cycle, node), (i + 1, i % 3))
            self.assertEqual([step[0] for step in steps], list(check.MODES))
            self.assertEqual([step[1] for step in steps],
                             ["/play/travel", "/play/gather", "/play/travel", "/play/sell"])
            rev = 4 * i + 1
            self.assertEqual([step[2] for step in steps], [
                dict(rev=rev, destination=1), dict(rev=rev + 1, node=node, turns=30),
                dict(rev=rev + 2, destination=0), dict(rev=rev + 3, item=node, quantity=1)])
            for j, (_, _, _, _, raw) in enumerate(steps):
                fields = list(map(int, raw.split()[1:]))
                self.assertEqual(fields[:2], [rev + j + 1, 64_625 - 30 * (i + int(j >= 1))])
                self.assertEqual(fields[21:23], [i + int(j == 3), i + int(j >= 1)])
                self.assertEqual(fields[42 + node], int(j in (1, 2)))
        self.assertEqual(sha256(raw).hexdigest(), check.FINAL_SAVE)

    def test_median_nearest_rank_and_units(self):
        lines = check.table(run_data(), run_data(2))
        self.assertIn("| Gather (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |", lines)
        self.assertIn("| Sum of four requests (ms) | 128 | 258.0000 | 488.0000 | 516.0000 | 976.0000 |", lines)
        self.assertIn("| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |", lines)

    def test_partial_or_skewed(self):
        for change in (lambda p: p.pop(), lambda p: p.reverse(),
                       lambda p: p[0].pop("save_sha256"),
                       lambda p: p[0]["samples_ns"].pop(),
                       lambda p: p[0]["samples_ns"].reverse(),
                       lambda p: p[0]["samples_ns"][0].pop("return"),
                       lambda p: p[0]["samples_ns"][0].update(node=0)):
            data = run_data()
            change(data["processes"])
            with self.assertRaises(ValueError):
                check.validate(data)

    def test_invalid_observations(self):
        for key, value in (("final_rev", 80), ("final_rev", 81.0), ("save_sha256", "e" * 64),
                           ("responses_sha256", "d" * 64), ("ready_ns", True),
                           ("first_home_ns", 1000), ("peak_kib", 0)):
            data = run_data()
            data["processes"][2][key] = value
            with self.assertRaises(ValueError):
                check.validate(data)
        for bad in (True, 0, -1, 2.0, "3"):
            data = run_data()
            data["processes"][3]["samples_ns"][7]["sell"] = bad
            with self.assertRaises(ValueError):
                check.validate(data)

    def test_incompatible_runs(self):
        changed = run_data()
        changed["binary_sha256"] = "c" * 64
        with self.assertRaises(ValueError):
            check.table(run_data(), changed)
        changed = run_data()
        for group in changed["processes"]:
            group["responses_sha256"] = "e" * 64
        with self.assertRaises(ValueError):
            check.table(run_data(), changed)

    def test_replays(self):
        field = deepcopy(check.FIELD)
        service = check.read("compare", check.REALM / "results")
        with self.assertRaises(ValueError):
            check.evidence(field, service, check.UPGRADE)
        service["replay_sha256"] = check.SERVICE_REPLAY
        check.evidence(field, service, check.UPGRADE)
        for key, value in (("oracle_sha256", "a" * 64), ("replay_sha256", "b" * 64), ("games", 20)):
            with self.assertRaises(ValueError):
                check.evidence(dict(field, **{key: value}), service, check.UPGRADE)
        with self.assertRaises(ValueError):
            check.evidence(field, service, {"passed": []})
        with self.assertRaises(ValueError):
            check.evidence(field, dict(service, submissions=297), check.UPGRADE)
        field["refused"]["STALE_FORM"] = True
        with self.assertRaises(ValueError):
            check.evidence(field, service, check.UPGRADE)

    def test_timing_directory_only(self):
        previous = check.REALM / "results" / "compare.json"
        baseline = json.loads(previous.read_bytes())
        files = {previous: baseline,
                 check.HERE / "compare.json": dict(baseline, replay_sha256=check.SERVICE_REPLAY),
                 check.HERE / "field_compare.json": check.FIELD,
                 check.HERE / "upgrade.json": check.UPGRADE,
                 Path("fresh/timing.json"): run_data(),
                 Path("fresh/repeat.json"): run_data(2)}
        with (patch.object(Path, "read_bytes", lambda path: json.dumps(files[path]).encode()),
              patch("builtins.print") as output,
              patch.object(sys, "argv", ["check.py", "--timings", "fresh"])):
            check.main()
        output.assert_called_once_with(*check.table(run_data(), run_data(2)), sep="\n")
