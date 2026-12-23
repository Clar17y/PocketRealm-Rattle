"""Synthetic PR8 transactions and offline evidence checks. No game process or network."""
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
from realm.pack.results import check
import lifecycle
import pack_bench as bench


ACTIONS = ("deposit", "withdraw-batch", "claim", "discard", "read")


def html(plan, notice=True):
    parts = [f"<h1>Storage</h1><span>Save {plan.rev}</span><b>{3 if plan.mace else 2} / 24 slots used</b>"]
    if notice and plan.receipt:
        parts.append(f'<div class="notice" role="status">Saved · {plan.receipt}</div>')
    for key, quantity in plan.pending:
        parts.append(f'<input type="hidden" name="session" value="{key}">')
        for i, label in enumerate(("1 × Common Boar Tusk Mace", f"{quantity} × Copper Ore")):
            parts.append(f'<label><input type="checkbox" name="pick" value="{i}"><img alt="">{label}</label>')
    for area, ore, other, gear in [
        ("backpack", plan.ore, plan.stored, [plan.mace] if plan.mace else []),
        ("stash", plan.stored, plan.ore, plan.stashed),
    ]:
        dest = "backpack" if area == "stash" else "stash"
        if ore:
            parts.append(f"<h3>Copper Ore</h3><p>× {ore} · {other} in {dest}</p>")
        for key in ([1, 9] if ore else [9]) + [18 + item for item in gear]:
            parts.append(f'<input type="checkbox" form="{area}-0" name="item" value="{key}">')
            if key > 18:
                parts.append(f"<h3>Common Boar Tusk Mace #{key-18}</h3><p>Durability 0.00 / 90</p>")
    return "".join(parts).encode()


class Campaign(unittest.TestCase):
    def test_every_commit(self):
        start, cycles, result = bench.schedule()
        self.assertEqual(len(cycles), 20)
        maces = list(range(36, 417, 20))
        inner = list(map(int, start.save.split(b" PR7 ")[1].split()))
        self.assertEqual((inner[:3], inner[5], inner[17:19], inner[20:22], inner[42], inner[50]),
                         ([37, 64000, 51], 130, [0, 1], [1035, 119], 12, 3))
        self.assertEqual(inner[249:257], [1, 6, 11, 16, 0, 0, 0, 20])
        self.assertEqual(inner[257:317], [v for item in maces for v in (item, 0, 90)])
        self.assertEqual(inner[322:342], [1, 0, 0, 0, 0]*3 + [21, 0, 0, 0, 0])
        history = sha256()

        def expect(page, withdrawn, claimed, stored=0):
            prefix = [21, 2, 1, stored, inner[42]] if stored else [21, 1]
            prefix += [9, 2, 3, 20-withdrawn, *maces[withdrawn:], 20-claimed]
            for i in range(claimed, 20):
                prefix += [i+1, 1700000000000, 2, 34, 1, 1, 1+i%3]
            raw = ("PR8 " + " ".join(map(str, [*prefix, "PR7", *inner])) + "\n").encode()
            self.assertEqual(page.save, raw)
            history.update(raw)

        expect(start, 0, 0)
        for i, steps in enumerate(cycles):
            self.assertEqual(tuple(steps), ACTIONS[:-1])
            quantity = (2, 3, 4, 5)[i%4]
            inner[0] += 1
            inner[42] -= quantity
            expect(steps["deposit"], i, i, quantity)
            inner[0] += 1
            inner[42] += quantity
            expect(steps["withdraw-batch"], i+1, i)
            inner[0] += 1
            inner[42] += (1, 2, 3)[i%3]
            expect(steps["claim"], i+1, i+1)
            inner[0] += 1
            inner[259+3*i] = 0
            expect(steps["discard"], i+1, i+1)
        self.assertEqual((inner[0], inner[42]), (117, 51))
        self.assertEqual(result, dict(
            counts=dict(deposits=20, batches=20, moved=40, claims=20, discards=20, reads=20, ore_gained=39),
            final_rev=117, final_ore=51, final_turns=64000, final_gold=119, final_seed=1035,
            save_sha256=sha256(steps["discard"].save).hexdigest(), saves_sha256=history.hexdigest()))
        self.assertEqual(history.hexdigest(), "96d1d4e5f2deea2bc237a946322f8b65535a085be54731896a93d7b9d0fcc48f")
        with patch.object(bench, "LIMIT", len(start.save)-1), self.assertRaises(AssertionError):
            bench.schedule()

    def test_receipts(self):
        first = bench.schedule()[1][0]
        for plan, message in zip(first.values(), (
            "Deposited 2 × Copper Ore", "Withdrawal · 2 moved",
            "Pending loot · 1 claimed · 1 discarded", "Discarded 1 × Common Boar Tusk Mace #36",
        ), strict=True):
            body = html(plan)
            self.assertEqual(plan.receipt, message)
            self.assertEqual(bench.verify_page((200, body), plan), html(plan, False).decode())
            for response in ((409, body), (200, html(plan, False)), (200, body.replace(message.encode(), b"?")),
                             (200, body + b'<div role="status">extra</div>')):
                with self.assertRaises(AssertionError):
                    bench.verify_page(response, plan)
        plan = first["deposit"]
        for text in ("Save 38", "2 / 24", "× 10 · 2 in stash", "× 2 · 10 in backpack", 'name="pick" value="1"',
                     'name="session" value="1"', 'form="stash-0" name="item" value="54"', "Durability 0.00 / 90"):
            with self.subTest(text=text), self.assertRaises(AssertionError):
                bench.verify_page((200, html(plan).replace(text.encode(), b"?")), plan)

    def simulate(self, fault=None):
        start, cycles, result = bench.schedule()
        save = Mock()
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.parent.glob.return_value = []
        save.read_bytes.return_value = start.save
        calls = []
        history = sha256(html(start))

        def timed(port, path, form=None):
            i, k = divmod(len(calls), 5)
            calls.append(path)
            action = ACTIONS[k]
            if action == "read":
                self.assertEqual((path, form), ("/storage", None))
                body = html(cycles[i]["discard"], fault == "read")
                if fault == "rewrite":
                    save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            else:
                key = 54 + 20*i
                controls = [
                    [("item", 1), ("quantity", 2+i%4)], [("item", 1), ("item", key)],
                    [("session", i+1), ("pick", 1)], [("item", key), ("stash", 0), ("quantity", 1)],
                ][k]
                self.assertEqual(path, "/play/" + action)
                self.assertEqual(list(form), [("rev", 37+4*i+k), *controls])
                plan = cycles[i][action]
                body = html(plan)
                if fault != "lost":
                    save.read_bytes.return_value = plan.save + (b" " if fault == action else b"")
            history.update(body)
            return (200, body), len(calls)

        def stale(port, path, form):
            self.assertEqual((port, path, list(form)), (42, "/play/claim", [("rev", 115), ("session", 20), ("pick", 1)]))
            if fault == "retry":
                save.read_bytes.return_value = start.save
            return 409, b"<small>STALE_FORM</small>"

        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(bench, "instance", return_value=nullcontext((42, SimpleNamespace(pid=123)))) as instance, \
                patch.object(bench, "request", return_value=(200, html(start))) as request, \
                patch.object(lifecycle, "request", side_effect=stale) as retry, \
                patch.object(bench, "timed", timed), patch.object(Path, "read_text", return_value="VmHWM: 123 kB\n"):
            group = bench.group("binary", "assets", 1, start, cycles, result)
            fixture.assert_called_once_with(start.save)
            instance.assert_called_once_with("binary", "assets", save.parent, 1700000000000)
            request.assert_called_once_with(42, "/storage")
            retry.assert_called_once()
        self.assertEqual(len(calls), 100)
        self.assertEqual(group["responses_sha256"], history.hexdigest())
        self.assertEqual(group["peak_kib"], 123)
        self.assertEqual(group["samples_ns"], [
            {"cycle": i, "deposit": 5*i-4, "withdraw-batch": 5*i-3, "claim": 5*i-2, "discard": 5*i-1, "read": 5*i}
            for i in range(5, 21)])

    def test_request_stream(self):
        self.simulate()
        for fault in (*ACTIONS, "lost", "rewrite", "retry"):
            with self.subTest(fault=fault), self.assertRaises(AssertionError):
                self.simulate(fault)

    def test_measure(self):
        run = run_data()
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=run["processes"]) as group:
            self.assertEqual(bench.measure(None, None), run)
            self.assertEqual([call.args[2] for call in group.call_args_list], list(range(1, 9)))
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=run["processes"]), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        run["processes"][-1]["responses_sha256"] = "c"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=run["processes"]), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)


def run_data(scale=1):
    result = bench.schedule()[2]
    groups = []
    for i in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16 * (i - 1) + cycle - 4) * scale * 10**6
            rows.append(dict(cycle=cycle, **{k: ns // (2**j) for j, k in enumerate(ACTIONS)}))
        groups.append(dict(process=i, ready_ns=100, first_storage_ns=200, elapsed_ns=10**10,
                           peak_kib=1000+i, **deepcopy(result), responses_sha256="a"*64, samples_ns=rows))
    return dict(binary_sha256="b"*64, warmups=4, processes=groups)


class Timings(unittest.TestCase):
    def test_percentiles(self):
        lines = check.table(run_data(), run_data(2))
        self.assertEqual(lines[2], "| Split stack (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |")
        self.assertEqual(lines[6], "| Storage (ms) | 128 | 4.0312 | 7.6250 | 8.0625 | 15.2500 |")
        self.assertEqual(lines[-1], "| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |")

    def test_bad_history(self):
        good = run_data()
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[0].update(final_ore=50), lambda p: p[0].pop("final_seed"),
            lambda p: p[0]["counts"].update(moved=20), lambda p: p[0].update(ready_ns=200),
            lambda p: p[0].update(elapsed_ns=1000), lambda p: p[0]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"].pop(), lambda p: p[1]["samples_ns"][0].pop("claim"),
            lambda p: p[0]["samples_ns"][0].update(cycle=4),
            lambda p: p[0]["samples_ns"][0].update(deposit=p[0]["samples_ns"][0].pop("deposit")),
        ):
            bad = deepcopy(good)
            change(bad["processes"])
            with self.assertRaises(ValueError):
                check.validate(bad)
        for key in (*check.METRICS, "cycle", *ACTIONS):
            for value in (True, 0, -1, 5.0, "1", 2**63):
                bad = deepcopy(good)
                group = bad["processes"][0]
                target = group if key in check.METRICS else group["samples_ns"][0]
                target[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    check.validate(bad)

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
                with self.subTest(key=key, n=n), self.assertRaises(ValueError):
                    check.table(first, other)
        with patch.object(Path, "read_bytes", return_value=b'{"warmups":4,"warmups":4}'), self.assertRaises(ValueError):
            check.read("timing", check.HERE)


def synthetic():
    return {
        "pack_replay": dict(
            revision=check.REVISION, rows=5151, input_sha256="2bf8fab22a5059b4cab50b6b660925471a6dfe5114ae46e131e99fc2e442bc74",
            output_sha256="2"*64, counts=dict(admission=1022, consume=1104, transfer=612, active=55,
                                             selection=2288, grant=70),
            admissions=[720, 80, 76, 146], consumeErrors=422, transferErrors=531, claims=1456, selected=2084,
            scenarios=dict(
                transfers=dict(deposited=2, consumed=[6, 3], left=[0, 1], brokenReturned=True),
                batch=dict(used=32, limits=[32, 24], merged=9),
                work={"craftRemoved": ["old", "new"], "gem": 1, "used": 25, "yield": 2, "rawXp": 5},
                pending=dict(aggregated=[5, 1, 1, 1], picked=["ore", "gear"], remaining=8, expiredAtMs=600000),
                caches=dict(granted=4, overflow=[["resin", 4], ["gear", 1], ["gear", 1]])),
            modeled=["synthetic rows and rollback", "Redis EX and GETDEL", "typed inputs without Zod or HTTP",
                     "neutral ancillary services", "cache path for normal loot", "unknown action",
                     "local stack bounds", "before creation"]),
        "pack_compare": dict(revision=check.REVISION, input_sha256="3"*64, output_sha256="4"*64,
                             games=262, submissions=542, actions=dict(hunt=132, journey=80, room=50),
                             sessions=90, gear=20, materials=100, claimed=70, discarded=30, fallback=2),
        "pack_restart": dict(passed=["legacy", "fifo", "batch", "champion", "wilderness", "identity",
                                     "selection", "expiry", "claim_once", "rollback", "forms", "boundaries", "invalid"],
                             rejected=36),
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
                       lambda b: b["source_sha256"].pop("realm/app/src/cargo.rt"),
                       lambda b: b["source_sha256"].update({check.SOURCES[0]: "X"*64}),
                       lambda b: b["observations"].pop("pack_restart")):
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
            self.build["source_sha256"] = dict.fromkeys(check.SOURCES, sha256(b"x").hexdigest())
            check.verify_build(self.build, True)

    def test_bad_observations(self):
        for name, path, value in (
            ("pack_replay", ("revision",), "other"), ("pack_replay", ("input_sha256",), "f"*64),
            ("pack_replay", ("rows",), 5150), ("pack_replay", ("counts", "selection"), 2288.0),
            ("pack_replay", ("admissions", 2), 75), ("pack_replay", ("selected",), 2083),
            ("pack_replay", ("scenarios", "transfers", "brokenReturned"), 1),
            ("pack_replay", ("scenarios", "pending", "picked"), ["gear", "ore"]),
            ("pack_replay", ("modeled", 0), ""), ("pack_compare", ("output_sha256",), "G"*64),
            ("pack_compare", ("sessions",), False), ("pack_compare", ("actions", "hunt"), 131),
            ("pack_compare", ("actions", "trip"), 80), ("pack_compare", ("submissions",), 541),
            ("pack_compare", ("claimed",), 69), ("pack_compare", ("sessions",), 70),
            ("pack_compare", ("discarded",), 31), ("pack_compare", ("materials",), 99),
            ("pack_compare", ("fallback",), 0), ("pack_restart", ("passed", 1), "legacy"),
            ("pack_restart", ("rejected",), 35),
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
                with patch.object(sys, "argv", ["check.py", "--verify-sources"]), \
                        patch.object(check, "verify_build") as verify:
                    check.main()
                    verify.assert_called_once_with(self.build, True)
            for bad in ("", report + "\n" + report, report.replace("244.0000", "244.0001")):
                with patch.object(Path, "read_text", return_value=bad), self.assertRaises(ValueError):
                    check.main()
            for name in ("timing", "repeat"):
                data = json.loads(self.files[name])
                self.files[name] = json.dumps(dict(data, binary_sha256="9"*64)).encode()
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()
            self.files = {key: self.files[key] for key in ("timing", "repeat")}
            with patch.object(sys, "argv", ["check.py", "--timings", "external"]):
                check.main()


if __name__ == "__main__":
    unittest.main()
