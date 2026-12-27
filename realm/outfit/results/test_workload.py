"""Offline PR9 to PR12 projections, equipment pages and client timing."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import compare
import hunt_bench
import lifecycle
import outfit_bench as bench
from realm.results import recorded


MODES = ("activate", "swap", "equipment", "remove")
METRICS = ("ready_ns", "first_equipment_ns", "elapsed_ns", "peak_kib")
AMULET = 1_000_001_121


def equipment(p, receipt=True):
    """Relevant fragments of page.rt, including all available neck controls."""
    parts = [f"<span>Save {p.rev}</span><h1>Equipment</h1>",
             "<b>125 / 125 HP</b> · 202 / 202 stamina · 53 / 53 mana · 64,000 turns · 119 gold",
             "Accuracy <b>50</b> HP bonus <b>+0</b>"]
    if p.worn and p.worn != AMULET:
        parts.append("Attack <b>103</b> Base damage <b>21–56</b> Critical chance <b>+1%</b>")
        message = f"Equipped Common Wolf Fang Necklace #{p.worn}"
    else:
        parts.append("Attack <b>100</b> Base damage <b>21–55</b>")
        if p.worn:
            parts.append("Critical chance <b>+2%</b>")
            message = "Equipped Common Coven Amulet #1000001121"
        else:
            parts.append('<a href="/catalog#slot-10">Neck</a></small> Empty')
            message = "Removed equipment · Neck slot empty"
    if receipt and p.form:
        parts.insert(0, f'<div class="notice" role="status">Saved · {message}</div>')

    def card(item, count=0):
        parts.append(f'<article class="piece" id="gear-{item}">')
        if count:
            parts.append(f"<p>Pristine × {count} · One copy per action.</p>")
        action, field, value, label = ("unequip", "slot", 110, "Remove") if item == p.worn else (
            "equip", "item", item, "Equip")
        parts.append(f'<form method="post" action="/play/{action}">\n'
                     f'<input type="hidden" name="rev" value="{p.rev}"><input type="hidden" name="terms" value="0-0-0">'
                     f'<input type="hidden" name="{field}" value="{value}">\n<button>{label} #{item}</button></form></article>')

    if p.worn:
        card(p.worn)
    parts.append(f"<b>{24-bool(p.worn)} / 24 slots used</b>")
    for item in p.tracked:
        if item != p.worn:
            card(item)
    for item, count in p.grouped:
        card(item, count)
    return "".join(parts).encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start, cls.cycles, cls.summary = bench.schedule()

    def test_schedule(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        self.assertEqual(sha256(self.start.save).hexdigest(),
                         "69427668cda8bd72fd8788812776b1cd80e2581f81d1577e58c3557f9408523e")
        history = sha256(self.start.save)
        rev = 37
        ids = []
        for i, steps in enumerate(self.cycles):
            self.assertEqual(tuple(steps), ("activate", "swap", "remove"))
            necklace = 1_000_000_021 if not i else 1_000_001_021 + i*1000
            ids.append(necklace)
            for action, key, worn in (("activate", 100_000_088, necklace),
                                      ("swap", AMULET if i else 100_000_188, AMULET),
                                      ("remove", 110, 0)):
                if not i and action == "swap":
                    ids.append(AMULET)
                p = steps[action]
                self.assertEqual(p.form, (("rev", rev), ("slot" if action == "remove" else "item", key)))
                rev += 1
                self.assertEqual((p.rev, p.worn, p.tracked), (rev, worn, tuple(ids)))
                rows = [(88, 19-i, 0)] if i < 19 else []
                if len(ids) == 1:
                    rows.append((188, 1, 0))
                self.assertEqual(p.grouped, tuple((100_000_000+k, n) for k, n, _ in rows))
                prefix, world = p.save.split(b" PR9 ")
                records = [f"{n} {'12000 120' if n == AMULET else '8000 80'} {int(n == worn)}" for n in ids]
                self.assertEqual(prefix, f"PR12 {len(ids)+1} {len(ids)} {' '.join(records)} 0".encode())
                self.assertEqual(list(map(int, world.split()[14:15+3*len(rows)])),
                                 [len(rows), *(x for row in rows for x in row)])
                self.assertIn(f" PR5 {rev} 64000 ".encode(), world)
                history.update(p.save)
        self.assertEqual(history.hexdigest(), "807f98e238aa2891fd2dea5c55c63f52a7882ec4de56ef56d7dc2d88f0284e5e")
        self.assertEqual(self.summary, dict(
            counts=dict(activations=21, swaps=20, reads=20, removals=20), final_rev=97,
            final_turns=64000, final_gold=119, final_slots=24, next_serial=22, saves_sha256=history.hexdigest(),
            save_sha256="9a829c37110a63abe52af3d89b59b0262d1c1e58f9cc9271747c9b0c24df890e"))
        self.assertEqual(sha256(p.save).hexdigest(), self.summary["save_sha256"])
        with patch.object(bench, "LIMIT", len(self.start.save)), self.assertRaisesRegex(AssertionError, "input limit"):
            bench.schedule()

    def test_equipment(self):
        for p, markers in (
            (self.start, ("Pristine × 20", "Save 37", "125 / 125", "64,000", "119 gold", "Neck</a>")),
            (self.cycles[0]["activate"], ("103", "21–56", "+1%", "Necklace #1000000021", "23 / 24")),
            (self.cycles[-1]["swap"], ("+2%", "Amulet #1000001121", "Remove #1000001121",
                                      'slot" value="110', 'value="96"', 'id="gear-1000020021"')),
            (self.cycles[-1]["remove"], ("Neck slot empty", "24 / 24", 'value="1000001121"')),
        ):
            body = equipment(p)
            self.assertEqual(bench.verify_equipment((200, body), p), equipment(p, False).decode())
            for marker in markers:
                with self.subTest(marker=marker), self.assertRaises(AssertionError):
                    bench.verify_equipment((200, body.replace(marker.encode(), b"?")), p)
            for bad in ((409, body), (200, body + b'<div role="status">extra</div>')):
                with self.assertRaises(AssertionError):
                    bench.verify_equipment(bad, p)

    def simulate(self, fault=None):
        save = Mock()
        save.parent.glob.return_value = []
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.read_bytes.return_value = self.start.save
        history = sha256(equipment(self.start))
        clock = calls = 0

        def ready(pipe):
            nonlocal clock
            clock = 0 if fault == "ready" else 5
            return 42

        def first(port, path):
            nonlocal clock
            self.assertEqual((port, path), (42, "/equipment"))
            clock += 10
            if fault == "startup":
                save.read_bytes.return_value = b"changed"
            return 200, equipment(self.start)

        def request(port, path, form):
            nonlocal clock, calls
            i, j = divmod(calls, 4)
            calls += 1
            read = j == 2
            p = self.cycles[i]["swap" if read else MODES[j]]
            route = ("/play/equip", "/play/equip", "/equipment", "/play/unequip")[j]
            self.assertEqual((port, path, form), (42, route, None if read else p.form))
            if fault != MODES[j]:
                clock += calls
            body = equipment(p, not read)
            if not read:
                save.read_bytes.return_value = p.save + (b" " if fault == "write" else b"")
            elif fault == "replay":
                body += b" "
            elif fault == "rewrite":
                save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            elif fault == "mutate":
                save.read_bytes.return_value = self.start.save
            history.update(body)
            return 200, body

        def stale(port, path, form):
            nonlocal clock
            clock += 1000
            if fault == "retry":
                save.read_bytes.return_value = self.start.save
            return 409, b"<small>NOT_FOUND</small>" if fault == "code" else b"<small>STALE_FORM</small>"

        def verify(response, p):
            nonlocal clock
            if fault != "elapsed":
                clock += 100
            return original(response, p)

        original = bench.verify_equipment
        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t123 kB"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(compare.subprocess, "Popen") as launch, patch.object(compare, "ready", ready), \
                patch.object(bench, "request", first), patch.object(bench, "verify_equipment", verify), \
                patch.object(bench, "perf_counter_ns", lambda: clock), patch.object(Path, "read_text", return_value=status), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), patch.object(hunt_bench, "request", request), \
                patch.object(lifecycle, "request", side_effect=stale) as retry:
            group = bench.group("binary", "assets", 1, self.start, self.cycles, self.summary)
            fixture.assert_called_once_with(self.start.save)
            launch.assert_called_once()
            self.assertEqual(launch.call_args.args, (["binary", save.parent, "assets", "0", "1700000000000"],))
            launch.return_value.terminate.assert_called_once_with()
            retry.assert_called_once_with(42, "/play/unequip", (("rev", 96), ("slot", 110)))
        self.assertEqual(calls, 80)
        rows = [dict(cycle=i, activate=4*i-3, swap=4*i-2, equipment=4*i-1, remove=4*i) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_equipment_ns=15, peak_kib=123,
                                     elapsed_ns=15+sum(range(1, 81))+6100, samples_ns=rows,
                                     responses_sha256=history.hexdigest()))
        return group

    def test_driver_faults(self):
        failures = dict(ready="startup order", startup="format", write="save bytes", replay="equipment replay",
                        mutate="preserved save", rewrite="rewrote", retry="preserved save", code="refusal code",
                        elapsed="elapsed time", **dict.fromkeys(MODES, "positive request"))
        for fault, reason in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")

    def test_recording(self):
        group = self.simulate()
        groups = [dict(group, process=i) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups) as run:
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        samples, identity = recorded.validate(result, bench, MODES, METRICS, "first_equipment_ns")
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[k]) for k in MODES], [128]*4)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("activate", True), ("swap", -1), ("equipment", 0), ("remove", 2**63)):
            with self.subTest(key=key), patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(result, bench, MODES, METRICS, "first_equipment_ns")
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(result, bench, MODES, METRICS, "first_equipment_ns")
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)


if __name__ == "__main__":
    unittest.main()
