"""Offline starter-weapon projections, page checks and recorded request order."""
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
import styles_bench as bench
from realm.results import recorded


MODES = ("claim", "equip", "equipment", "remove", "discard")
METRICS = ("ready_ns", "first_weapons_ns", "elapsed_ns", "peak_kib")
ROUTES = ("/play/starter-weapon", "/play/equip", "/equipment", "/play/unequip", "/play/discard")
NAMES = ("Kessa&#39;s Training Sword", "Kessa&#39;s Training Bow", "Kessa&#39;s Training Staff")


def control(action, rev, key, value, label):
    return (f'<form method="post" action="/play/{action}">\n<input type="hidden" name="rev" value="{rev}"><input type="hidden" name="terms" value="0-0-0">'
            f'<input type="hidden" name="{key}" value="{value}">\n<button>{label}</button></form>')


OFFER = ("<span>Save 37</span><h1>Choose a training weapon</h1>" + "".join(
    control("starter-weapon", 37, "style", i, "Choose " + name) for i, name in enumerate(NAMES))).encode()


def body(action, p):
    """Relevant page.rt fragments, with a receipt only on a successful POST."""
    name = NAMES[p.style]
    label = f"Common {name} #{p.item}"
    messages = {
        "claim": f'Received {label} · No turns spent · <a href="/equipment#gear-{p.item}">'
                 'View in Equipment</a>. Equip it to use it.',
        "equip": f"Equipped {label}",
        "remove": "Removed equipment · Main hand slot empty",
        "discard": f"Discarded 1 × {label}",
    }
    page = f"<span>Save {p.rev}</span>"
    if action in messages:
        page += f'<div class="notice" role="status">Saved · {messages[action]}</div>'
    if action == "discard":
        return (page + "<h1>Storage</h1><b>0 / 24 slots used</b>").encode()
    page += ("<small>Forest Edge · Melee 100 · Ranged 1 · Magic 1</small><h1>Equipment</h1>"
             "<b>125 / 125 HP</b> · 202 / 202 stamina · 53 / 53 mana · 64,000 turns · 119 gold")
    if action in ("equip", "equipment"):
        skill, attack = (("Melee level 100", 104), ("Ranged level 1", 4), ("Magic level 1", 6))[p.style]
        page += f"<b>{name}</b> · Light Attack · {skill} · 10 stamina Attack <b>{attack}</b>"
        page += control("unequip", p.rev, "slot", 101, f"Remove #{p.item}") + "<b>0 / 24 slots used</b>"
    else:
        page += ('<b>Unarmed</b> · Light Attack · Melee level 100 · 10 stamina Attack <b>100</b>'
                 '<a href="/catalog#slot-1">Main hand</a></small> Empty<b>1 / 24 slots used</b>')
        page += control("equip", p.rev, "item", p.item, f"Equip #{p.item}")
    return (page + f'<article id="gear-{p.item}"><h3>{name} #{p.item}</h3>Durability <b>70.00 / 70</b>').encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start, cls.cycles, cls.summary = bench.schedule()

    def test_schedule(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        history = sha256(self.start.save)
        self.assertEqual(history.hexdigest(), "06cdff4f822a96352970255163dc0d8cf8fc525b04293cfedbd1968381070032")
        prefix = b"PR13 0 0 1700000000000 0 0 0 1700000000000 0 0 0 PR12 "
        rev = 37
        for i, steps in enumerate(self.cycles):
            style = i % 3
            item = 1_000_000_201 + 1000*i + 5*style
            self.assertEqual(tuple(steps), ("claim", "equip", "remove", "discard"))
            for action, controls in (("claim", dict(style=style)), ("equip", dict(item=item)),
                                     ("remove", dict(slot=101)), ("discard", dict(item=item+18, quantity=1, stash=0))):
                p = steps[action]
                self.assertEqual(p.form, (("rev", rev), *controls.items()))
                rev += 1
                self.assertEqual((p.rev, p.style, p.item), (rev, style, item))
                row = "0" if action == "discard" else f"1 {item} 7000 70 {int(action == 'equip')}"
                inner = self.start.save.replace(b"PR5 37 ", f"PR5 {rev} ".encode(), 1)
                self.assertEqual(p.save, prefix + f"{i+2} {row} 0 ".encode() + inner)
                history.update(p.save)
        self.assertEqual(self.summary, dict(
            counts=dict(claims=20, equips=20, reads=20, removals=20, discards=20), final_rev=117,
            final_slots=0, next_serial=21, final_turns=64000, final_gold=119,
            saves_sha256=history.hexdigest(), save_sha256=sha256(p.save).hexdigest()))
        with patch.object(bench, "LIMIT", len(self.start.save)), self.assertRaisesRegex(AssertionError, "input limit"):
            bench.schedule()

    def test_pages(self):
        for marker in (b'Save 37', b'Choose Kessa', b'style" value="2'):
            with self.assertRaises(AssertionError):
                bench.verify_weapons((200, OFFER.replace(marker, b"?")), self.start)
        for i, action, markers in (
            (0, "claim", ("Received Common", "1 / 24", "Equip #1000000201", 'item" value="1000000201')),
            (0, "equip", ("104", "Melee level 100", "125 / 125", "202 / 202", "53 / 53", "64,000", "119 gold")),
            (1, "equip", ("Ranged level 1", "Bow #1000001206</h3>", "70.00", "Remove #", 'slot" value="101')),
            (2, "equip", ("Magic level 1", "Staff</b>", "10 stamina", "0 / 24", 'id="gear-1000002211"')),
            (2, "remove", ("Main hand slot empty", "Unarmed", "Save 48")),
            (2, "discard", ("Storage", "Discarded 1 ×", "Staff #1000002211")),
        ):
            plan = self.cycles[i][action]
            page = body(action, plan)
            for marker in markers:
                with self.subTest(marker=marker), self.assertRaises(AssertionError):
                    bench.verify_action((200, page.replace(marker.encode(), b"?")), action, plan)

    def simulate(self, fault=None):
        save = Mock()
        save.parent.glob.return_value = []
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.read_bytes.return_value = self.start.save
        clock = calls = 0
        history = sha256(OFFER)

        def ready(pipe):
            nonlocal clock
            clock = 5
            return 42

        def first(port, path):
            nonlocal clock
            self.assertEqual((port, path), (42, "/weapons"))
            clock += 10
            if fault == "startup":
                save.read_bytes.return_value = b"changed"
            return 200, OFFER

        def request(port, path, form):
            nonlocal clock, calls
            i, j = divmod(calls, 5)
            action = MODES[j]
            read = action == "equipment"
            p = self.cycles[i]["equip" if read else action]
            self.assertEqual((port, path, form), (42, ROUTES[j], None if read else p.form))
            calls += 1
            if action != fault:
                clock += calls
            page = body(action, p)
            if not read:
                save.read_bytes.return_value = p.save + (b" " if fault == "write" else b"")
            elif fault == "replay":
                page += b" "
            elif fault == "rewrite":
                save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            elif fault == "mutate":
                save.read_bytes.return_value = self.start.save
            history.update(page)
            return (400 if fault == "failed" else 200), page

        refusals = [
            (3, ROUTES[0], dict(rev=39, style=1), 400, "ALREADY_CLAIMED"),
            (3, ROUTES[4], dict(rev=39, item=1000000219, quantity=1, stash=0), 400, "ITEM_EQUIPPED"),
            (100, ROUTES[4], dict(rev=116, item=1000019224, quantity=1, stash=0), 409, "STALE_FORM"),
            (100, ROUTES[0], dict(rev=113, style=1), 409, "STALE_FORM"),
            (100, ROUTES[1], dict(rev=117, item=1000019206), 404, "NOT_FOUND"),
            (100, ROUTES[0], dict(rev=117, style=3), 400, "INVALID_STYLE"),
        ]

        def refused(port, path, form):
            nonlocal clock
            count, route, fields, status, code = refusals.pop(0)
            self.assertEqual((calls, port, path, dict(form)), (count, 42, route, fields))
            if fault != "elapsed":
                clock += 50
            if code == "STALE_FORM" and path == ROUTES[0] and fault == "retry":
                save.read_bytes.return_value = self.start.save
            return status, b"" if fault == "code" else f"<small>{code}</small>".encode()

        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t123 kB"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(compare.subprocess, "Popen") as launch, patch.object(compare, "ready", ready), \
                patch.object(bench, "request", first), patch.object(Path, "read_text", return_value=status), \
                patch.object(bench, "perf_counter_ns", lambda: clock), patch.object(lifecycle, "request", refused), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), patch.object(hunt_bench, "request", request):
            group = bench.group("binary", "assets", 1, self.start, self.cycles, self.summary)
            fixture.assert_called_once_with(self.start.save)
            launch.assert_called_once_with(["binary", save.parent, "assets", "0", "1700000000000"],
                                           cwd=save.parent, env={}, stdin=compare.subprocess.DEVNULL,
                                           stdout=compare.subprocess.PIPE, stderr=compare.subprocess.DEVNULL)
            launch.return_value.terminate.assert_called_once_with()
        self.assertEqual((calls, refusals), (100, []))
        rows = [dict(cycle=i, **dict(zip(MODES, range(5*i-4, 5*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_weapons_ns=15, peak_kib=123,
                                     elapsed_ns=15+sum(range(1, 101))+100, samples_ns=rows,
                                     responses_sha256=history.hexdigest()))
        return group

    def test_driver_faults(self):
        failures = dict(startup="format", write="save bytes", failed="success", replay="equipment replay",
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
        args = (result, bench, MODES, METRICS, "first_weapons_ns")
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[k]) for k in MODES], [128]*5)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("claim", True), ("equipment", 0), ("discard", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
