"""Offline direct-hunt fixtures, HTTP checks and recorded timing invariants."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from stat import S_IFREG
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import hunt_bench
import tactics_bench as bench
from realm.results import recorded


NOW = 1_700_000_000_000
MODES = ("hunt", "fight", "talents", "reset", "replay")
PATHS = ("/hunt", "/play/fight", "/talents/magic", "/play/respec", "/encounter")
STEPS = "4 6 0 0 0 - 50 1 2 2 70 - 34 2 0 0 0 - 50 1 0 0 0 - 50"


def expected(name, rev):
    """Build the whole wire image from fixed observations, including untouched discoveries."""
    won = rev > 42
    stats = [5, 0, 0, 0, 0, 0]
    skill = [0, 0, NOW, 0]
    head = [f"PR17 1 0 0 1 0 1 0 0 0 0 0 0 0 0 3 0 1 {STEPS}"] if won else []
    head.append(f"PR16 2 1 1 1 {NOW} {NOW} 48756e74 {STEPS}")
    if rev != 44:
        head.append("PR15 0 0 1 0")
    head += ["PR14", name, NOW, 14, "PR13", *skill, int(won), int(won), NOW, 0, 1, 0,
             "PR12", 2, 0, 0, "PR11", *stats, 5 if won else 4, *stats]
    if won:
        head += stats
    head += ["PR8", 1, 1, 9, 3, int(not won), 0, 0, "PR5"]
    hp, stamina, mana, seed = (94, 64, 38, 3958512707) if won else (70, 103, 53, 3)
    turns = {42: 64000, 43: 63950, 44: 13950}[rev]
    fields = [rev, turns, 51, NOW, 0, hp, NOW, stamina, NOW, mana, NOW] + [0]*6
    fields += [1, 0, NOW, seed, 119, 23, 0, 6, 0, 6, 0, 0, 0] + skill*3 + [0]*8
    fields += [int(not won)] + [0]*4 + skill*2
    fields += [80, 3, NOW, 1, 1, 1] if won else [77, 0, NOW, 0, 0, 0]
    fields += [0]*3 + [0]*(11*15)
    if won:
        fields[90:92] = [1, 1]
        fields += [NOW, 1, 0, 70, 103, 53, 1, 0, 1018897798, 119, 4, 0]
    else:
        fields += [0]*12
    journal = [5400, 0, 23] + [0]*21 + [20, 3, NOW, 0, 0, 1, 1, 0, 0, 1]
    for site in range(4, 23):
        journal += [site, NOW, 0, 0, 2] + [1, 0, 0, 1]*2
    journal += [NOW, 100, 100, 1, 5300, 0, 0, 0, 0, 125, 125] + [0]*12 + [1, 42, 2, 22, 0, 0, 2, 0, 0]
    return (" ".join(map(str, head + fields + journal)) + "\n").encode()


def battle():
    labels = ("Use Health Potion · 5 stamina", "Fire Bolt · 15 mana", "Heavy Attack · 35 stamina",
              "Normal Attack · 20 stamina", "Defend · Free")
    rows = [(0, 0, 4, 116, 8, 98, 53), (1, 0, 3, 113, 8, 103, 38), (2, 3, 4, 109, 5, 68, 43),
            (3, 0, 2, 107, 5, 58, 48), (4, 0, 0, 107, 5, 68, 53), (1, 1, 1, 106, 4, 78, 38),
            (2, 0, 6, 100, 4, 53, 43), (3, 0, 3, 97, 4, 44, 48), (4, 0, 1, 96, 4, 54, 53),
            (1, 6, 2, 94, 0, 64, 38)]
    html = ('<h1>Victory</h1><h2>Field Mouse</h2>10 rounds · Spent 50 turns'
            '+3 Melee XP · +1 Magic XP · +0 character XP'
            '<div class="drop"><img alt="" src="/rat_tail.webp">1 × Rat Tail</div>'
            '<div class="drop"><img alt="" src="/rat_pelt.webp">1 × Rat Pelt</div>'
            'Your HP 70 → 94 · Enemy HP 8 → 0<br>Stamina 103 → 64 · Mana 53 → 38'
            '<p>Melee 1 · Ranged 1 · Magic 1</p><small>Combat template · 4 steps</small>')
    for i, (action, hit, taken, hp, enemy, stamina, mana) in enumerate(rows, 1):
        html += f"<details><summary>Round {i} · {labels[action]} <span>{hp} HP · {enemy} HP</span></summary>"
        for side, damage in ((1, taken), (0, hit)):
            amount = f" · {damage} final" if damage else ""
            html += f'<p data-side="{side}" data-damage="{damage}">{amount}<small>You {hp} HP</small></p>'
        if i == 1:
            html += "<p>Consumed 1 × Minor Health Potion</p><p>Restored 50 HP</p>"
        html += f"<p>{hp} HP · {stamina} stamina · {mana} mana</p></details>"
    return html


def body(name, mode):
    base = "/c/" + name
    rev = 42 if mode == "hunt" else 43 if mode in ("fight", "talents") else 44
    turns = {42: "64,000", 43: "63,950", 44: "13,950"}[rev]
    html = f'<a href="{base}/">{name}</a><a href="/characters">Characters</a><div class="layout">'

    def form(path, **extra):
        fields = dict(player=name, rev=rev, terms="0-0-0", **extra)
        inputs = "".join(f'<input type="hidden" name="{k}" value="{v}">' for k, v in fields.items())
        return f'<form method="post" action="{base}{path}">{inputs}</form>'

    if mode == "hunt":
        html += (f'<a href="{base}/templates/1">Hunt</a>Preview all 4 steps · Mana above 70% → Fire Bolt'
                 '<summary>Carried potions · 1</summary>1 × Minor Health Potion')
        html += "".join(form("/play/fight", mob=i) for i in range(11))
    elif mode == "talents":
        html += ('<span>1 available</span><span>5 used</span><span>6 earned</span>'
                 '<article id="talent-36" data-state="Learned">Action unlocked · Fire Bolt</article>')
        html += form("/play/respec")
    elif mode == "reset":
        html += ('<span>6 available</span><span>0 used</span><span>6 earned</span>'
                 'Talents reset · 5 points refunded · Spent 50,000 turns'
                 f'<a href="{base}/talents/melee" aria-current="page">Melee</a>')
    else:
        html += battle()
    return (html + f"<aside><strong>{turns} <span>/ 64,800</span></strong><span>Save {rev}</span></aside>").encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_schedule(self):
        self.assertEqual((bench.GROUPS, bench.CYCLES, bench.WARMUPS, len(self.cycles)), (8, 20, 4, 20))
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_characters_ns", "elapsed_ns", "peak_kib"))
        history = sha256(self.root)
        self.assertEqual(history.hexdigest(), "98a0339e21a14bd126aaffa51b342bfe2c4af34ec7f8ecb4cb159aa02e598a0b")
        for i, plan in enumerate(self.cycles, 1):
            self.assertEqual(plan.name, f"Hunter_{i:02}")
            for rev, raw in enumerate((plan.selected, plan.fought, plan.reset), 42):
                self.assertEqual(raw, expected(plan.name, rev))
                history.update(raw)
        self.assertEqual(self.summary, dict(
            counts=dict(characters=20, hunts=20, rounds=200, potions=20, melee_xp=60, magic_xp=20,
                        resets=20, replays=20, spent=1001000), final_rev=44, final_turns=13950,
            save_sha256=sha256(raw).hexdigest(), saves_sha256=history.hexdigest()))
        with patch.object(bench, "LIMIT", len(plan.selected)), self.assertRaisesRegex(AssertionError, "input limit"):
            bench.schedule()

    def test_responses(self):
        for mode, markers in (
            ("hunt", ("templates/1", "Mana above 70%", "Carried potions · 1", 'value="1"', 'value="42"')),
            ("fight", ("Victory", "Round 8", "Restored 50", "Consumed 1", "Fire Bolt", "1 × Rat Tail",
                       "+3 Melee", "+1 Magic", "+0 character", "94 HP · 64", "6 final", 'data-damage="6"',
                       "<small>You ", "Save 43", "63,950")),
            ("talents", ("talent-36", "1 available", "play/respec", 'value="Hunter_01"')),
            ("reset", ("6 available", "5 points refunded", "50,000 turns", "13,950")),
            ("replay", ("4 steps", "Magic 1", "Save 44", "Round 10", "Field Mouse")),
        ):
            for marker in markers:
                with self.subTest(mode=mode, marker=marker), self.assertRaises(AssertionError):
                    self.simulate(change=(mode, marker))

    def simulate(self, fault=None, change=None):
        save = Path("private/realm.save")
        files = {save: self.root}
        stamps = {save: 0}
        clock = calls = probes = 0
        directory = ('<h1>Characters</h1><form method="post" action="/play/create">'
                     '<input name="name" required><input type="checkbox" name="tracking" value="1" checked></form><a href="/">Existing adventurer</a>')
        directory += "".join(f'<a href="/c/{p.name}/"><img src="/wayfinder_buckler.webp">{p.name}</a>'
                             for p in self.cycles)
        responses = sha256(directory.encode())

        def write(path, data):
            self.assertEqual(clock, 0, "driver wrote a live file")
            self.assertNotIn(path, files)
            files[path], stamps[path] = data, 0

        def launch(binary, assets, folder, now):
            nonlocal clock
            self.assertEqual((binary, assets, folder, now), ("binary", "assets", save.parent, NOW))
            self.assertEqual(len(files), 21)
            clock = 0 if fault == "ready" else 5
            if fault == "initial":
                files[save.with_name("character-Hunter_01.save")] += b" "
            if fault == "startup write":
                stamps[save] += 1
            return nullcontext((42, SimpleNamespace(pid=7)))

        def probe(port, path, form=None):
            nonlocal clock, probes
            probes += 1
            clock += 10
            if probes == 1:
                self.assertEqual((port, path, form, calls), (42, "/characters", None, 0))
                return 200, directory.encode()
            self.assertEqual((port, path, dict(form), calls),
                             (42, "/c/Hunter_20/play/fight", dict(player="Hunter_20", rev="42", terms="0-0-0", mob="1"), 100))
            if fault == "stale write":
                stamps[save] += 1
            return (200 if fault == "stale" else 409), b"<small>STALE_FORM</small>"

        def submit(port, path, form):
            nonlocal clock, calls
            i, j = divmod(calls, 5)
            plan, mode = self.cycles[i], MODES[j]
            name = plan.name
            fields = {"fight": dict(player=name, rev="42", terms="0-0-0", mob="1"),
                      "reset": dict(player=name, rev="43", terms="0-0-0")}
            self.assertEqual((port, path, None if form is None else dict(form)),
                             (42, "/c/" + name + PATHS[j], fields.get(mode)))
            calls += 1
            if fault != mode:
                clock += calls
            path = save.with_name(f"character-{name}.save")
            if form:
                files[path] = plan.fought if mode == "fight" else plan.reset
                stamps[path] += 1
                if fault == "bad " + mode:
                    files[path] = files[path].replace(b"3 0 1 4", b"2 0 2 4", 1)
            if fault == "rewrite" and mode == "replay":
                stamps[path] += 1
            if fault == "other" and mode == "fight":
                files[save.with_name("character-Hunter_02.save")] += b" "
            if fault == "root":
                files[save] += b" "
            page = body(name, mode)
            if change and change[0] == mode:
                marker = change[1]
                if marker.encode() not in page:
                    raise ValueError(f"missing synthetic marker {marker}")
                page = page.replace(marker.encode(), (marker[:-1] + "?" + marker[-1]).encode(), 1)
            if fault == "disabled" and mode == "hunt":
                page = page.replace(b'name="mob"', b'disabled name="mob"')
            if fault == "journal" and mode == "replay":
                page = page.replace(b"<aside>", b"new text<aside>")
            responses.update(page)
            return (500 if fault == "failed" else 200), page

        def stat(path):
            return SimpleNamespace(st_ino=stamps[path], st_mtime_ns=1, st_mode=S_IFREG,
                                   st_nlink=2 if fault == "link" else 1)

        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t123 kB\n"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(bench, "instance", launch), patch.object(bench, "request", probe), \
                patch.object(bench, "perf_counter_ns", lambda: clock + int(calls == 100 and fault != "elapsed")), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), patch.object(hunt_bench, "request", submit), \
                patch.object(Path, "stat", stat), patch.object(Path, "lstat", stat), \
                patch.object(Path, "glob", lambda p, pattern: [f for f in files if f.match(pattern)]), \
                patch.object(Path, "read_bytes", lambda p: files[p]), patch.object(Path, "write_bytes", write), \
                patch.object(Path, "read_text", return_value=status):
            group = bench.group("binary", "assets", 1, self.root, self.cycles, self.summary)
            fixture.assert_called_once_with(self.root)
        self.assertEqual((calls, probes), (100, 2))
        rows = [dict(cycle=i, **dict(zip(MODES, range(5*i-4, 5*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_characters_ns=15, peak_kib=123,
                                     elapsed_ns=16+sum(range(1, 101)), samples_ns=rows,
                                     responses_sha256=responses.hexdigest()))
        return group

    def test_corruption(self):
        faults = {"ready": "startup order", "startup write": "rewrote", "initial": "save bytes",
                  "bad fight": "field", "bad reset": "field", "disabled": "hidden controls",
                  "root": "preserved save", "other": "preserved save", "rewrite": "rewrote", "link": "private",
                  "failed": "success", "journal": "archived encounter", "elapsed": "elapsed time",
                  "stale": "STALE_FORM", "stale write": "rewrote", **dict.fromkeys(MODES, "positive request")}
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
        self.assertEqual([len(samples[k]) for k in MODES], [128]*5)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            recorded.table(result, result, lambda run: recorded.validate(run, *args[1:]), bench.MODES, bench.METRICS)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("fight", True), ("reset", 0), ("replay", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 2), ("saves_sha256", "a"*64), ("responses_sha256", "f"*64),
                           ("ready_ns", 15), ("elapsed_ns", 100), ("peak_kib", 0),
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
