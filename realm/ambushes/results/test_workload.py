"""Offline adversarial checks for the private two-ambush benchmark."""
from contextlib import contextmanager, nullcontext
from hashlib import sha256
from pathlib import Path
from stat import S_IFREG
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import ambushes_bench as bench
import hunt_bench
from realm.results import recorded


MODES = ("preview", "explore", "replay")
PATHS = ("/explore", "/play/explore", "/journey")
NOW = 1_700_000_000_000


def body(name, preview):
    base = "/c/" + name
    rev, turns = (42, "64,000") if preview else (43, "63,900")
    html = (f'<a href="{base}/">{name}</a><a href="/characters">Characters</a>'
            f'<span>Save {rev}</span><strong>{turns} <span>/ 64,800</span></strong>')
    pools = (60, 100, 50) if preview else (90, 114, 38)
    for label, value in zip(("Health", "Stamina", "Mana"), pools):
        html += f"<span>{label}</span>\n<b>{value} <span>/ 200</span></b>"
    if preview:
        return (html + f'<a href="{base}/journey">Log</a><a href="{base}/templates/1">Patrol</a>'
                f'<form method="post" action="{base}/play/explore">'
                f'<input type="hidden" name="player" value="{name}"><input type="hidden" name="rev" value="42">'
                '<input type="hidden" name="terms" value="0-0-0">'
                '<select name="tier"><option value="1">Tier 1</option><option value="4" selected>Tier 4</option>'
                '</select><select name="focus"><option value="0" selected>None</option><option value="2">Track Rats</option>'
                '</select><input type="number" name="turns" min="100" max="2500" value="100" required></form>').encode()
    html += ('<h2>Tier 1 · 100 turns spent of 100 offered</h2><p>Health 60 → 90 HP</p>'
             '<div>+7 Ranged XP · +1 Magic XP · +1 character XP</div>')
    for turn, rounds, awards in ((30, 7, "+3 Ranged XP · +0 character XP"),
                                 (64, 3, "+4 Ranged XP · +1 Magic XP · +1 character XP")):
        html += f"<small>Turn {turn}</small><h3>Ambush</h3><div>{awards}</div>"
        for i in range(1, rounds+1):
            html += f"<summary>Round {i} · Action</summary>"
            if turn == 30 and i == 1:
                html += "<br>Consumed 1 × Minor Health Potion"
    return html.encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("subprocess.Popen", side_effect=AssertionError("offline projection")):
            cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_projection(self):
        self.assertEqual((bench.GROUPS, bench.CYCLES, bench.WARMUPS, len(self.cycles)), (8, 20, 4, 20))
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_characters_ns", "elapsed_ns", "peak_kib"))
        # Derived separately with the original named seed 28 and Campaign
        # steps 4/5, substituting only the owner. Cover untouched fields too.
        history = sha256(self.root)
        steps = "4 6 0 0 0 - 50 34 0 0 0 - 50 2 0 0 0 - 50 1 0 0 0 - 50"
        archive = ("PR20 1 2 100 50 119 0 0 1 0 1 1 " + "0 "*12 + steps
                   + " 1330990068 0 3 0 2490338276 0 4 1 ")
        for i, plan in enumerate(self.cycles, 1):
            self.assertEqual(plan.name, f"Patrol_{i:02}")
            for paid, raw in enumerate((plan.before, plan.after)):
                history.update(raw)
                head, base = raw.decode().split("PR5 ")
                self.assertEqual(head.split("PR16 ")[0], archive if paid else "")
                self.assertIn(f"506174726f6c {steps} PR15 0 0 1 0 PR14 {plan.name} {NOW} 0 ", head)
                self.assertIn(f"PR8 1 1 9 3 {1-paid} 0 0 ", head)
                if paid:
                    self.assertIn(f"PR13 40007 3506 {NOW} 19 80 80 {NOW} 1 100 4 20 1 0 PR12 ", head)
                    self.assertIn("1000001206 0 70 1 4 42 ", head)
                fields = list(map(int, base.split()))
                self.assertEqual(fields[:2], [42+paid, 64000-100*paid])
                self.assertEqual(fields[5:11:2], [90, 114, 38] if paid else [60, 100, 50])
                self.assertEqual(fields[20:23], [3101504936 if paid else 28, 119, 192+paid])
                self.assertEqual(fields[50:52], [1-paid, 1])
                if paid:
                    self.assertEqual(fields[-17:], [2, 30, 1, 1, 0, 0, 1, 7, 92, 64, 1, 0, 0, 0, 1, 3, 90])
        self.assertEqual(history.hexdigest(), "e019ef6fa0845f131c37f813325ec340ed4a98f8df9e30e6af731a3c95dcd631")
        self.assertEqual(self.summary, dict(
            counts=dict(characters=20, journeys=20, ambushes=40, rounds=200, potions=20, spent=2000,
                        ranged_xp=140, magic_xp=20, character_xp=20, replays=20, restarted_replays=20, stale=1),
            final_rev=43, final_turns=63900, final_hp=90, final_stamina=114, final_mana=38, final_gold=119,
            final_character_xp=193, save_sha256=sha256(plan.after).hexdigest(), saves_sha256=history.hexdigest()))
        with patch.object(bench, "LIMIT", len(plan.before)), self.assertRaisesRegex(AssertionError, "bound"):
            bench.schedule()

    def simulate(self, fault=None):
        plans = self.cycles[:2] if fault else self.cycles
        save = Path("private/realm.save")
        files, stamps = {save: self.root}, {save: 0}
        paths = [save.with_name(f"character-{p.name}.save") for p in plans]
        directory = ('<h1>Characters</h1><form method="post" action="/play/create">'
                     '<input name="name" required><input type="checkbox" name="tracking" value="1" checked></form><a href="/">Existing adventurer</a>')
        directory += "".join(f'<a href="/c/{p.name}/"><img src="/wayfinder_buckler.webp">{p.name}</a>'
                             for p in plans)
        history = sha256(directory.encode())
        clock = calls = starts = probes = 0
        running = False

        def write(path, data):
            self.assertEqual(starts, 0)
            self.assertNotIn(path, files)
            files[path], stamps[path] = data, 0

        @contextmanager
        def launch(binary, assets, folder, now):
            nonlocal clock, starts, running
            self.assertFalse(running)
            self.assertEqual((binary, assets, folder, now), ("game", "assets", save.parent, NOW))
            self.assertEqual(files, {save: self.root, **{path: p.after if starts else p.before
                                                        for path, p in zip(paths, plans)}})
            starts += 1
            running = True
            clock += 0 if fault == "ready" else 5
            if fault == "startup":
                stamps[save] += 1
            yield starts, SimpleNamespace(pid=99)
            running = False

        def probe(port, path, form=None):
            nonlocal clock, probes
            probes += 1
            clock += 10
            if probes == 1:
                self.assertEqual((port, path, form, calls), (1, "/characters", None, 0))
                return 200, directory.encode()
            self.assertEqual((port, calls), (2, len(plans)*3))
            if probes == 2:
                name = plans[-1].name
                self.assertEqual((path, form), (f"/c/{name}/play/explore", fields(name)))
                if fault == "stale write":
                    stamps[paths[-1]] += 1
                stale = b"<small>STALE_FORM</small>"
                history.update(stale)
                return (200 if fault == "stale" else 409), stale
            name = plans[probes-3].name
            self.assertEqual((path, form), (f"/c/{name}/journey", None))
            return 200, body(name, False) + (b"!" if fault == "restart" else b"")

        def fields(name):
            return [("player", name), ("rev", "42"), ("terms", "0-0-0"), ("tier", "1"), ("focus", "0"), ("turns", "100")]

        def submit(port, path, form):
            nonlocal clock, calls
            i, j = divmod(calls, 3)
            plan = plans[i]
            self.assertEqual((port, path, form),
                             (1, "/c/" + plan.name + PATHS[j], fields(plan.name) if j == 1 else None))
            calls += 1
            clock += 0 if fault == MODES[j] else calls
            if form:
                raw = plan.after
                if fault == "award":
                    raw = raw.replace(b"0 3 0 2490338276 0 4 1", b"0 4 0 2490338276 0 3 1")
                if fault == "stock":
                    raw = raw.replace(b"PR8 1 1 9 3 0", b"PR8 1 1 9 3 1")
                files[paths[i]] = raw + (b" " if fault == "bytes" else b"")
                stamps[paths[i]] += 1
                if fault == "sibling":
                    files[paths[1]] += b"!"
                if fault == "root":
                    files[save] += b"!"
            if j == 2 and fault == "rewrite":
                stamps[paths[i]] += 1
            page = body(plan.name, j == 0)
            if isinstance(fault, tuple) and fault[0] == j:
                marker = fault[1].encode()
                self.assertIn(marker, page)
                page = page.replace(marker, fault[2].encode(), 1)
            history.update(page)
            return (500 if fault == "failed" else 200), page

        def stat(path):
            return SimpleNamespace(st_ino=stamps[path], st_mtime_ns=1, st_mode=S_IFREG, st_nlink=1)

        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t123 kB\n"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(bench, "instance", launch), patch.object(bench, "request", probe), \
                patch.object(bench, "perf_counter_ns", lambda: clock + int(calls > 0 and fault != "elapsed")), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), patch.object(hunt_bench, "request", submit), \
                patch.object(Path, "stat", stat), patch.object(Path, "lstat", stat), \
                patch.object(Path, "glob", lambda p, pattern: [f for f in files if f.match(pattern)]), \
                patch.object(Path, "read_bytes", lambda p: files[p]), patch.object(Path, "write_bytes", write), \
                patch.object(Path, "read_text", return_value=status):
            group = bench.group("game", "assets", 1, self.root, plans, self.summary)
            fixture.assert_called_once_with(self.root)
        self.assertEqual((starts, calls, probes, running), (2, 60, 22, False))
        rows = [dict(cycle=i, preview=3*i-2, explore=3*i-1, replay=3*i) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_characters_ns=15, peak_kib=123,
                                     elapsed_ns=16+sum(range(1, 61)), samples_ns=rows,
                                     responses_sha256=history.hexdigest()))
        return group

    def test_corruption(self):
        faults = {"ready": "startup order", "startup": "rewrote", "failed": "success",
                  "award": "field", "stock": "field", "bytes": "save bytes", "rewrite": "rewrote",
                  "sibling": "preserved save", "root": "preserved save", "elapsed": "elapsed time",
                  "stale": "STALE_FORM", "stale write": "rewrote", "restart": "restarted replay",
                  **dict.fromkeys(MODES, "positive request"),
                  (0, "/templates/1", "/templates/2"): "served link", (0, 'value="42"', 'value="41"'): "play/explore",
                  (0, 'name="tier"', 'disabled name="tier"'): "enabled", (0, 'value="1"', 'value="2"'): "tier offered",
                  (0, '0" selected>None</option><option value="2"', '0">None</option><option value="2" selected'): "nothing to look for",
                  (0, 'min="100"', 'min="101"'): "turn offer", (1, "63,900", "64,000"): "turn bank",
                  (1, "<b>114 ", "<b>115 "): "player pools", (2, "<b>38 ", "<b>50 "): "player pools",
                  (1, "100 turns spent", "99 turns spent"): "trip charge", (1, "90 HP", "89 HP"): "health",
                  (1, "Turn 64", "Turn 30"): "ambush order", (1, "+4 Ranged", "+5 Ranged"): "paid XP",
                  (1, "Round 7", "Round 6"): "round order", (1, "Consumed 1", "Consumed 2"): "potion debit",
                  (2, "+3 Ranged", "+2 Ranged"): "complete replay"}
        for fault, message in faults.items():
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
        args = (result, bench, bench.MODES, bench.METRICS, bench.FIRST)
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual(samples["explore"], list(range(14, 60, 3))*8)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            recorded.table(result, result, lambda run: recorded.validate(run, *args[1:]), bench.MODES, bench.METRICS)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("preview", True), ("explore", 0), ("replay", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 2), ("saves_sha256", "a"*64), ("responses_sha256", "f"*64),
                           ("ready_ns", 15), ("elapsed_ns", 100), ("peak_kib", 0), ("final_turns", 64000),
                           ("samples_ns", group["samples_ns"][1:])):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
