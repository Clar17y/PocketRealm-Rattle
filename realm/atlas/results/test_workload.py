"""PR9 schedule, receipts and client timing checks with no server or network."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "checks"))
import hunt_bench
import lifecycle
import world_bench as bench


NOW = 1_700_000_000_000
PLACES = {6: "Whispering Plains", 7: "Thornwall", 8: "Haunted Marsh", 9: "Crystal Caverns"}


def stats(plan):
    return (f"<small>Turns · Free</small><strong>{plan.turns:,} <span>/ 64,800</span></strong>"
            f'<div class="meta"><span>{PLACES[plan.zone]}</span><span>Save {plan.rev}</span></div>')


def world_map(plan):
    parts = ["<small>Home · Thornwall</small><h1>World map</h1><b>9 / 11 known</b>",
             "<b>Thornwall</b><span>You are here</span>", '<div class="pin z5 hidden-path"></div>',
             '<div class="pin z10 hidden-path"></div>', "<h2>Paths from Thornwall</h2>"]
    for target, fare in ((6, 250), (8, 400), (9, 400)):
        price, verb = ("Free return", "Return to") if plan.previous == target else (f"{fare} turns", "Travel to")
        name = PLACES[target]
        parts.append(f'<div><small>Travel · {price}</small><h3>{name}</h3><p>Safe passage</p></div>'
                     '<form method="post" action="/play/travel">\n'
                     f'<input type="hidden" name="rev" value="{plan.rev}"><input type="hidden" name="terms" value="0-0-0">'
                     f'<input type="hidden" name="destination" value="{target}">\n'
                     f'<button>{verb} {name}</button></form>')
    for i in (0, 1, 2, 3, 4, 6, 7, 8, 9):
        way = (f'<form method="post" action="/play/travel"><input type="hidden" name="rev" value="{plan.rev}">'
               f'<input type="hidden" name="route" value="{i}"></form>') if i < 5 else ""
        parts.append(f'<article id="place-{i}">{way}</article>')
    return ("".join(parts) + stats(plan)).encode()


def travel_log(plan):
    origin, target = PLACES[plan.previous], PLACES[plan.zone]
    free = "<p>Free travel · No ambushes</p>" if not plan.fare else ""
    paid = "<p>No encounters or discoveries this time.</p>" if plan.fare else ""
    return (f"<small>{target} · Travel log</small><h1>Arrived at {target}</h1>"
            f"<h2>{origin} → {target}</h2>{free}"
            f"<p>{plan.fare} turns spent of {plan.fare} offered · Health 130 → 130 HP<br>"
            f"Ended at {target} · Melee level 100</p>"
            f'<div class="notice">+0 Melee XP · +0 character XP</div>{paid}{stats(plan)}').encode()


class Workload(unittest.TestCase):
    def test_every_save(self):
        start, cycles, result = bench.schedule()
        self.assertEqual(len(cycles), 20)
        inner = list(map(int, start.save.split(b" PR7 ")[1].split()))
        self.assertEqual(inner[:12], [37, 64000, 51, NOW, 0, 130, NOW, 202, NOW, 53, NOW, 0])
        self.assertEqual(inner[17:22], [0, 1, NOW - 60000, 1035, 119])
        self.assertEqual(inner[249:262], [1, 6, 11, 16, 0, 0, 0, 0, 0, 0, 30000, 3, 23])
        self.assertEqual(inner[-32:-26], [NOW, 100, 100, 4, 29900, 3])
        history = sha256()

        def expect(plan, zone, previous, fare, trip):
            fields = [zone, previous, 7, 991, 45000, 0, 0, 0, 60000, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, *trip, 0]
            raw = ("PR9 " + " ".join(map(str, [*fields, "PR7", *inner])) + "\n").encode()
            self.assertEqual(plan.save, raw)
            self.assertEqual((plan.zone, plan.previous, plan.fare, plan.rev, plan.turns),
                             (zone, previous, fare, inner[0], inner[1]))
            history.update(raw)

        expect(start, 7, 6, 0, [0])
        for i, steps in enumerate(cycles):
            self.assertEqual(tuple(steps), ("outward", "return"))
            target, fare, progress = (6, 250, 60000) if i % 2 else (8, 400, 0)
            inner[0] += 1
            inner[1] -= fare
            inner[17:19] = [1, 0]
            expect(steps["outward"], target, 7, fare,
                   [NOW, 7, target, target, fare, fare, 100, 0, 0, 0, 0, 0, 0, 0, 130, 130, 15, 0, 0])
            inner[0] += 1
            inner[17:19] = [0, 1]
            expect(steps["return"], 7, target, 0,
                   [NOW, target, 7, 7, 0, 0, 100, 0, progress, progress, 0, 0, 0, 0, 130, 130, 15, 0, 0])

        self.assertEqual(history.hexdigest(), "b61fd8f21f90bf5ccd74e0156fff9274cf5af5196730960338ef793ea1c32fa5")
        self.assertEqual(result, dict(
            counts=dict(paid=20, free=20, maps=20, logs=20, spent=6500),
            final_rev=77, final_turns=57500, final_gold=119, final_seed=1035,
            final_zone=7, final_previous=6, final_home=7, final_known=991,
            save_sha256=sha256(steps["return"].save).hexdigest(), saves_sha256=history.hexdigest()))
        with patch.object(bench, "LIMIT", len(start.save)), self.assertRaises(AssertionError):
            bench.schedule()

    def test_rendering(self):
        start, cycles, _ = bench.schedule()
        for verify, plan, render, markers in (
            (bench.verify_map, start, world_map, ("Home · Thornwall", "9 / 11 known", "You are here",
             "z10 hidden-path", "place-4", "Free return", "400 turns", 'value="37"', 'value="8"', 'name="route" value="2"')),
            (bench.verify_log, cycles[0]["outward"], travel_log, ("Save 38", "63,600", "400 turns spent",
             "Thornwall → Haunted Marsh", "Ended at Haunted Marsh", "130 → 130", "+0 Melee XP", "No encounters")),
            (bench.verify_log, cycles[0]["return"], travel_log, ("Free travel", "0 turns spent", "Save 39")),
        ):
            body = render(plan)
            verify((200, body), plan)
            for marker in markers:
                with self.subTest(marker=marker), self.assertRaises(AssertionError):
                    verify((200, body.replace(marker.encode(), b"?")), plan)
            for response in ((409, body), (200, body + b'<div role="status">extra</div>')):
                with self.assertRaises(AssertionError):
                    verify(response, plan)

    def simulate(self, fault=None):
        start, cycles, result = bench.schedule()
        save = Mock()
        save.parent.glob.return_value = []
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.read_bytes.return_value = start.save
        history = sha256(world_map(start))
        calls = []
        clock = 100

        def first(port, path):
            nonlocal clock
            clock += 10
            if fault == "startup":
                save.read_bytes.return_value = b"changed"
            return 200, world_map(start)

        def request(port, path, form=None):
            nonlocal clock
            i, k = divmod(len(calls), 4)
            action = ("outward", "travel-log", "return", "map")[k]
            calls.append(action)
            clock += len(calls)
            target = 6 if i % 2 else 8
            expected = (("/play/travel", (("rev", 37 + 2*i), ("destination", target))),
                        ("/travel-log", None),
                        ("/play/travel", (("rev", 38 + 2*i), ("destination", 7))),
                        ("/map", None))
            self.assertEqual((port, path, form), (42, *expected[k]))
            plan = cycles[i]["outward" if k < 2 else "return"]
            body = world_map(plan) if k == 3 else travel_log(plan)
            if form:
                save.read_bytes.return_value = plan.save + (b" " if fault == action else b"")
            elif fault == action:
                save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            if fault == "replay" and k == 1:
                body += b" "
            history.update(body)
            return 200, body

        def stale(port, path, form):
            nonlocal clock
            clock += 1000
            self.assertEqual((port, path, form), (42, "/play/travel", (("rev", 37), ("destination", 8))))
            if fault == "retry":
                save.read_bytes.return_value = start.save
            return 409, b"<small>STALE_FORM</small>"

        def launch(*args):
            nonlocal clock
            if fault != "ready":
                clock += 5
            return nullcontext((42, SimpleNamespace(pid=123)))

        status = "VmHWM: 0 kB\n" if fault == "peak" else "VmHWM:\t123 kB\n"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(bench, "instance", side_effect=launch) as instance, \
                patch.object(bench, "request", side_effect=first) as opening, \
                patch.object(bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "request", request), \
                patch.object(lifecycle, "request", side_effect=stale) as retry, \
                patch.object(Path, "read_text", return_value=status):
            group = bench.group("binary", "assets", 1, start, cycles, result)
            fixture.assert_called_once_with(start.save)
            instance.assert_called_once_with("binary", "assets", save.parent, NOW)
            opening.assert_called_once_with(42, "/map")
            retry.assert_called_once()
        self.assertEqual(len(calls), 80)
        rows = [{"cycle": i, "outward": 4*i-3, "travel-log": 4*i-2, "return": 4*i-1, "map": 4*i}
                for i in range(5, 21)]
        self.assertEqual(group, dict(result, process=1, ready_ns=5, first_map_ns=15, peak_kib=123,
                                     elapsed_ns=15 + sum(range(1, 81)), samples_ns=rows,
                                     responses_sha256=history.hexdigest()))
        self.assertEqual(list(group["samples_ns"][0]), list(rows[0]))

    def test_requests(self):
        self.simulate()
        failures = {"startup": "format", "ready": "startup order", "outward": "save bytes",
                    "return": "save bytes", "map": "rewrote", "travel-log": "rewrote",
                    "replay": "replayed receipt", "retry": "preserved save"}
        for fault, reason in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                self.simulate(fault)
        with self.assertRaises(ValueError):
            self.simulate("peak")

    def test_processes(self):
        groups = [dict(process=i, responses_sha256="a"*64) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups) as group:
            self.assertEqual(bench.measure(None, None), dict(binary_sha256="b"*64, warmups=4, processes=groups))
            self.assertEqual([call.args[2] for call in group.call_args_list], list(range(1, 9)))
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)


if __name__ == "__main__":
    unittest.main()
