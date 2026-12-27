"""Exercise the forecast, simulated request loop and recorded timing reader offline."""
from contextlib import contextmanager, nullcontext
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    import badges_bench as bench
import arrival_restart
import hunt_bench
from realm.results import recorded


NOW = 1700000000000
MODES = ("overview", "home", "mine", "chop", "near", "unlock", "earned", "later", "tiers")
TOTALS = (0, 0, 6, 9, 9, 10, 10, 12, 12)
REVS = (1, 1, 2, 3, 3, 4, 4, 5, 5)
POSTS = {"mine": (0, 180), "chop": (1, 90), "unlock": (1, 30), "later": (1, 60)}
PAGE = "/achievements"
DETAIL = PAGE + "/detail/35"


def response(name, mode):
    base = "/c/" + name
    i = MODES.index(mode)
    rev, total = REVS[i], TOTALS[i]
    turns = 64800 - total*30
    html = (f'<a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {rev}</span>'
            f'<small>Turns · Free</small><strong>{turns:,} <span>/ 64,800</span></strong>')
    if mode == "unlock":
        html += f'<div role="status">Achievement unlocked · <a href="{base}{PAGE}">Prospector</a></div>'
    if mode in POSTS:
        loot = {"mine": "6 × Copper Ore · 2 × Rough Ruby · Depleted · +30 Mining XP · +9",
                "chop": "3 × Oak Log · 3 left at this spot · +15 Woodcutting XP · +4",
                "unlock": "1 × Oak Log · 2 left at this spot · +5 Woodcutting XP · +1",
                "later": "2 × Oak Log · Depleted · +10 Woodcutting XP · +3"}[mode]
        html += (f'<div role="status">Saved · Gathered {loot} character XP · Spent {POSTS[mode][1]} turns'
                 f' · {turns:,} remaining</div>')
    if mode in POSTS or mode == "home":
        html += f'<h1>Forest Edge</h1><a href="{base}{PAGE}">Achievements</a>'
        for node, item in enumerate(("Copper Ore", "Oak Log")):
            if total >= 6*(node+1):
                continue
            html += (f'<form method="post" action="{base}/play/gather">'
                     f'<input type="hidden" name="player" value="{name}">'
                     f'<input type="hidden" name="rev" value="{rev}"><input type="hidden" name="terms" value="0-0-0">'
                     f'<input type="hidden" name="node" value="{node}">'
                     '<input type="number" name="turns" min="30" max="95040" value="30" required>'
                     f'<button aria-label="Gather {item}">Gather</button></form>')
    else:
        earned = int(total >= 10)
        html += (f'<h1>Achievements</h1><b>{earned} / 155 unlocked</b><span>0 unclaimed</span>'
                 f'<progress aria-label="Achievements unlocked" value="{earned}" max="155"></progress>'
                 f'Active title · None<a href="{base}{PAGE}/gathering">Gathering <span>{earned}/4</span></a>')
        overview = mode in ("overview", "earned")
        if overview:
            html += "<article></article>" * 58
        for title, goal in [("Harvester", 100), ("Resource Baron", 500), ("Strip Miner", 1000), ("Prospector", 10)]:
            status = "Unlocked" if earned and goal == 10 else "Locked"
            value = min(total, goal)
            html += (f'<article><small>gathering</small><strong>{status}</strong><h3>{title}</h3>'
                     f'<b>{value} / {goal:,}</b><progress value="{value}" max="{goal}"></progress>')
            if overview:
                html += f'<a href="{base}{DETAIL}">View all tiers · {earned} / 4 unlocked</a></article>'
                break
            html += "</article>"
    return 200, (html + "</body></html>").encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (patch("subprocess.Popen", side_effect=AssertionError("offline schedule")),
              patch("socket.socket", side_effect=AssertionError("offline schedule"))):
            cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_checkpoints(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES), (8, 4, 20))
        self.assertEqual(self.root, arrival_restart.ROOT)
        self.assertEqual(list(self.cycles), [f"Rowan_{i:02d}" for i in range(1, 21)])
        history = sha256(self.root)
        for name, plan in self.cycles.items():
            self.assertEqual(tuple(plan), MODES)
            _, tag, tail = plan["overview"].raw.partition(b"PR14 ")
            arrival_restart.initial(tag+tail, name)
            header, inner = (tag+tail).split(b"PR5 ")
            original = list(map(int, inner.split()))
            for mode, rev, n in zip(MODES, REVS, TOTALS, strict=True):
                x = original.copy()
                x[0] = rev
                if n:
                    oak = n - 6
                    x[1] = 64800 - 30*n
                    x[20] = {6: 483019191, 9: 2560230508, 10: 3364893915, 12: 3194601925}[n]
                    x[22] = {6: 9, 9: 13, 10: 14, 12: 17}[n]
                    x[24], x[26] = 0, 6-oak
                    x[30:32], x[34:36] = [30, 30], [oak*5, oak*5]
                    x[42:47] = [6, oak, 0, 2, 0]
                awards = f"1 34 {NOW} 0" if n >= 10 else "0"
                prefix = f"PR24 {NOW} {NOW} 1 0 155 0 0 0 0 {n} {n*30} 0 0 {awards} "
                raw = prefix.encode() + header + ("PR5 " + " ".join(map(str, x)) + "\n").encode()
                self.assertEqual((plan[mode].actions, plan[mode].raw), (n, raw))
                if mode == "overview" or mode in POSTS:
                    history.update(raw)
        summary = self.summary.copy()
        summary.pop("visits_sha256")  # Independently recomputed during simulation.
        self.assertEqual(summary, dict(
            clock=NOW, counts=dict(characters=20, gathers=80, actions=240, turns_spent=7200, draws=240,
                                   unlocks=20, restarts=1, stale=1, requests=183),
            final_rev=5, final_turns=64440, final_seed=3194601925, final_actions=12, unlocked=[34],
            save_sha256=sha256(raw).hexdigest(), saves_sha256=history.hexdigest()))

    def test_rendered_evidence(self):
        name = "Rowan_01"
        for mode, old, new in [
            ("home", 'name="player" value="Rowan_01"', 'name="player" value="Rowan_02"'),
            ("mine", 'name="rev" value="2"', 'name="rev" value="1"'),
            ("mine", 'name="node" value="1"', 'name="node" value="0"'),
            ("mine", "2 × Rough Ruby", "1 × Rough Ruby"),
            ("mine", "Depleted", "1 left at this spot"),
            ("chop", "3 left at this spot", "Depleted"),
            ("chop", "<button", "<button disabled"),
            ("chop", 'name="turns"', 'name="turns" readonly'),
            ("near", "9 / 10<", "10 / 10<"),
            ("near", 'value="9" max="10"', 'value="10" max="10"'),
            ("unlock", "Prospector", "Harvester"),
            ("unlock", "Spent 30", "Spent 60"),
            ("earned", "1 / 155", "0 / 155"),
            ("earned", 'value="1" max="155"', 'value="0" max="155"'),
            ("earned", "0 unclaimed", "10 unclaimed"),
            ("earned", "/detail/35", "/detail/34"),
            ("later", "Saved", 'Extra</div><div role="status">Saved'),
            ("tiers", "Unlocked", "Locked"),
            ("tiers", "Resource Baron", "Harvester"),
            ("tiers", "</html>", ""),
        ]:
            with self.subTest(mode=mode, old=old):
                status, html = response(name, mode)
                self.assertIn(old.encode(), html)
                with self.assertRaises(AssertionError):
                    bench.verify((status, html.replace(old.encode(), new.encode(), 1)),
                                 name, mode, self.cycles[name][mode])

    def simulate(self, fault=""):
        root = Path("private/realm.save")
        data, versions = {root: self.root}, {root: 1}
        visits, bodies = sha256(), sha256()
        clock = calls = launches = 0

        def write(path, raw):
            data[path] = raw
            versions[path] = versions.get(path, 0)+1

        def stat(path):
            nonlocal clock
            clock += 1
            return SimpleNamespace(st_ino=versions[path], st_mtime_ns=0)

        @contextmanager
        def instance(binary, assets, directory, at):
            nonlocal launches, clock
            self.assertEqual((binary, assets, directory, at), ("game", "assets", root.parent, NOW))
            launches += 1
            clock += 5
            yield launches, SimpleNamespace(pid=123)

        def send(port, path, fields=None):
            nonlocal calls, clock
            n = calls
            calls += 1
            self.assertEqual(port, 1 if n <= 180 else 2)
            i, j = divmod(max(0, n-1), 9)
            mode = {0: "cold", 181: "restart", 182: "stale"}.get(n, MODES[j])
            source = {"cold": "overview", "restart": "tiers", "stale": "unlock"}.get(mode, mode)
            name = f"Rowan_{min(i+1,20):02d}"
            route = {**dict.fromkeys(POSTS, "/play/gather"), "home": "/", "near": DETAIL, "tiers": DETAIL}
            self.assertEqual(path, "/c/" + name + route.get(source, PAGE))
            if source in POSTS:
                node, turns = POSTS[source]
                rev = REVS[MODES.index(source)]-1
                self.assertEqual(urlencode(fields), f"player={name}&rev={rev}&node={node}&turns={turns}")
            else:
                self.assertIsNone(fields)
            target = root.with_name(f"character-{name}.save")
            if mode in POSTS:
                raw = self.cycles[name][mode].raw
                if fault == "in place":
                    data[target] = raw
                else:
                    write(target, raw)
            if mode == "stale":
                status = 200 if fault == "success" else 409
                html = f'<small>STALE_FORM</small><a href="/c/{name}/">Home</a></body></html>'.encode()
            else:
                status, html = response(name, source)
            if fault == mode + " rewrite":
                write(target, data[target])
            if fault == "sibling" and i == 1 and mode == "unlock":
                first = root.with_name("character-Rowan_01.save")
                write(first, data[first])
            if fault == "leak" and i == 1:
                html = html.replace(b"Home", b"Rowan_01")
            if fault == "award" and mode == "unlock":
                data[target] = data[target].replace(b" 34 ", b" 35 ", 1)
            if fault == "restart" and mode == "restart":
                html = html.replace(b"Unlocked", b"Locked")
            clock += 0 if fault == "zero" and mode == "mine" else n or 10
            visits.update(f"{mode} {path} {urlencode(fields or ())}\n".encode() + data[target])
            bodies.update(html)
            return status, html

        with (patch.object(bench, "fixture", return_value=nullcontext(root)),
              patch.object(Path, "write_bytes", write), patch.object(Path, "stat", stat),
              patch.object(Path, "read_bytes", lambda p: data[p]), patch.object(Path, "iterdir", lambda p: iter(data)),
              patch.object(Path, "read_text", return_value="VmHWM: 1234 kB"),
              patch.object(bench, "instance", instance), patch.object(bench, "request", send),
              patch.object(hunt_bench, "request", send), patch.object(bench, "perf_counter_ns", lambda: clock),
              patch.object(hunt_bench, "perf_counter_ns", lambda: clock)):
            group = bench.group("game", "assets", 1, self.root, self.cycles, self.summary)
        self.assertEqual((calls, launches), (183, 2))
        self.assertEqual(visits.hexdigest(), self.summary["visits_sha256"])
        rows = [dict(cycle=i, **dict(zip(MODES, range(9*i-8, 9*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_badges_ns=15,
                                     elapsed_ns=15+sum(range(1, 181))+181*21, peak_kib=1234,
                                     responses_sha256=bodies.hexdigest(), samples_ns=rows))
        return group

    def test_mutations(self):
        for fault, label in [("near rewrite", "rewrote"), ("restart rewrite", "rewrote"),
                             ("stale rewrite", "rewrote"), ("sibling", "rewrote"), ("award", "field"),
                             ("in place", "save replaced"), ("leak", "overview response"),
                             ("restart", "restart replay"), ("success", "STALE_FORM"), ("zero", "positive")]:
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, label):
                self.simulate(fault)

    def test_recording(self):
        group = self.simulate()
        groups = [dict(group, process=i) for i in range(1, 9)]
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups) as run):
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        args = result, bench, bench.MODES, bench.METRICS, bench.FIRST
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("a"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[key]) for key in MODES], [128]*9)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("unlock", True), ("near", 0), ("tiers", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 7), ("ready_ns", 15), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("counts", dict(group["counts"], requests=182)), ("unlocked", [35]),
                           ("samples_ns", group["samples_ns"][1:]), ("visits_sha256", "d"*64),
                           ("saves_sha256", "d"*64), ("responses_sha256", "d"*64)):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with (patch.object(bench, "checked_binary", side_effect=["a"*64, "b"*64]),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable")):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "b"*64
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories")):
            bench.measure(None, None)
