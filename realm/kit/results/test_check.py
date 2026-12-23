"""Synthetic equipment schedules and offline evidence controls. No server runs."""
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
from realm.kit.results import check
import gear_bench as bench


def html(plan, receipt=True):
    hp = 125 if plan.belt == 26 else 128
    notice = (f'<div class="notice" role="status">Saved · {plan.receipt}</div>'
              if receipt and plan.receipt else "")
    return (f"{notice}<h1>Equipment</h1><b>{hp} / {hp} HP</b> · {plan.turns:,} turns · {plan.gold} gold</p>"
            f"<b>{plan.used} / 24 slots used</b><button>Remove #{plan.belt}</button>Save {plan.rev}").encode()


class Campaign(unittest.TestCase):
    def test_every_commit(self):
        start, cycles, result = bench.schedule()
        self.assertEqual(len(cycles), 20)
        stream = sha256(start.save)
        x = list(map(int, start.save.split()[1:]))
        self.assertEqual((x[0:3], x[5], x[17:19], x[20:22]), ([37, 64000, 51], 128, [0, 1], [1035, 119]))
        self.assertEqual(x[249:257], [0, 6, 0, 0, 0, 0, 0, 21])
        self.assertEqual(x[257:320], [16, 4499, 90, 26, 0, 60] +
                         [v for i in range(1, 20) for v in (16 + 20*i, 4499, 90)])
        self.assertEqual(x[320:322], [0, 0])
        self.assertEqual(x[325:345], [0]*5 + [2] + [0]*9 + [20] + [0]*4)
        for i, steps in enumerate(cycles):
            belt, mace = (26 if i % 2 == 0 else 6), 16 + 20*i
            offset = 257 + 3 * (i + int(i > 0))
            self.assertEqual(list(steps), ["equip", "repair", "sell-gear"])
            for mode, page in steps.items():
                x[0] += 1
                if mode == "equip":
                    x[250] = belt
                elif mode == "repair":
                    x[1] -= 75
                    x[20] = (1664525*x[20] + 1013904223) & 0xffffffff
                    maximum = 90 - max(1, int(x[20] / 2**32 * 6))
                    x[offset+1:offset+3] = [100*maximum, maximum]
                    self.assertIn(f"durability {maximum} · Spent 75 turns", page.receipt)
                else:
                    x[21] += 20
                    x[offset+1:offset+3] = [0, 0]
                self.assertEqual(page.item, belt if mode == "equip" else mace)
                self.assertEqual(page.save, ("PR7 " + " ".join(map(str, x)) + "\n").encode())
                stream.update(page.save)
        self.assertEqual((x[0], x[1], x[5], x[20], x[21]), (97, 62500, 128, 1987417727, 519))
        self.assertEqual(result["save_sha256"], sha256(page.save).hexdigest())
        self.assertEqual(result["saves_sha256"], stream.hexdigest())
        self.assertEqual(stream.hexdigest(), "79e0cb369fc9f73eca65d7e2e5b5e4847117a49d83d16532d4514b8cc14dc23f")
        with patch.object(bench, "LIMIT", len(start.save) - 1), self.assertRaises(AssertionError):
            bench.schedule()

    def test_receipts(self):
        plan = bench.schedule()[1][0]["repair"]
        body = html(plan)
        self.assertEqual(bench.verify_page((200, body), plan), html(plan, False).decode())
        for text in ("Save 39", "125 / 125 HP", "63,925 turns", "119 gold", "21 / 24", "Remove #26",
                     "Repaired Common Boar Tusk Mace #16", "durability 87", "75 turns"):
            with self.subTest(text=text), self.assertRaises(AssertionError):
                bench.verify_page((200, body.replace(text.encode(), b"?")), plan)
        with self.assertRaises(AssertionError):
            bench.verify_page((409, body), plan)

    def simulate(self, fault=None):
        start, cycles, result = bench.schedule()
        save = Mock()
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.parent.glob.return_value = []
        save.read_bytes.return_value = start.save
        calls = []
        history = sha256(html(start))

        def timed(port, path, form=None):
            i, k = divmod(len(calls), 4)
            calls.append(path)
            action = ("equip", "repair", "sell-gear", "read")[k]
            if k == 3:
                self.assertEqual((path, form), ("/equipment", None))
                if fault == "rewrite":
                    save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
                body = html(cycles[i]["sell-gear"], fault == "read")
            else:
                plan = cycles[i][action]
                self.assertEqual(path, "/play/" + action)
                self.assertEqual(form, dict(rev=37 + 3*i + k, item=plan.item))
                save.read_bytes.return_value = plan.save + (b" " if fault == action else b"")
                body = html(plan)
            history.update(body)
            return (200, body), len(calls)

        with patch.object(bench, "fixture", return_value=nullcontext(save)), \
                patch.object(bench, "instance", return_value=nullcontext((42, SimpleNamespace(pid=123)))), \
                patch.object(bench, "request", return_value=(200, html(start))) as request, \
                patch.object(bench, "timed", timed), patch.object(Path, "read_text", return_value="VmHWM: 123 kB\n"):
            group = bench.group(None, None, 1, start, cycles, result)
            request.assert_called_once_with(42, "/equipment")
        self.assertEqual(len(calls), 80)
        self.assertEqual(group["responses_sha256"], history.hexdigest())
        self.assertEqual(group["samples_ns"], [
            {"cycle": i, "equip": 4*i-3, "repair": 4*i-2, "sell-gear": 4*i-1, "read": 4*i}
            for i in range(5, 21)])

    def test_request_stream(self):
        self.simulate()
        for fault in (*check.MODES, "rewrite"):
            with self.subTest(fault=fault), self.assertRaises(AssertionError):
                self.simulate(fault)

    def test_measure_rejects_drift(self):
        groups = run_data()["processes"]
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups) as group, self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        self.assertEqual([call.args[2] for call in group.call_args_list], list(range(1, 9)))
        groups[-1]["responses_sha256"] = "c"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), patch.object(bench, "group", side_effect=groups):
            with self.assertRaisesRegex(AssertionError, "response histories"):
                bench.measure(None, None)


def run_data(scale=1):
    result = bench.schedule()[2]
    groups = []
    for i in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16 * (i - 1) + cycle - 4) * scale * 10**6
            rows.append(dict(cycle=cycle, **{k: ns // (2**j) for j, k in enumerate(check.MODES)}))
        groups.append(dict(process=i, ready_ns=100, first_equipment_ns=200, elapsed_ns=10**10,
                           peak_kib=1000+i, **deepcopy(result), responses_sha256="a"*64, samples_ns=rows))
    return dict(binary_sha256="b"*64, warmups=4, processes=groups)


class Timings(unittest.TestCase):
    def test_percentiles(self):
        lines = check.table(run_data(), run_data(2))
        self.assertEqual(lines[2], "| Swap belt (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |")
        self.assertEqual(lines[5], "| Equipment (ms) | 128 | 8.0625 | 15.2500 | 16.1250 | 30.5000 |")
        self.assertEqual(lines[-1], "| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |")

    def test_reject_malformed(self):
        first = run_data()
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[0].update(final_gold=518), lambda p: p[0].pop("final_seed"),
            lambda p: p[0]["counts"].update(spent=1499), lambda p: p[0].update(ready_ns=200),
            lambda p: p[0].update(elapsed_ns=1000), lambda p: p[0]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"].pop(), lambda p: p[1]["samples_ns"][0].pop("repair"),
            lambda p: p[0]["samples_ns"][0].update(equip=p[0]["samples_ns"][0].pop("equip")),
        ):
            run = deepcopy(first)
            change(run["processes"])
            with self.assertRaises(ValueError):
                check.validate(run)
        for key in (*check.METRICS, "cycle", *check.MODES):
            for bad in (True, 0, -1, 5.0, "1", 2**63):
                run = deepcopy(first)
                group = run["processes"][0]
                target = group if key in check.METRICS else group["samples_ns"][0]
                target[key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    check.validate(run)

    def test_cross_run_identity(self):
        first, repeat = run_data(), run_data(2)
        for other in (first, {}, dict(repeat, warmups=4.0), dict(repeat, binary_sha256="c"*64)):
            with self.assertRaises(ValueError):
                check.table(first, other)
        for key in ("save_sha256", "saves_sha256", "responses_sha256"):
            for n in (1, 8):
                other = deepcopy(repeat)
                for group in other["processes"][:n]:
                    group[key] = "f"*64
                with self.assertRaises(ValueError):
                    check.table(first, other)
        with patch.object(Path, "read_bytes", return_value=b'{"warmups":4,"warmups":4}'), self.assertRaises(ValueError):
            check.read("timing", check.HERE)


def synthetic():
    probe = dict(revision=check.REVISION, input_sha256="1"*64, output_sha256="2"*64)
    repairs = [dict(rarity=i, words=15-2*i, destroyed=n, decay=[445, 176, 174, 172, 170][:6-i])
               for i, n in enumerate([46, 34, 24, 16, 10], 1)]
    return {
        "kit_replay": dict(probe, rows=32054, counts=[16, 64, 4095, 14414, 13465], initial=[60, 60, 60, 90],
                           costs=[[50, 75]]*3 + [[75, 113]], sale=[[0]*5]*3 + [[20, 40, 80, 160, 320]],
                           repair=repairs, wear=[
                               dict(enhanced=0, hitCounts=501, warnings=1676, breaks=2338, alreadyBroken=501),
                               dict(enhanced=1, hitCounts=501, warnings=1852, breaks=2587, alreadyBroken=501)]),
        "armed_replay": dict(probe, rows=9812, sizes=[789, 784, 768, 800, 768], counts=dict(
            hunts=1978, ambushes=3925, rooms=3909, rounds=100000, rngDraws=400000, playerHits=50000,
            mobHits=70000, draws=5, defends=400, spells=100, manaRegen=15, partialDefeats=10,
            armorChanges=40, dodgeChanges=20)),
        "gear_compare": dict(revision=check.REVISION, input_sha256="3"*64, replay_sha256="4"*64,
                             names=["Rat Hide Gloves", "Spider Silk Belt", "Boar Hide Boots", "Boar Tusk Mace"],
                             games=23, submissions=120, starts=dict(PR5=2, PR6=1, PR7=20),
                             accepted={"equip": 40, "unequip": 20, "repair": 20, "sell-gear": 10,
                                       "fight": 8, "recover": 2},
                             refused=dict(STALE_FORM=11, INVALID_SLOT=1, NOT_FOUND=1, ITEM_EQUIPPED=1,
                                          NOT_SELLABLE=1, NOT_IN_TOWN=1, INSUFFICIENT_LEVEL=1,
                                          INSUFFICIENT_TURNS=1, IS_RECOVERING=1, GOLD_LIMIT=1),
                             repairs=dict(full=4, refilled=14, destroyed=2), prices={"20": 10},
                             costs={"0": 4, "50": 8, "75": 6, "113": 2}, outcomes=dict(victory=6, knockout=2),
                             wear=dict(ordinary=4, enhanced=4, warnings=4, breaks=3,
                                       playerHitsLanded=29, mobHitsLanded=14)),
        "gear_restart": dict(passed=["restart", "duplicate"], rejected=10),
    }


class Evidence(unittest.TestCase):
    def setUp(self):
        self.files = {k: json.dumps(v).encode() for k, v in synthetic().items()}
        entries = {k: dict(binary_sha256=("e" if k in check.PROBES else "b")*64,
                           result_sha256=sha256(v).hexdigest()) for k, v in self.files.items()}
        self.build = dict(binary_sha256="b"*64, probe_sha256="e"*64, observations=entries,
                          source_count=len(check.SOURCES), source_sha256=dict.fromkeys(check.SOURCES, "f"*64))
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_binding(self):
        check.verify_build(self.build)
        with patch.object(check, "SOURCE_COUNT", None):
            check.verify_build(self.build)
        for change in (lambda b: b.update(source_count=True), lambda b: b.update(probe_sha256="b"*64),
                       lambda b: b["source_sha256"].pop(check.SOURCES[0]),
                       lambda b: b["source_sha256"].update({check.SOURCES[0]: "X"*64}),
                       lambda b: b["observations"].pop("gear_restart")):
            bad = deepcopy(self.build)
            change(bad)
            with self.assertRaises(ValueError):
                check.verify_build(bad)
        with patch.object(Path, "read_bytes", lambda path: self.files[path.stem]):
            check.observations(self.build)
            for name in self.files:
                bad = deepcopy(self.build)
                bad["observations"][name]["binary_sha256"] = ("b" if name in check.PROBES else "e")*64
                with self.assertRaises(ValueError):
                    check.verify_build(bad)
                bad = deepcopy(self.build)
                bad["observations"][name]["result_sha256"] = "0"*64
                with self.assertRaises(ValueError):
                    check.observations(bad)
        with patch.object(Path, "is_file", return_value=True), patch.object(Path, "read_bytes", return_value=b"x"):
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(self.build, True)

    def test_bad_observations(self):
        for name, path, value in (
            ("kit_replay", ("revision",), "other"), ("kit_replay", ("repair", 4, "decay", 0), 0),
            ("kit_replay", ("wear", 0, "enhanced"), False), ("kit_replay", ("sale", 3, 4), 20),
            ("armed_replay", ("output_sha256",), "G"*64), ("armed_replay", ("counts", "draws"), 9900),
            ("armed_replay", ("counts", "mobHits"), True), ("armed_replay", ("sizes", 0), 788),
            ("gear_compare", ("replay_sha256",), None), ("gear_compare", ("submissions",), 119),
            ("gear_compare", ("repairs", "refilled"), 12), ("gear_compare", ("prices", "20"), 11),
            ("gear_compare", ("wear", "ordinary"), 5), ("gear_compare", ("costs", "0"), True),
            ("gear_restart", ("passed",), ["same", "same"]), ("gear_restart", ("rejected",), -1),
        ):
            data = synthetic()[name]
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(name=name, path=path), self.assertRaises(ValueError):
                check.evidence(name, data)

    def test_recorded_and_external(self):
        a, b = run_data(), run_data(2)
        self.files.update(build=json.dumps(self.build).encode(), timing=json.dumps(a).encode(),
                          repeat=json.dumps(b).encode())
        report = "\n".join(check.table(a, b))
        with patch.object(Path, "read_bytes", lambda path: self.files[path.stem]), \
                patch.object(sys, "argv", ["check.py"]), patch("builtins.print") as output:
            with patch.object(Path, "read_text", return_value=report):
                check.main()
                self.assertEqual(output.call_args.args, tuple(report.splitlines()))
            for bad in ("", report + "\n" + report, report.replace("244.0000", "244.0001")):
                with patch.object(Path, "read_text", return_value=bad), self.assertRaises(ValueError):
                    check.main()
            self.files.pop("build")
            with patch.object(sys, "argv", ["check.py", "--timings", "external"]):
                check.main()


if __name__ == "__main__":
    unittest.main()
