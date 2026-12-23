"""Offline workshop checks using synthetic measurements only."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import check

sys.path.insert(0, str(check.REALM / "checks"))
from work_bench import schedule, verify_receipt
from work_restart import CASES


def run_data(scale=1):
    groups = []
    for process in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16 * (process - 1) + cycle - 4) * scale * 1_000_000
            rows.append({"cycle": cycle, "outward": ns, "gather": ns, "return": ns,
                         "craft": ns, "sell-goods": ns})
        groups.append(dict(process=process, ready_ns=1000, first_home_ns=2000,
                           peak_kib=1000 + process, final_rev=101, save_sha256=check.FINAL_SAVE,
                           responses_sha256="a" * 64, samples_ns=rows))
    return dict(binary_sha256="b" * 64, warmups=4, processes=groups)


class Samples(unittest.TestCase):
    def test_schedule(self):
        trips = list(schedule())
        self.assertEqual(len(trips), 20)
        for i, (cycle, steps) in enumerate(trips):
            self.assertEqual(cycle, i + 1)
            self.assertEqual([step[0] for step in steps], list(check.MODES))
            self.assertEqual([step[1] for step in steps], [
                "/play/travel", "/play/gather", "/play/travel", "/play/craft", "/play/sell-goods"])
            rev = 5 * i + 1
            self.assertEqual([step[2] for step in steps], [
                dict(rev=rev, destination=1), dict(rev=rev + 1, node=0, turns=60),
                dict(rev=rev + 2, destination=0), dict(rev=rev + 3, recipe=0, quantity=1),
                dict(rev=rev + 4, item=0, quantity=1)])
            for j, (_, _, _, _, raw) in enumerate(steps):
                tag, *fields = raw.split()
                f = list(map(int, fields))
                mined, crafted, sold = i + (j >= 1), i + (j >= 3), i + (j == 4)
                self.assertEqual((tag, len(f)), (b"PR3", 63) if crafted else (b"PR2", 48))
                self.assertEqual(f[:2], [rev + j + 1, 64_625 - 60 * mined - 5 * crafted])
                self.assertEqual(f[17:19], [1, 0] if j < 2 else [0, 1])
                xp = 3 * mined + 2 * crafted
                self.assertEqual(f[21:25], [sold, xp, int(xp >= 80), 80 - 2 * mined])
                self.assertEqual((f[30], f[33]), (10 * mined, int(mined >= 8)))
                rubies = 2 * (mined >= 1) + (mined >= 16) + (mined >= 19)
                self.assertEqual(f[42:48], [2 * (mined - crafted), 0, 0, rubies, 0, 0])
                if crafted:
                    self.assertEqual(f[48:55], [crafted - sold] + [0] * 6)
                    self.assertEqual((f[55], f[58]), (8 * crafted, int(crafted >= 10)))
        self.assertEqual(sha256(raw).hexdigest(), check.FINAL_SAVE)

    def test_receipts(self):
        message = "Sold 1 × Copper Ingot · +1 gold"
        notice = f'<div class="notice" role="status">Saved · {message}</div>'
        rev = "<span>Save 6</span>"
        verify_receipt((200, (notice + rev).encode()), 6, message)
        for body in (rev, notice, notice + notice + rev, notice + rev + rev,
                     notice.replace("+1", "+2") + rev, notice + rev.replace("6", "5")):
            with self.assertRaises(AssertionError):
                verify_receipt((200, body.encode()), 6, message)

    def test_median_nearest_rank_and_units(self):
        lines = check.table(run_data(), run_data(2))
        self.assertIn("| Craft (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |", lines)
        self.assertIn("| Sum of five requests (ms) | 128 | 322.5000 | 610.0000 | 645.0000 | 1220.0000 |", lines)
        self.assertIn("| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |", lines)

    def test_shape_and_order(self):
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[1].update(process=1),
            lambda p: p[0].pop("responses_sha256"), lambda p: p[0].update(port=1234),
            lambda p: p[0]["samples_ns"].pop(), lambda p: p[0]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"][0].pop("craft"),
            lambda p: p[0]["samples_ns"][0].update(sell=123),
            lambda p: p[0]["samples_ns"][0].update(cycle=4),
            lambda p: p[0]["samples_ns"][0].update(craft=p[0]["samples_ns"][0].pop("craft")),
        ):
            data = run_data()
            change(data["processes"])
            with self.assertRaises(ValueError):
                check.validate(data)

    def test_values(self):
        for data in (None, {}, dict(run_data(), warmups=4.0), dict(run_data(), binary_sha256="x" * 64),
                     dict(run_data(), extra=True), dict(run_data(), processes={})):
            with self.assertRaises(ValueError):
                check.validate(data)
        for key, value in (("process", True), ("process", 1.0), ("final_rev", 100), ("final_rev", 101.0),
                           ("save_sha256", "e" * 64), ("responses_sha256", "d" * 64),
                           ("ready_ns", True), ("first_home_ns", 1000), ("peak_kib", 0)):
            data = run_data()
            data["processes"][0][key] = value
            with self.assertRaises(ValueError):
                check.validate(data)
        for key in ("cycle", *check.MODES):
            for bad in (True, 0, -1, 5.0, "5"):
                data = run_data()
                data["processes"][3]["samples_ns"][0][key] = bad
                with self.assertRaises(ValueError):
                    check.validate(data)

    def test_incompatible_repeat(self):
        other = run_data()
        other["binary_sha256"] = "c" * 64
        with self.assertRaises(ValueError):
            check.table(run_data(), other)
        other = run_data()
        for group in other["processes"]:
            group["responses_sha256"] = "e" * 64
        with self.assertRaises(ValueError):
            check.table(run_data(), other)

    def test_replays(self):
        self.assertEqual(sum(check.WORK["accepted"].values()), 66)
        self.assertEqual(sum(check.WORK["refused"].values()), 62)
        check.evidence(check.WORK, {"passed": [case.__name__ for case in CASES]})
        for key, value in (("games", 22), ("submissions", 128.0), ("oracle_sha256", "a" * 64),
                           ("replay_sha256", "b" * 64)):
            with self.assertRaises(ValueError):
                check.evidence(dict(check.WORK, **{key: value}), check.RESTART)
        for field, key, value in (("accepted", "craft", 35), ("refused", "INVALID_QUANTITY", True)):
            changed = deepcopy(check.WORK)
            changed[field][key] = value
            with self.assertRaises(ValueError):
                check.evidence(changed, check.RESTART)
        with self.assertRaises(ValueError):
            check.evidence(check.WORK, {"passed": check.RESTART["passed"][:-1]})

    def test_timing_directory_only(self):
        for root, options in ((check.HERE, []), (Path("fresh"), ["--timings", "fresh"])):
            files = {check.HERE / "work_compare.json": check.WORK,
                     check.HERE / "work_restart.json": check.RESTART,
                     root / "timing.json": run_data(), root / "repeat.json": run_data(2)}
            build_path = check.HERE / "build.json"
            files[build_path] = dict(json.loads(build_path.read_bytes()),
                                     binary_sha256=run_data()["binary_sha256"])
            report = "\n".join(check.table(run_data(), run_data(2)))
            with (patch.object(Path, "read_bytes", lambda path: json.dumps(files[path]).encode()),
                  patch.object(Path, "read_text", return_value=report),
                  patch("builtins.print") as output, patch.object(sys, "argv", ["check.py", *options])):
                check.main()
            output.assert_called_once_with(*check.table(run_data(), run_data(2)), sep="\n")
