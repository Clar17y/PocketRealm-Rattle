"""Offline allocation workload checks. No native server, sockets or original game."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "checks"))
import attribute_bench as bench
import compare
import hunt_bench
import lifecycle


NOW = 1_700_000_000_000
NAMES = ("Vitality", "Strength", "Dexterity", "Intelligence", "Luck", "Evasion")


def character(p, paid=False):
    """Only the fragments needed by the character and receipt checks."""
    v, strength, _, _, _, evasion = p.stats
    hp, cap = (39 if v < 8 else 40), 100 + 5*v
    suffix = "" if p.balance == 1 else "s"
    body = (f'<div class="meta"><span>Millbrook</span><span>Save {p.rev}</span></div>'
            '<small>Turns · Free</small><strong>1,000 <span>/ 64,800</span></strong>'
            f'<b>{hp} <span>/ {cap}</span></b><b>18 <span>/ 103</span></b><b>5 <span>/ 53</span></b>'
            '<small>Adventurer · Level 30</small><h1>Character</h1>'
            f'<b>90,000 character XP · {p.balance} attribute point{suffix} unspent</b>'
            f'<b>{hp} / {cap} HP</b>Attack <b>{strength+1}</b>Accuracy <b>{strength}</b>'
            f'Avoidance <b>{evasion}</b>Speed <b>{int(evasion >= 10)}</b>')
    if paid:
        body += (f'<div class="notice" role="status">Saved · +{p.points} {NAMES[p.attribute]} · '
                 f'New total {p.stats[p.attribute]} · {p.balance} unspent</div>')
    for i, (name, total) in enumerate(zip(NAMES, p.stats)):
        body += f"<h3>{name}</h3><strong>{total}</strong>"
        if p.balance:
            body += ('<form method="post" action="/play/allocate">'
                     f'<input type="hidden" name="rev" value="{p.rev}"><input type="hidden" name="terms" value="0-0-0">'
                     f'<input type="hidden" name="attribute" value="{i}">\n'
                     f'<label>Points to spend on {name}<select name="points" required>')
            for n in range(1, p.balance+1):
                unit = "point" if n == 1 else "points"
                body += f'<option value="{n}">{n} {unit} → {total+n} {name}</option>'
            body += "</select></label></form>"
    return body.encode()


class Workload(unittest.TestCase):
    def test_schedule(self):
        start, cycles, summary = bench.schedule()
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(cycles)), (8, 4, 20, 20))
        # A complete independent PR2, including all four distinct clock stamps.
        fields = [37, 1000, 0, NOW-100, 0, 35, NOW-7000, 18, NOW-200, 5, NOW-300,
                  *([0]*9), 12345, 0, 90000, 29, *([0]*6), *([0, 0, NOW, 0]*3), *([0]*6)]
        stats = [5, 0, 0, 0, 0, 0]
        history = sha256()
        for i, page in enumerate([start, *(step["allocate"] for step in cycles)]):
            prefix = []
            if i:
                attr = (i-1) % 6
                cost = (1, 1, 1, 1, 1, 4)[attr]
                self.assertEqual(page.form, (("rev", fields[0]), ("attribute", attr), ("points", cost)))
                fields[0] += 1
                fields[23] -= cost
                stats[attr] += cost
                prefix = ["PR11", *stats, 0]
            self.assertEqual((page.rev, page.balance, page.stats), (fields[0], fields[23], tuple(stats)))
            raw = (" ".join(map(str, [*prefix, "PR2", *fields])) + "\n").encode("ascii")
            self.assertEqual(page.save, raw)
            history.update(raw)
        self.assertEqual(summary, dict(
            counts=dict(allocations=20, reads=20, spent=29), final_rev=57, final_turns=1000,
            final_attributes=0, final_stats=[9, 4, 3, 3, 3, 12],
            save_sha256=sha256(raw).hexdigest(), saves_sha256=history.hexdigest()))
        with patch.object(bench, "LIMIT", len(start.save)), self.assertRaisesRegex(AssertionError, "input limit"):
            bench.schedule()

    def test_character(self):
        start, cycles, _ = bench.schedule()
        for page, paid, markers in (
            (start, False, ("Save 37", "1,000", "Level 30", "90,000", "29 attribute points", "39 / 125 HP",
                            "18 <span>", "5 <span>", 'value="37"', 'attribute" value="3"', "29 points → 34 Vitality")),
            (cycles[17]["allocate"], True, ("+4 Evasion", "New total 12", "2 unspent", "Speed <b>1",
                                           "Avoidance <b>12", "40 / 140 HP", "Intelligence</h3><strong>3")),
            (cycles[-1]["allocate"], True, ("+1 Strength", "0 attribute points", "Attack <b>5", "Accuracy <b>4")),
        ):
            body = character(page, paid)
            self.assertEqual(bench.verify_character((200, body), page, paid=paid), character(page).decode())
            for marker in markers:
                with self.subTest(marker=marker), self.assertRaises(AssertionError):
                    bench.verify_character((200, body.replace(marker.encode(), b"?")), page, paid=paid)
            for bad in ((400, body), (200, body + b'<div role="status">extra</div>'),
                        (200, body + b'<form action="/play/allocate">')):
                with self.assertRaises(AssertionError):
                    bench.verify_character(bad, page, paid=paid)

    def simulate(self, fault=None):
        start, cycles, summary = bench.schedule()
        save = Mock()
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.read_bytes.return_value = start.save
        save.parent.glob.return_value = []
        clock = calls = 0
        history = sha256(character(start))

        def ready(pipe):
            nonlocal clock
            clock += 0 if fault == "ready" else 5
            return 42

        def first(port, path):
            nonlocal clock
            clock += 10
            if fault == "startup":
                save.read_bytes.return_value = b"invalid"
            return 200, character(start)

        def request(port, path, form=None):
            nonlocal calls, clock
            i, read = divmod(calls, 2)
            calls += 1
            p = cycles[i]["allocate"]
            expected = ("/character", None) if read else ("/play/allocate", p.form)
            self.assertEqual((port, path, form), (42, *expected))
            if fault != ("zero read" if read else "zero paid"):
                clock += calls
            body = character(p, paid=not read)
            if not read:
                save.read_bytes.return_value = p.save + (b" " if fault == "paid" else b"")
            elif fault == "rewrite":
                save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            elif fault == "mutate":
                save.read_bytes.return_value = start.save
            elif fault == "replay":
                body += b" "
            history.update(body)
            return 200, body

        def refusal(port, path, form):
            nonlocal clock
            clock += 1000
            stale = dict(form)["rev"] == 56
            if fault == ("stale" if stale else "empty"):
                save.read_bytes.return_value = start.save
            if stale:
                return 409, b"<small>STALE_FORM</small>"
            return 400, b"<small>INVALID_POINTS</small>" if fault == "code" else b"<small>INSUFFICIENT_ATTRIBUTE_POINTS</small>"

        status = "VmHWM: 0 kB\n" if fault == "peak" else "VmHWM: 123 kB\n"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(compare.subprocess, "Popen") as launch, \
                patch.object(compare, "ready", ready), \
                patch.object(bench, "request", side_effect=first) as opening, \
                patch.object(bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "request", request), \
                patch.object(lifecycle, "request", side_effect=refusal) as retries, \
                patch.object(Path, "read_text", return_value=status):
            group = bench.group("binary", "assets", 1, start, cycles, summary)
            fixture.assert_called_once_with(start.save)
            launch.assert_called_once()
            self.assertEqual(launch.call_args.args, (["binary", save.parent, "assets", "0", str(NOW)],))
            self.assertEqual(launch.call_args.kwargs["env"], {})
            launch.return_value.terminate.assert_called_once_with()
            opening.assert_called_once_with(42, "/character")
            self.assertEqual([(port, path, dict(form)) for (port, path, form), _ in retries.call_args_list],
                             [(42, "/play/allocate", dict(rev=r, attribute=1, points=1)) for r in (56, 57)])
        self.assertEqual(calls, 40)
        rows = [dict(cycle=i, allocate=2*i-1, character=2*i) for i in range(5, 21)]
        self.assertEqual(group, dict(summary, process=1, ready_ns=5, first_character_ns=15, peak_kib=123,
                                     elapsed_ns=15+sum(range(1, 41)), samples_ns=rows,
                                     responses_sha256=history.hexdigest()))
        for row in group["samples_ns"]:
            self.assertEqual(tuple(row), ("cycle", "allocate", "character"))

    def test_driver(self):
        self.simulate()
        failures = {"ready": "startup order", "startup": "format", "paid": "save bytes",
                    "replay": "character replay", "mutate": "preserved save", "rewrite": "rewrote",
                    "stale": "preserved save", "empty": "preserved save", "code": "refusal code",
                    "zero paid": "positive request", "zero read": "positive request"}
        for fault, reason in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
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
