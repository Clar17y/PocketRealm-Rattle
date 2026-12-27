"""Offline template editor transcript, durable saves and recorded timing checks."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from html import escape
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import arrival_restart
import hunt_bench
import rotations_bench as bench
from realm.results import recorded


MODES = ("new", "add", "move", "edit", "replace", "remove", "activate", "preview", "previous", "delete")
METRICS = ("ready_ns", "first_templates_ns", "elapsed_ns", "peak_kib")
INDEX = "/c/Planner/templates"
POST = "/c/Planner/play/template-"
EFFECT = """火 <i>"&'+% = 冰"""
PLAIN = dict(normal=0, condition=0, resource=0, threshold=0, effect="", then=50)
EXTRA = dict(normal=3, condition=5, resource=0, threshold=0, effect=EFFECT, then=7)
OPTIONS = dict(normal=range(12), condition=range(9), resource=range(3), then=[50, *range(12)])


def controls(op, rev, **values):
    html = f'<form method="post" action="{POST}{op}">'
    for key, value in dict(player="Planner", rev=rev, terms="0-0-0", **values).items():
        if key in OPTIONS:
            html += f'<select name="{key}">'
            for n in OPTIONS[key]:
                selected = " selected" if n == value else ""
                html += f'<option value="{n}"{selected}>{n}</option>'
            html += "</select>"
        else:
            attrs = 'maxlength="40"' if key == "name" else 'type="hidden"'
            html += f'<input {attrs} name="{key}" value="{escape(str(value))}">'
    return html + "<button>Save</button></form>"


def page(rev, choices, tools, wrote=False):
    html = ('<a href="/c/Planner/">Home</a><a href="/c/Planner/character">Planner</a>'
            '<a href="/characters">All</a><strong>64,800 <span>/ 64,800</span></strong>'
            f'<span>Save {rev}</span>')
    if wrote:
        html += '<div role="status">Saved</div>'
    for label in choices:
        html += f'<strong class="rotation-pick">{label} · cost</strong>'
    return (html + tools).encode()


def listing(rev, *numbers):
    return ("".join(f'<a href="{INDEX}/{n}">Open</a>' for n in numbers)
            + controls("new", rev, name="", **PLAIN))


def transcript(count):
    """Supply just the necessary links and forms, independently of the driver's plan."""
    rev = 2
    active = "Light Attack"
    yield "first", INDEX, None, page(rev, [active], listing(rev, 1))
    for old in range(1, count+1):
        n = old + 1
        attack, potion = "Normal Attack", "Use Stamina Potion"
        threshold, pick = (50, "Use Mana Potion") if old % 2 else (100, "Heavy Attack")

        def post(op, fields, choices, tools):
            nonlocal rev
            body = dict(player="Planner", rev=rev, terms="0-0-0", **fields)
            rev += 1
            return op, POST+op, body, page(rev, choices, tools, True)

        yield post("new", dict(name=f"Patrol & {n:02d}", **PLAIN) | dict(normal=1),
                   [attack, active], controls("add", rev+1, id=n, **PLAIN))
        yield post("add", dict(id=n, **EXTRA) | dict(resource=1, threshold=95),
                   [attack, potion, active], controls("move", rev+1, id=n, at=1, to=0))
        edit = f"{INDEX}/{n}/0"
        yield post("move", dict(id=n, at=1, to=0), [potion, attack, active], f'<a href="{edit}">Edit</a>')
        yield "edit", edit, None, page(rev, [potion, attack, active], controls("replace", rev, id=n, at=0, **EXTRA))
        yield post("replace", dict(id=n, at=0, normal=2, condition=2, resource=2, threshold=threshold,
                                   effect="", then=8), [pick, attack, active], controls("remove", rev+1, id=n, at=1))
        yield post("remove", dict(id=n, at=1), [pick, active], controls("activate", rev+1, id=n))
        yield post("activate", dict(id=n), [pick], f'<a href="{INDEX}">Preview</a>')
        yield "preview", INDEX, None, page(rev, [pick], listing(rev, old, n))
        yield "previous", f"{INDEX}/{old}", None, page(rev, [active, pick], controls("delete", rev, id=old))
        yield post("delete", dict(id=old), [pick], listing(rev+1, n))
        active = pick


def expected_saves(base, count):
    def item(n, name, *slots):
        return (f"{n} 1700000000000 1700000000000 {name.encode().hex()} {len(slots)} "
                + " ".join(slots))

    previous = item(1, "Starter", "0 0 0 0 - 50")
    yield f"PR16 2 1 1 {previous} ".encode() + base.replace(b"PR5 1 ", b"PR5 2 ")
    rev = 2
    for n in range(2, count+2):
        attack = "1 0 0 0 - 50"
        added = f"3 5 0 0 {EFFECT.encode().hex()} 7"
        final = f"2 2 2 {100 if n % 2 else 50} - 8"
        for index, slots in enumerate([(attack,), (attack, added), (added, attack), (final, attack),
                                       (final,), (final,), (final,)]):
            rev += 1
            current = item(n, f"Patrol & {n:02d}", *slots)
            rows = f"1 {current}" if index == 6 else f"2 {previous} {current}"
            prefix = f"PR16 {n+1} {n-1 if index < 5 else n} {rows} ".encode()
            yield prefix + base.replace(b"PR5 1 ", f"PR5 {rev} ".encode())
        previous = current


class Workload(unittest.TestCase):
    def test_schedule(self):
        (initial, other), cycles, result = bench.schedule()
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(cycles)), (8, 4, 20, 20))
        self.assertEqual((tuple(bench.MODES), tuple(bench.METRICS)), (MODES, METRICS))
        base = bench.creation("Planner")
        arrival_restart.initial(base, "Planner")
        arrival_restart.initial(other, "Observer")
        saves = list(expected_saves(base, 20))
        self.assertEqual([initial, *(s.saved for cycle in cycles for s in cycle if s.saved)], saves)
        requests = sha256()
        for _, path, body, _ in transcript(20):
            line = f"GET {path}" if body is None else f"POST {path} {urlencode(body)}"
            requests.update((line + "\n").encode())
        self.assertEqual(result, dict(
            counts=dict(dict.fromkeys(MODES, 20), spent=0, writes=140), final_rev=142, final_turns=86400,
            save_sha256=sha256(saves[-1]).hexdigest(), requests_sha256=requests.hexdigest(),
            saves_sha256=sha256(arrival_restart.ROOT + other + b"".join(saves)).hexdigest()))

    def simulate(self, fault=None):
        count = 1 if fault else 20
        with patch.object(bench, "CYCLES", count):
            plan = bench.schedule()
        calls = iter(transcript(count))
        saves = iter(expected_saves(bench.creation("Planner"), count))
        history = sha256()
        replay = {}
        stale = []
        clock = total = 0
        target = None

        @contextmanager
        def instance(binary, assets, directory, epoch):
            nonlocal clock, target
            self.assertEqual((binary, assets, epoch), ("game", "assets", 1700000000000))
            target = directory / "character-Planner.save"
            self.assertEqual(target.read_bytes(), next(saves))
            self.assertEqual((directory / "realm.save").read_bytes(), arrival_restart.ROOT)
            arrival_restart.initial((directory / "character-Observer.save").read_bytes(), "Observer")
            clock = 5
            yield 42, SimpleNamespace(pid=123)

        def send(port, path, fields=None):
            nonlocal clock, total
            self.assertEqual(port, 42)
            call = next(calls, None)
            if call is None:
                clock += 999
                stale.append((path, fields))
                if fault == "stale write":
                    target.write_bytes(b"changed")
                return 409, b"" if fault == "stale code" else b"<small>STALE_FORM</small>"
            mode, url, body, html = call
            self.assertEqual(path, url)
            if body is None:
                self.assertIsNone(fields)
            else:
                self.assertEqual(urlencode(fields), urlencode(body))
                raw = next(saves)
                target.write_bytes(raw + (b" " if fault == mode+" bytes" else b""))
                if mode in ("add", "activate"):
                    replay[mode] = (path, fields.copy())
            if mode == "first":
                clock += 10
            else:
                total += 1
                if fault != mode:
                    clock += total
            if mode == "move" and fault in ("root", "observer", "extra"):
                name = dict(root="realm", observer="character-Observer", extra="character-X")[fault]
                target.with_name(name+".save").write_bytes(b"changed")
            if fault == mode+" rewrite":
                duplicate = target.with_suffix(".new")
                duplicate.write_bytes(target.read_bytes())
                duplicate.replace(target)
            if isinstance(fault, tuple) and mode == fault[0]:
                self.assertIn(fault[1], html)
                html = html.replace(fault[1], fault[2], 1)
            history.update(html)
            return 200, html

        # Charge one extra tick per step to validation, outside the HTTP timer.
        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t1234 kB"
        with patch.object(bench, "instance", instance), patch.object(bench, "request", send), \
                patch.object(hunt_bench, "request", send), patch.object(Path, "read_text", return_value=status), \
                patch.object(bench, "perf_counter_ns", lambda: clock + total), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock):
            group = bench.group("game", "assets", 1, *plan)
        self.assertEqual(stale, [replay["add"], replay["activate"]])
        self.assertEqual(total, 200)
        rows = [dict(cycle=i, **dict(zip(MODES, range(i*10-9, i*10+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(plan[2], process=1, ready_ns=5, first_templates_ns=15, peak_kib=1234,
                                     elapsed_ns=15+200+sum(range(1, 201)), responses_sha256=history.hexdigest(),
                                     samples_ns=rows))
        return group

    def test_faults(self):
        reads = ("first", "edit", "preview", "previous")
        failures = dict.fromkeys(MODES, "positive request time")
        failures.update({m+" bytes": "save bytes" for m in MODES if m not in reads})
        failures.update({m+" rewrite": "rewrote" for m in reads})
        failures.update(dict.fromkeys(("root", "observer", "stale write"), "rewrote|preserved save"))
        failures.update({
            "extra": "save set", "stale code": "refusal code",
            ("first", b"Light Attack", b"Defend"): "preview order",
            ("first", b'player" value="Planner', b'player" value="Observer'): "template-new",
            ("new", b'<option value="8">8</option></select>', b""): "condition",
            ("new", b'name="effect"', b'disabled name="effect"'): "enabled fields",
            ("add", b'at" value="1', b'at" value="0'): "template-move",
            ("move", b"/templates/2/0", b"/templates/2/1"): "/templates/2/0",
            ("edit", b"Normal Attack", b"Use Stamina Potion"): "preview order",
            ("edit", b'5" selected', b'4" selected'): "template-replace",
            ("replace", b'role="status"', b""): "receipt",
            ("remove", b"64,800", b"64,799"): "turn bank",
            ("activate", b"Save 8", b"Save 7"): "revision",
            ("preview", b"Use Mana Potion", b"Heavy Attack"): "preview order",
            ("previous", b'rev" value="8', b'rev" value="7'): "template-delete",
            ("delete", b"/templates/2", b"/templates/1"): "deleted link",
        })
        for fault, message in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, message):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")

    def test_recording(self):
        group = self.simulate()
        groups = [deepcopy(dict(group, process=i)) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups) as run:
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))

        def validate(data):
            return recorded.validate(data, bench, bench.MODES, bench.METRICS, "first_templates_ns")

        samples, identity = validate(result)
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[k]) for k in MODES], [128]*10)
        repeat = deepcopy(result)
        repeat["processes"][0]["samples_ns"][0]["move"] += 1
        lines = recorded.table(result, repeat, validate, bench.MODES, bench.METRICS)
        self.assertEqual(sum("| 128 |" in line for line in lines), 10)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            recorded.table(result, result, validate, bench.MODES, bench.METRICS)
        row = groups[0]["samples_ns"][0]
        for key, value in (("cycle", 4), ("move", True), ("replace", 0), ("activate", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                validate(result)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            validate(result)
        for key, value in (("ready_ns", 15), ("peak_kib", 0), ("elapsed_ns", 16), ("saves_sha256", "a"*64),
                           ("requests_sha256", "f"*64), ("samples_ns", []), ("process", 7)):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                validate(result)
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
