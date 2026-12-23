"""Synthetic projections and negative controls. No server or recorded JSON needed."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.wilds.results import check

sys.path.insert(0, str(check.REALM / "checks"))
import hunt_bench as bench


def run_data(scale=1):
    groups = []
    for process in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = ((process - 1) * 16 + cycle - 4) * scale * 1_000_000
            rows.append(dict(cycle=cycle, fight=ns, replay=ns // 10))
        groups.append(dict(process=process, ready_ns=process * 1_000_000, first_hunt_ns=process * 2_000_000,
                           peak_kib=1000 + process, counts=check.COUNTS.copy(), final_rev=40,
                           save_sha256=check.FINAL_SAVE, saves_sha256=check.SAVE_STREAM,
                           responses_sha256="a" * 64, samples_ns=rows))
    return dict(binary_sha256="b" * 64, warmups=4, processes=groups)


def build_data():
    return dict(binary_sha256="b" * 64, binary_bytes=1234, native_tests=10, probe_sha256="e" * 64,
                source_sha256={name: sha256(b"source").hexdigest() for name in check.SOURCES},
                observations={name: dict(binary_sha256=("e" if name == "wild_fights" else "b") * 64,
                                         result_sha256=sha256(json.dumps(data).encode()).hexdigest())
                              for name, data in (("wild_fights", WILD), ("hunt_compare", COMPARE),
                                                 ("hunt_restart", RESTART))})


WILD = dict(check.WILD, input_sha256="e" * 64, output_sha256="f" * 64)
COMPARE = dict(revision="49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31", oracle_sha256="a" * 64,
               games=1, submissions=3, accepted={"fight": 2}, refused={"STALE_FORM": 1},
               outcomes={"victory": 2}, replay_sha256="d" * 64)
RESTART = dict(passed=["upgrade", "replay"])


class Projection(unittest.TestCase):
    def test_commits(self):
        initial, cycles = bench.schedule()
        self.assertEqual(len(cycles), 20)
        self.assertEqual(initial.split()[0], b"PR2")
        before = list(map(int, initial.split()[1:]))
        self.assertEqual((len(before), before[0], before[1], before[17], before[20]), (48, 1, 64000, 1, 7315))
        saves = sha256(initial)
        for i, plan in enumerate(cycles, 1):
            saves.update(plan.fight_save)
            tag, *fields = plan.fight_save.split()
            x = list(map(int, fields))
            self.assertEqual((tag, len(x), plan.rev), (b"PR4", 249, 2 * i - 1))
            self.assertEqual(x[:2], [plan.rev + 1, before[1] - 50])
            self.assertEqual(x[5:11:2], [plan.history[-1][1], 93, 53])
            self.assertEqual(x[17:20], before[17:20])
            self.assertEqual(x[22], i)
            self.assertEqual(x[48:63], [0] * 7 + [0, 0, bench.NOW, 0] * 2)
            self.assertEqual(x[63:67], [4 * i, 4 * i, bench.NOW, int(i == 20)])
            self.assertEqual(x[72:237], [0] * 18 + [1, i] + [0] * 145)
            word = (before[20] * 1664525 + 1013904223) % 2**32
            self.assertEqual(x[237:], [bench.NOW, 1, 0, 125, 103, 53, 1, 0, word, 0, 4, 1])
            if i < 20:
                saves.update(plan.rest_save)
                before = list(map(int, plan.rest_save.split()[1:]))
                x[0] += 1
                x[1] -= max(2, (127 - x[5]) // 3)
                x[5], x[7] = 125, 103
                self.assertEqual(before, x)
        self.assertIsNone(plan.rest_save)
        self.assertEqual((x[1], x[20], x[67:72]), (62745, 1892872506, [11, 6, 0, 0, 0]))
        self.assertEqual(sum(len(c.history) for c in cycles), check.COUNTS["rounds"])
        self.assertEqual(sum(c.rest_cost for c in cycles), check.COUNTS["rest_turns"])
        self.assertEqual(sha256(plan.fight_save).hexdigest(), check.FINAL_SAVE)
        self.assertEqual(saves.hexdigest(), check.SAVE_STREAM)

    def test_fight_log(self):
        plan = bench.schedule()[1][0]
        page = "<span>Save 2</span><h1>Victory</h1>\n<h2>Field Mouse</h2>" + "".join(
            f"<summary>Round {n} <span>{hp} HP · {enemy} HP</span></summary>"
            for n, hp, enemy in plan.history)
        bench.verify_fight((200, page.encode()), plan)
        for old, new in (("Save 2", "Save 1"), ("Victory", "Draw"), ("Mouse", "Rat"),
                         ("Round 1 ", "Round 2 "), ("0 HP</span>", "1 HP</span>")):
            with self.assertRaises(AssertionError):
                bench.verify_fight((200, page.replace(old, new).encode()), plan)

    def test_replay_preservation(self):
        fight = (200, b"fight")
        original = SimpleNamespace(st_ino=1, st_mtime_ns=2)
        for body, raw, inode, stamp in ((b"fight", b"save", 1, 2), (b"old", b"save", 1, 2),
                                        (b"fight", b"bad", 1, 2), (b"fight", b"save", 3, 2),
                                        (b"fight", b"save", 1, 4)):
            save = Mock()
            save.parent.glob.return_value = []
            save.stat.side_effect = [original, SimpleNamespace(st_ino=inode, st_mtime_ns=stamp)]
            save.read_bytes.side_effect = [b"save", raw]
            with patch.object(bench, "timed", return_value=((200, body), 123)) as get:
                if (body, raw, inode, stamp) == (b"fight", b"save", 1, 2):
                    self.assertEqual(bench.replay(1234, save, fight), (fight, 123))
                else:
                    with self.assertRaises(AssertionError):
                        bench.replay(1234, save, fight)
                get.assert_called_once_with(1234, "/encounter")


class Reader(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_distributions(self):
        self.assertEqual(check.table(run_data(), run_data(2))[2:], [
            "| Fight (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |",
            "| Replay (ms) | 128 | 6.4500 | 12.2000 | 12.9000 | 24.4000 |",
            "| Ready (ms) | 8 | 4.5000 | 8.0000 | 4.5000 | 8.0000 |",
            "| First hunt response (ms) | 8 | 9.0000 | 16.0000 | 9.0000 | 16.0000 |",
            "| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |",
        ])

    def test_shape_order_and_counts(self):
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[0].update(extra=1), lambda p: p[0].pop("final_rev"),
            lambda p: p[1].update(final_rev=40.0), lambda p: p[2].update(peak_kib=0),
            lambda p: p[3].update(ready_ns=8_000_000), lambda p: p[4].update(first_hunt_ns=True),
            lambda p: p[0]["counts"].update(rest_turns=254), lambda p: p[1]["counts"].update(fights=20.0),
            lambda p: p[2]["samples_ns"].pop(), lambda p: p[3]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"][0].update(cycle=4), lambda p: p[1]["samples_ns"][1].pop("fight"),
            lambda p: p[0]["samples_ns"][1].update(total=10),
            lambda p: p[1]["samples_ns"][1].update(fight=p[1]["samples_ns"][1].pop("fight")),
        ):
            run = run_data()
            change(run["processes"])
            with self.assertRaises(ValueError):
                check.validate(run)
        for field in ("cycle", "fight", "replay"):
            for value in (0, -1, True, 5.0, "5", None):
                run = run_data()
                run["processes"][2]["samples_ns"][0][field] = value
                with self.assertRaises(ValueError):
                    check.validate(run)

    def test_run_and_repeat(self):
        for run in (None, {}, dict(run_data(), warmups=4.0), dict(run_data(), extra=True),
                    dict(run_data(), binary_sha256="g" * 64), dict(run_data(2), binary_sha256="c" * 64),
                    run_data()):
            with self.assertRaises(ValueError):
                check.table(run_data(), run)
        for field in ("save_sha256", "saves_sha256", "responses_sha256"):
            for n in (1, 8):
                other = run_data(2)
                for group in other["processes"][:n]:
                    group[field] = "c" * 64
                with self.assertRaises(ValueError):
                    check.table(run_data(), other)
        with patch.object(Path, "read_bytes", return_value=b'{"warmups":4,"warmups":4}'):
            with self.assertRaises(ValueError):
                check.read("timing", check.HERE)

    def test_evidence(self):
        check.evidence(WILD, COMPARE, RESTART)
        for bad in (dict(WILD, rounds=150110.0), dict(WILD, draws=911925),
                    dict(WILD, counts=dict(WILD["counts"], victory=3718, draw=60)),
                    dict(WILD, input_sha256="x" * 64)):
            with self.assertRaises(ValueError):
                check.evidence(bad, COMPARE, RESTART)
        for bad in ({"games": 1}, dict(COMPARE, games=True), dict(COMPARE, submissions=4), dict(COMPARE, revision="other"),
                    dict(COMPARE, outcomes={"draw": 1}), dict(COMPARE, replay_sha256=None)):
            with self.assertRaises(ValueError):
                check.evidence(WILD, bad, RESTART)
        for bad in ({"status": "ok"}, {"passed": ["upgrade"] * 2}):
            with self.assertRaises(ValueError):
                check.evidence(WILD, COMPARE, bad)

    def test_manifest_and_source_drift(self):
        build = build_data()
        with patch.object(Path, "read_bytes", return_value=b"source") as read:
            check.verify_build(build)
            read.assert_not_called()
            check.verify_build(build, True)
            read.return_value = b"edited"
            check.verify_build(build)
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(build, True)
        for bad in (dict(build, binary_bytes=True), dict(build, binary_sha256="abc"),
                    dict(build, native_tests=0), dict(build, source_sha256={}),
                    dict(build, source_sha256={**build["source_sha256"], "../outside": "a" * 64})):
            with self.assertRaises(ValueError):
                check.verify_build(bad)

    def test_observations_are_bound_to_result_and_program(self):
        files = dict(wild_fights=WILD, hunt_compare=COMPARE, hunt_restart=RESTART)
        with patch.object(Path, "read_bytes", lambda p: json.dumps(files[p.stem]).encode()):
            check.observations(build_data())
            for name in files:
                build = build_data()
                build["observations"][name]["result_sha256"] = "0" * 64
                with self.assertRaisesRegex(ValueError, "recorded " + name):
                    check.observations(build)
                build = build_data()
                build["observations"][name]["binary_sha256"] = "f" * 64
                with self.assertRaisesRegex(ValueError, "executable identity"):
                    check.observations(build)

    def test_cli_and_report(self):
        first, repeat = run_data(), run_data(2)
        lines = check.table(first, repeat)
        files = {"timing": first, "repeat": repeat}
        with (patch.object(Path, "read_bytes", lambda p: json.dumps(files[p.stem]).encode()),
              patch.object(Path, "read_text", return_value="\n".join(lines)) as report,
              patch("builtins.print") as output, patch.object(sys, "argv", ["check.py", "--timings", "fresh"])):
            check.main()
            report.assert_not_called()
            output.assert_called_once_with(*lines, sep="\n")
            files.update(build=build_data(), wild_fights=WILD, hunt_compare=COMPARE, hunt_restart=RESTART)
            sys.argv = ["check.py"]
            check.main()
            files["build"]["binary_sha256"] = "c" * 64
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()
            files["build"] = build_data()
            for row in range(2, len(lines)):
                for cell in range(3, 7):
                    cells = lines[row].split("|")
                    cells[cell] = " 0 "
                    report.return_value = "\n".join(lines[:row] + ["|".join(cells)] + lines[row + 1:])
                    with self.assertRaisesRegex(ValueError, "stale timings"):
                        check.main()


if __name__ == "__main__":
    unittest.main()
