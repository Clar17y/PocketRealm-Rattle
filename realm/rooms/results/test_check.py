"""Offline synthetic controls for the site benchmark and evidence reader."""
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.rooms.results import check
import site_bench as bench


def run_data(scale=1):
    expected = bench.schedule()[2]
    groups = []
    for i in range(1, 9):
        samples = []
        for cycle in range(5, 21):
            ns = (16 * (i - 1) + cycle - 4) * scale * 1_000_000
            samples.append(dict(cycle=cycle, room=ns, replay=ns // 10))
        groups.append(dict(process=i, ready_ns=i * 10**6, first_sites_ns=i * 2 * 10**6,
                           elapsed_ns=i * 10**9, peak_kib=1000 + i, **deepcopy(expected),
                           responses_sha256="a" * 64, samples_ns=samples))
    return dict(binary_sha256="b" * 64, warmups=4, processes=groups)


def receipt(plan):
    reward = f" {plan.special} Rat Hide Gloves" if plan.special else ""
    return (f"Save {plan.rev + 1} Site cleared Site #{plan.site} · Room 1 of 1 "
            f"2 rounds · Spent 100 turns +8 Melee XP · +2 character XP "
            f"Your HP {plan.hp} → {plan.hp - plan.damage} {plan.drop}{reward}").encode()


class Projection(unittest.TestCase):
    def test_all_commits(self):
        start, cycles, result = bench.schedule()
        self.assertEqual(len(cycles), 20)
        before = list(map(int, start.split()[1:]))
        self.assertTrue(start.startswith(b"PR5 "))
        self.assertEqual(before[272:274], [0, 20])
        self.assertEqual(before[-9:], [1, 42, 2, 22, 0, 0, 2, 0, 0])
        history = before[-32:]
        stream = sha256(start)
        for i, plan in enumerate(cycles, 1):
            stream.update(plan.save)
            tag, *fields = plan.save.split()
            x = list(map(int, fields))
            self.assertEqual((tag, plan.rev, plan.site), (b"PR6", 36 + i, 23 - i))
            self.assertEqual(x[:3], [37 + i, 64000 - 100 * i, 51])
            self.assertEqual(x[5:11:2], [before[5] - plan.damage, 202, 53])
            self.assertEqual(x[22], 192 + 2 * i)
            self.assertEqual(x[63:67], [1_000_000 + 8 * i, 8 * i, bench.NOW, 99])
            self.assertEqual(x[72:249], [0] * 177)
            self.assertEqual(x[249:282], [int(i >= 12), bench.NOW, 23 - i, 1, 1, before[5], 202, 53,
                                          100, before[20], 119, 2] + [1, 0, 0] * 2 + [0] * 9
                             + [1, 1, 0, int(i > 12), 8, 2])
            self.assertEqual(x[282:307], [5400, 0, 23, int(i >= 13)] + [0] * 20 + [20 - i])
            remaining = [[k, bench.NOW, 0, 0, 2] + [1, 0, 0, 1] * 2 for k in range(3, 23 - i)]
            self.assertEqual(x[307:], sum(remaining, []) + [0] + history)
            before = x
        self.assertEqual((x[5], x[20], x[67:72]), (93, 1912471925, [36, 31, 0, 0, 0]))
        self.assertEqual(stream.hexdigest(), result["saves_sha256"])
        self.assertEqual(sha256(plan.save).hexdigest(), result["save_sha256"])

    def test_rate_edges(self):
        # Last passing and first failing u32 words for each exact percentage.
        def trial(hit=0, recipe=0, item=0, known=0):
            words = [hit, 0, 0, 0xffffffff, 0, 0, 0, 0, 0, 0, recipe, item, 0, 0, 0]
            with patch.object(bench, "word", side_effect=words):
                return bench.mice(0, known)[-2:]

        hit, recipe, item = [(n * 2**32 + 999) // 1000 for n in (950, 6, 15)]
        self.assertEqual(trial(hit - 1, recipe - 1), (1, 0))
        with self.assertRaises(AssertionError):
            trial(hit)
        self.assertEqual(trial(recipe=recipe, item=item - 1), (0, 1))
        self.assertEqual(trial(recipe=recipe, item=item), (0, 0))
        self.assertEqual(trial(known=1), (0, 1))

    def test_receipt(self):
        plan = bench.schedule()[1][2]
        page = receipt(plan)
        bench.verify_page((200, page), plan)
        for text in ("Save 40", "Site cleared", "#20", "2 rounds", "100 turns", "+8 Melee XP",
                     "+2 character XP", "125 → 123", plan.drop):
            with self.subTest(text=text), self.assertRaises(AssertionError):
                bench.verify_page((200, page.replace(text.encode(), b"?")), plan)
        with self.assertRaises(AssertionError):
            bench.verify_page((409, page), plan)
        for special in bench.schedule()[1][11:13]:
            with self.assertRaises(AssertionError):
                bench.verify_page((200, receipt(special).replace(special.special.encode(), b"?")), special)

    def simulate(self, fault=None):
        start, cycles, result = bench.schedule()
        save = Mock()
        save.read_bytes.return_value = start
        save.parent.glob.return_value = []
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        calls = []

        def timed(port, path, form=None):
            plan = cycles[len(calls) // 2]
            post = len(calls) % 2 == 0
            calls.append(path)
            self.assertEqual(path, "/play/room" if post else "/room-log")
            self.assertEqual(form, dict(rev=plan.rev, site=plan.site) if post else None)
            if post:
                save.read_bytes.return_value = plan.save + (b" " if fault == "save" else b"")
            elif fault == "rewrite":
                save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            elif fault == "mutation":
                save.read_bytes.return_value = b"changed"
            page = receipt(plan) if post or fault != "replay" else b"other"
            return (200, page), len(calls)

        first = (200, "Save 37 Discovered sites · 20".encode())
        with patch.object(bench, "fixture", return_value=nullcontext(save)), \
                patch.object(bench, "instance", return_value=nullcontext((42, SimpleNamespace(pid=123)))), \
                patch.object(bench, "request", return_value=first) as request, \
                patch.object(bench, "timed", timed), patch.object(bench, "perf_counter_ns", side_effect=[7, 9, 12, 1007]), \
                patch.object(Path, "read_text", return_value="VmRSS: 12 kB\nVmHWM: 123 kB\n"):
            group = bench.group(None, None, 1, start, cycles, result)
            request.assert_called_once_with(42, "/sites")
        self.assertEqual(len(calls), 40)
        return group

    def test_request_order_and_preservation(self):
        group = self.simulate()
        self.assertEqual([group[k] for k in check.METRICS], [2, 5, 1000, 123])
        self.assertEqual(group["samples_ns"], [
            dict(cycle=i, room=2 * i - 1, replay=2 * i) for i in range(5, 21)])
        for fault in ("save", "rewrite", "mutation", "replay"):
            with self.subTest(fault=fault), self.assertRaises(AssertionError):
                self.simulate(fault)


class Timings(unittest.TestCase):
    def test_percentiles(self):
        lines = check.table(run_data(), run_data(2))
        self.assertEqual(lines[2], "| Room (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |")
        self.assertEqual(lines[3], "| Replay (ms) | 128 | 6.4500 | 12.2000 | 12.9000 | 24.4000 |")
        self.assertEqual(lines[-1], "| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |")

    def test_bad_runs(self):
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[1].pop("final_seed"), lambda p: p[0].update(final_sites=False),
            lambda p: p[0].update(final_hp=94), lambda p: p[0].update(extra=1),
            lambda p: p[0].update(ready_ns=2_000_000), lambda p: p[0].update(elapsed_ns=100_000_000),
            lambda p: p[0]["counts"].update(gear=True), lambda p: p[2]["counts"].update(spent=1000),
            lambda p: p[0]["samples_ns"].pop(), lambda p: p[1]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"][0].update(room=p[0]["samples_ns"][0].pop("room")),
            lambda p: p[2]["samples_ns"][0].update(cycle=4), lambda p: p[0]["samples_ns"][1].pop("room"),
        ):
            run = run_data()
            change(run["processes"])
            with self.assertRaises(ValueError):
                check.validate(run)
        for key in (*check.METRICS, "cycle", *check.MODES):
            for value in (0, -1, True, 5.0, "5", None, 2**63):
                run = run_data()
                group = run["processes"][0]
                target = group if key in check.METRICS else group["samples_ns"][0]
                target[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        first = run_data()
        for other in ({}, dict(run_data(), warmups=4.0), dict(run_data(2), binary_sha256="c" * 64), first):
            with self.assertRaises(ValueError):
                check.table(first, other)
        for key in ("save_sha256", "saves_sha256", "responses_sha256"):
            for n in (1, 8):
                run = run_data(2)
                for group in run["processes"][:n]:
                    group[key] = "f" * 64
                with self.assertRaises(ValueError):
                    check.table(first, run)
        with patch.object(Path, "read_bytes", return_value=b'{"warmups":4,"warmups":4}'):
            with self.assertRaises(ValueError):
                check.read("timing", check.HERE)


def synthetic():
    probe = dict(revision=check.REVISION, input_sha256="1" * 64, output_sha256="2" * 64)
    branches = [dict(family=f, rooms=r, automatic=a, rows=110, unlock=16, item=8,
                     pairedFallbackItems=4 if f == 2 else 8)
                for r, a in ((1, 1), (2, 1), (2, 2)) for f in range(3)]
    return {
        "room_replay": dict(probe, rooms=500, variants=242, sizes=[100] * 5, rounds=3000, draws=9000,
                            actions=dict(attack=4000), counts=dict(
                                cleared=400, defeated=100, partialDefeats=50, survivingAtLimit=2,
                                secondStarts=20, exhausted=10, defences=10, cascades=50, cascadeHits=40,
                                effectTicks=12, playerHits=1500, mobHits=1200)),
        "coffer_replay": dict(probe, rows=990, branches=branches, recipes=[846, 48, 48, 24, 24],
                              gear=[918, 24, 24, 12, 12], eliteKills=[90] * 11, materialRolls={"3": 990},
                              stackHits=dict(zip(check.STACKS, [240, 200, 330, 330, 99] + [0] * 6 + [15]))),
        "site_compare": dict(revision=check.REVISION, oracle_sha256="3" * 64, replay_sha256="4" * 64,
                             games=100, submissions=133, accepted=dict(room=120, abandon=5),
                             refused=dict(STALE_FORM=1, NOT_FOUND=1, SITE_DECAYED=1, INSUFFICIENT_TURNS=1,
                                          STOCK_LIMIT=1, WRONG_ZONE=1, IS_RECOVERING=1, NO_HP=1),
                             outcomes=dict(cleared=35, site_cleared=55, knockout=10,
                                           wounded_escape=10, clean_escape=10),
                             layouts={f"{f}/{r}": 20 for f in range(3) for r in (1, 2)},
                             defeats=dict(partial=10, intact=20, round_limit=2),
                             rewards=dict(gear_1=1, gear_2=1, gear_3=1, gear_4=1,
                                          recipe_1=1, recipe_2=1, recipe_3=1, recipe_4=1,
                                          elite=15, already_known=2, skipped_room=4)),
        "site_restart": dict(passed=["restart", "duplicate"], rejected=10),
    }


def build_data():
    files = {name: json.dumps(data).encode() for name, data in synthetic().items()}
    observations = {name: dict(result_sha256=sha256(raw).hexdigest(),
                               binary_sha256=("e" if name in check.PROBES else "b") * 64)
                    for name, raw in files.items()}
    return dict(binary_sha256="b" * 64, probe_sha256="e" * 64, native_tests=8, binary_bytes=100,
                source_sha256=dict.fromkeys(check.SOURCES, "f" * 64), observations=observations), files


class Evidence(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_binding(self):
        build, files = build_data()
        check.verify_build(build)
        with patch.object(check, "SOURCE_COUNT", None):
            check.verify_build(dict(build, source_count=len(check.SOURCES)))
            with self.assertRaises(ValueError):
                check.verify_build(dict(build, source_count=len(check.SOURCES) + 1))
        with patch.object(Path, "read_bytes", lambda path: files[path.stem]):
            check.observations(build)
            for name in files:
                bad = deepcopy(build)
                record = bad["observations"][name]
                record["binary_sha256"] = ("b" if name in check.PROBES else "e") * 64
                with self.assertRaises(ValueError):
                    check.verify_build(bad)
                bad = deepcopy(build)
                bad["observations"][name]["result_sha256"] = "c" * 64
                with self.assertRaises(ValueError):
                    check.observations(bad)
        for change in (
            lambda b: b.pop("binary_sha256"), lambda b: b.update(probe_sha256="E" * 64),
            lambda b: b.update(native_tests=True), lambda b: b.update(source_count=False),
            lambda b: b["observations"].pop("site_restart"),
            lambda b: b["observations"]["room_replay"].update(result_sha256=123),
            lambda b: b["source_sha256"].pop(check.SOURCES[0]),
            lambda b: b["source_sha256"].update({check.SOURCES[0]: True}),
        ):
            bad = deepcopy(build)
            change(bad)
            with self.assertRaises(ValueError):
                check.verify_build(bad)
        with patch.object(Path, "is_file", return_value=True), patch.object(Path, "read_bytes", return_value=b"x"):
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(build, True)

    def test_observation_corruption(self):
        for name, path, bad in (
            ("room_replay", ("revision",), "other"), ("room_replay", ("output_sha256",), None),
            ("room_replay", ("rounds",), 50001), ("room_replay", ("sizes", 2), 100.0),
            ("room_replay", ("counts", "partialDefeats"), True),
            ("room_replay", ("counts", "cascadeHits"), 51), ("room_replay", ("actions", "attack"), -1),
            ("coffer_replay", ("rows",), 989), ("coffer_replay", ("stackHits", "Oak Log"), False),
            ("coffer_replay", ("branches", 0, "family"), False),
            ("coffer_replay", ("branches", 1, "pairedFallbackItems"), 7),
            ("coffer_replay", ("branches", 2, "unlock"), 15), ("coffer_replay", ("gear", 4), 0),
            ("site_compare", ("submissions",), 131), ("site_compare", ("accepted", "room"), 119),
            ("site_compare", ("rewards", "gear_1"), True), ("site_compare", ("layouts", "0/2"), 19),
            ("site_compare", ("defeats", "partial"), 11), ("site_compare", ("defeats", "round_limit"), 31),
            ("site_restart", ("passed",), ["same", "same"]), ("site_restart", ("rejected",), True),
        ):
            data = synthetic()[name]
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = bad
            with self.subTest(name=name, path=path), self.assertRaises(ValueError):
                check.evidence(name, data)

    def test_recorded_report_and_external_timings(self):
        first, repeat = run_data(), run_data(2)
        build, files = build_data()
        files.update(build=json.dumps(build).encode(), timing=json.dumps(first).encode(),
                     repeat=json.dumps(repeat).encode())
        report = "\n".join(check.table(first, repeat))
        with patch.object(Path, "read_bytes", lambda path: files[path.stem]), \
                patch.object(sys, "argv", ["check.py"]), patch("builtins.print") as output:
            with patch.object(Path, "read_text", return_value=report):
                check.main()
                self.assertEqual(output.call_args.args, tuple(report.splitlines()))
            for bad in ("", report + "\n" + report, report.replace("244.0000", "244.0001")):
                with patch.object(Path, "read_text", return_value=bad), self.assertRaises(ValueError):
                    check.main()
            files.pop("build")
            with patch.object(sys, "argv", ["check.py", "--timings", "synthetic"]):
                check.main()


if __name__ == "__main__":
    unittest.main()
