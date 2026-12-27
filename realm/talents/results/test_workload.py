"""Offline checks of the talent workload, rendered controls and timing evidence."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import arrival_restart
import hunt_bench
import talents_bench as bench
from realm.results import recorded


MODES = ("tree", "purchase", "replay", "reset")
METRICS = ("ready_ns", "first_talents_ns", "elapsed_ns", "peak_kib")
TREES = ("melee", "ranged", "magic", "survival")


def form(name, rev, node=None):
    reset = node is None
    action = "respec" if reset else "talent"
    field = "" if reset else f'<input type="hidden" name="node" value="{node}">'
    label = "Confirm reset · 50,000 turns" if reset else "Learn " + bench.STARTERS[node][0]
    return (f'<form method="post" action="/c/{name}/play/{action}">'
            f'<input type="hidden" name="player" value="{name}">'
            f'<input type="hidden" name="rev" value="{rev}"><input type="hidden" name="terms" value="0-0-0">{field}<button>{label}</button></form>')


def body(plan, mode):
    """Relevant page.rt fragments. Only a successful mutation has a receipt."""
    name, node = plan.name, plan.node
    prefix = "/c/" + name
    rev = dict(create=1, tree=1, purchase=2, replay=2, reset=3)[mode]
    html = (f'<a href="{prefix}/">Home</a><a href="{prefix}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {rev}</span>')
    if mode == "create":
        return (html + "<h1>Forest Edge</h1>").encode()
    label, passive = bench.STARTERS[node]
    if mode in ("purchase", "reset"):
        message = (f"Learned {label} · Spent 5 points · No turns spent" if mode == "purchase"
                   else "Talents reset · 5 points refunded · Spent 50,000 turns")
        html += f'<div class="notice" role="status">Saved · {message}</div>'
    tree = 0 if rev == 3 else node//18
    used = 5 if rev == 2 else 0
    turns = "14,800" if rev == 3 else "64,800"
    html += (f'<h1>Talents</h1><strong>{turns} <span>/ 64,800</span></strong>'
             f'<span>{5-used} available</span><span>{used} used</span><span>5 earned</span>'
             f'<a href="{prefix}/talents/{TREES[tree]}" aria-current="page">Tree</a>')
    if used:
        text = "Passive preview · " + passive if passive else "Action unlocked · " + label
        html += (form(name, rev) + f'<article id="talent-{node}" data-state="Learned">'
                 f'<h3>{label}</h3><p>{text}</p></article>')
    else:
        for i in range(18*tree, min(18*tree+4, 57)):
            html += f'<article id="talent-{i}" data-state="Available">{form(name, rev, i)}</article>'
    return html.encode()


FIRST = ("<span>5 available</span><span>0 used</span><span>5 earned</span>" + "".join(
    f'<form method="post" action="/play/talent"><input name="node" value="{i}"></form>'
    for i in range(4))).encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_schedule(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        self.assertEqual([p.node for p in self.cycles], [
            0, 18, 36, 54, 1, 19, 37, 55, 2, 20, 38, 56, 3, 21, 39, 54, 0, 18, 36, 55])
        self.assertEqual({p.node for p in self.cycles[4:]}, set(bench.STARTERS))
        history = sha256(self.root)
        for i, plan in enumerate(self.cycles, 1):
            self.assertEqual(plan.name, f"Talent_{i:02d}")
            arrival_restart.initial(plan.created, plan.name)
            tree, offset = divmod(plan.node, 18)
            masks = ["0"] * 4
            masks[tree] = str(1 << offset)
            prefix = ("PR15 " + " ".join(masks) + " ").encode()
            self.assertEqual(plan.purchased, prefix + plan.created.replace(b"PR5 1 86400 ", b"PR5 2 86400 "))
            self.assertEqual(plan.reset, plan.created.replace(b"PR5 1 86400 ", b"PR5 3 14800 "))
            history.update(plan.created + plan.purchased + plan.reset)
        self.assertEqual(self.summary, dict(
            counts=dict(characters=20, trees=20, purchases=20, actions=10, passives=10,
                        replays=20, resets=20, spent=1_000_000), final_rev=3, final_turns=14_800,
            save_sha256=sha256(plan.reset).hexdigest(), saves_sha256=history.hexdigest()))

    def simulate(self, fault=None):
        # Faults use two campaigns so a later character can damage an earlier one.
        plans = self.cycles[:2] if fault else self.cycles
        clock = calls = 0
        history = sha256(FIRST)
        stale = []

        @contextmanager
        def instance(binary, assets, directory, now):
            nonlocal clock, root
            self.assertEqual((binary, assets, now), ("game", "assets", 1_700_000_000_000))
            root = directory / "realm.save"
            self.assertEqual(root.read_bytes(), self.root)
            clock += 5
            yield 42, SimpleNamespace(pid=123)

        def send(port, path, fields=None):
            nonlocal clock, calls
            self.assertEqual(port, 42)
            if path == "/talents":
                self.assertIsNone(fields)
                clock += 10
                return 200, FIRST
            if calls == 5*len(plans):
                stale.append((path, fields))
                clock += 100
                if fault == "stale write":
                    bench.sibling(root, plans[-1].name).write_bytes(b"changed")
                return 409, b"" if fault == "stale code" else b"<small>STALE_FORM</small>"

            i, j = divmod(calls, 5)
            calls += 1
            plan = plans[i]
            name = plan.name
            prefix = "/c/" + name
            mode = ("create", *MODES)[j]
            tree = prefix + "/talents/" + TREES[plan.node//18]
            self.assertEqual(path, ("/play/create", tree, prefix+"/play/talent", tree, prefix+"/play/respec")[j])
            self.assertEqual(fields, (dict(name=name), None,
                                      [("player", name), ("rev", "1"), ("terms", "0-0-0"), ("node", str(plan.node))], None,
                                      [("player", name), ("rev", "2"), ("terms", "0-0-0")])[j])
            if fault != mode:
                clock += 50 if j == 0 else 4*i+j
            target = bench.sibling(root, name)
            if j in (0, 2, 4):
                raw = {0: plan.created, 2: plan.purchased, 4: plan.reset}[j]
                target.write_bytes(raw + (b" " if fault == mode+" bytes" else b""))
            if mode == "tree" and fault == "root":
                root.write_bytes(b"changed")
            if i and mode == "purchase" and fault == "sibling":
                bench.sibling(root, plans[0].name).write_bytes(b"changed")
            if mode == "replay" and fault == "rewrite":
                replacement = target.with_suffix(".new")
                replacement.write_bytes(target.read_bytes())
                replacement.replace(target)
            page = body(plan, mode)
            if isinstance(fault, tuple) and mode == fault[0]:
                self.assertIn(fault[1], page)
                page = page.replace(fault[1], b"?", 1)
            history.update(page)
            return 200, page

        root = None
        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t234 kB"
        with patch.object(bench, "instance", instance), patch.object(bench, "request", send), \
                patch.object(hunt_bench, "request", send), patch.object(Path, "read_text", return_value=status), \
                patch.object(bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock):
            group = bench.group("game", "assets", 1, self.root, plans, self.summary)
        self.assertEqual(calls, 100)
        self.assertEqual(stale, [
            ("/c/Talent_20/play/talent", [("player", "Talent_20"), ("rev", "1"), ("terms", "0-0-0"), ("node", "55")]),
            ("/c/Talent_20/play/respec", [("player", "Talent_20"), ("rev", "2"), ("terms", "0-0-0")])])
        rows = [dict(cycle=i, **dict(zip(MODES, range(4*i-3, 4*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_talents_ns=15,
                                     elapsed_ns=15+1000+sum(range(1, 81)), peak_kib=234,
                                     responses_sha256=history.hexdigest(), samples_ns=rows))
        return group

    def test_faults(self):
        failures = dict.fromkeys(MODES, "positive request time")
        failures.update(dict.fromkeys(("create bytes", "purchase bytes", "reset bytes"), "save bytes"))
        failures.update(dict.fromkeys(("root", "sibling", "rewrite", "stale write"), "rewrote|preserved save"))
        failures.update({
            "stale code": "refusal code",
            ("tree", b'player" value="Talent_01'): "play/talent",
            ("tree", b'rev" value="1'): "play/talent",
            ("tree", b'node" value="0'): "hidden controls",
            ("tree", b'name="node"'): "purchase forms",
            ("tree", b'Available'): "available",
            ("tree", b"Learn Power Strike"): "learn button",
            ("purchase", b"Power Strike"): "purchase receipt",
            ("purchase", b"64,800"): "turn bank",
            ("purchase", b'rev" value="2'): "play/respec",
            ("replay", b"Action unlocked"): "ownership replay",
            ("reset", b"14,800"): "turn bank",
            ("reset", b"50,000"): "reset receipt",
        })
        for fault, message in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, message):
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
        args = (result, bench, MODES, METRICS, "first_talents_ns")
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[k]) for k in MODES], [128]*4)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("tree", True), ("purchase", 0), ("replay", -1), ("reset", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("ready_ns", 15), ("peak_kib", 0), ("elapsed_ns", 16), ("saves_sha256", "a"*64)):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
