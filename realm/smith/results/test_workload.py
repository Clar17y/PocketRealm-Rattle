"""Offline projection, HTTP transcript and timing checks for the named miners."""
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
    import smith_bench as bench
import arrival_restart
import hunt_bench
from realm.results import recorded


NOW = 1_700_000_000_000
MODES = ("recipes", "craft", "inventory", "inspect", "equip", "reload")
PATHS = ("/recipes/5", "/play/craft", "/inventory", "/equipment", "/play/equip", "/equipment")


def response(name, mode):
    """Render just the relevant named application fragments, independently of the driver."""
    base = "/c/" + name
    rev = dict(recipes=4, craft=5, inventory=5, inspect=5, equip=6, reload=6)[mode]

    def form(action, field, value, label, extra=""):
        return (f'<form method="post" action="{base}/play/{action}">'
                f'<input type="hidden" name="player" value="{name}">'
                f'<input type="hidden" name="rev" value="{rev}"><input type="hidden" name="terms" value="0-0-0">'
                f'<input type="hidden" name="{field}" value="{value}">{extra}<button>{label}</button></form>')

    turns = "64,606" if rev == 4 else "64,596"
    html = (f'<a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {rev}</span>'
            f'<small>Turns · Free</small><strong>{turns} <span>/ 64,800</span></strong>')
    item = ('<div class="drop"><img alt="" src="/copper_helm.webp"><span>'
            f'<a href="{base}/equipment#gear-1000001271">Common Copper Helm #1000001271</a>'
            ' · Backpack · Head slot · Durability 80.00 / 80<span class="rolls">Crafted</span></span></div>')
    if mode == "craft":
        html += ('<div class="notice" role="status">Saved · Crafted 1 × Copper Helm · +15 Armorsmithing XP'
                 ' · +4 character XP · Spent 10 turns · 64,596 remaining' + item + '</div>')
    if mode == "equip":
        html += '<div class="notice" role="status">Saved · Equipped Common Copper Helm #1000001271</div>'
    if mode in ("recipes", "craft"):
        html += ('<h1>Armorsmithing</h1>Backpack · 22 free of 24<article class="panel" id="recipe-74">'
                 '<h3>Copper Helm</h3><p>Armorsmithing level 1 · Yours 1</p>'
                 '<p>Forge · Millbrook or Thornwall</p><p>10 turns · 15 base XP each</p>'
                 f'<a href="{base}/catalog#template-55">Gear details</a>')
        if rev == 5:
            html += f'<a href="{base}/equipment">Owned × 1</a>'
        html += '<ul><li><div>3 × Copper Ingot'
        if rev == 4:
            html += '<p>3 in pack · 0 in stash</p></div></li></ul>'
            html += form("craft", "recipe", 74, "Craft", '<label>Batch · Max 1<input type="number" '
                         'name="quantity" min="1" max="1" value="1" required></label>').replace(
                             "<button>", '<button aria-label="Craft Copper Helm">')
        else:
            html += (' <b class="short">Need 3 more</b><p>0 in pack · 0 in stash</p></div></li></ul>'
                     '<p class="refusal">Missing ingredients</p>')
        html += "</article>"
    elif mode == "inventory":
        html += ('<h1>Inventory</h1><b>2 / 24 slots used</b><h3>Rough Ruby</h3><p>2 in pack · 1 gold each</p>'
                 '<h2>Individual equipment</h2>'
                 f'<a href="{base}/equipment#gear-1000000676">Common Wayfinder Buckler #1000000676</a> · Equipped'
                 + item)
    else:
        html += (f'<h1>Equipment</h1>Armor <b>{4 if rev == 6 else 0}</b><h2>Equipped</h2>'
                 '<article class="piece" id="gear-1000000676"><h3>Wayfinder Buckler #1000000676</h3>'
                 + form("unequip", "slot", 102, "Remove #1000000676") + '</article>')
        bag = f'<h2 id="backpack">Backpack</h2><b>{1 if rev == 6 else 2} / 24 slots used</b>'
        helmet = ('<article class="piece" id="gear-1000001271"><small>Head · Common</small>'
                  '<h3>Copper Helm #1000001271</h3>Durability <b>80.00 / 80</b>'
                  '<span>+4 armor</span><span class="rolls">Crafted</span>')
        if rev == 5:
            html += bag + helmet + form("equip", "item", 1000001271, "Equip #1000001271") + "</article>"
        else:
            html += helmet + form("unequip", "slot", 103, "Remove #1000001271") + "</article>" + bag
    return html.encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("subprocess.Popen", side_effect=AssertionError("offline projection")):
            cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_projections(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        self.assertEqual(self.root, arrival_restart.ROOT)
        history = sha256(self.root)
        for i, plan in enumerate(self.cycles, 1):
            self.assertEqual(plan.name, f"Miner_{i:02d}")
            for rev, raw in enumerate((plan.start, plan.made, plan.worn), 4):
                history.update(raw)
                front, base = raw.split(b"PR5 ")
                ledger = b"PR19 2 PR18 8 15 15 1700000000000 0 0 0 " if rev > 4 else b""
                rack = b"PR12 2 1 1000000676 4000 40 1 0 "
                character, items = front.split(b"PR12 ")
                expected = (f"3 2 1000000676 4000 40 1 1000001271 8000 80 {rev-3} 65335 0 ".encode()
                            if rev > 4 else rack[5:])
                self.assertEqual(items, expected)
                self.assertTrue(character.startswith(ledger + f"PR14 {plan.name} ".encode()))
                values = list(map(int, base.split()))
                self.assertEqual(base, " ".join(map(str, values)).encode() + b"\n")
                # Reverse the six mining draws, free return, refining and first order.
                self.assertEqual(values[:4], [4, 64605, 0, NOW] if rev == 4 else [rev, 64596, 0, NOW+1000])
                self.assertEqual(values[17:25], [0, 1, NOW, 483019191 if rev == 4 else 2129828778,
                                                  0, 16 if rev == 4 else 20, 5, 0])
                self.assertEqual(values[30:32], [30, 30])
                self.assertEqual(values[42:49], [0, 0, 0, 2, 0, 0, 3 if rev == 4 else 0])
                self.assertEqual(values[55:57], [24, 24])
                values[:4] = [1, 86400, 0, NOW]
                values[17:25] = [1, 0, NOW, 12345, 0, 0, 5, 6]
                values[30:32] = values[55:57] = [0, 0]
                values[45] = values[48] = 0
                birth = character[len(ledger):] + rack + b"PR5 " + " ".join(map(str, values)).encode() + b"\n"
                arrival_restart.initial(birth, plan.name)
        summary = dict(self.summary)
        summary.pop("visits_sha256")  # Checked against the actual requests in simulate().
        self.assertEqual(summary, dict(
            counts=dict(characters=20, crafts=20, equips=20, ingots=60, spent=200,
                        armorsmithing_xp=300, character_xp=80, stale=2),
            clock=NOW+1000, final_rev=6, final_turns=64596, final_seed=2129828778, final_item=1000001271,
            final_slots=1, save_sha256=sha256(plan.worn).hexdigest(), saves_sha256=history.hexdigest()))

    def simulate(self, fault=None):
        # In-memory private files, distinct inodes even on equal-byte replacement.
        root = Path("private/realm.save")
        data = {root: self.root}
        versions = {root: 1}
        plans = self.cycles[:2] if fault else self.cycles
        clock = calls = 0
        history = sha256()
        visits = sha256()

        def write(path, raw):
            data[path] = raw
            versions[path] = versions.get(path, 0)+1

        def stat(path):
            nonlocal clock
            clock += 1  # Validation is outside individual HTTP timings.
            return SimpleNamespace(st_ino=versions[path], st_mtime_ns=0)

        @contextmanager
        def instance(binary, assets, directory, at):
            nonlocal clock
            self.assertEqual((binary, assets, directory, at), ("game", "assets", root.parent, NOW+1000))
            self.assertEqual(data, {root: self.root} | {
                root.with_name(f"character-{p.name}.save"): p.start for p in plans})
            clock += 5
            yield 42, SimpleNamespace(pid=123)

        def send(port, path, fields=None):
            nonlocal clock, calls
            self.assertEqual(port, 42)
            n = calls
            calls += 1
            stale = n > len(plans)*6
            if stale:
                i, j = len(plans)-1, (1, 4)[n-len(plans)*6-1]
            else:
                i, j = divmod(max(n-1, 0), 6)
            plan = plans[i]
            mode = "stale" if stale else "cold" if not n else MODES[j]
            self.assertEqual(path, "/c/" + plan.name + PATHS[j])
            if j == 1:
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev=4&recipe=74&quantity=1")
            elif j == 4:
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev=5&item=1000001271")
            else:
                self.assertIsNone(fields)
            target = root.with_name(f"character-{plan.name}.save")
            if stale:
                body = b"<small>STALE_FORM</small>"
                clock += 1000
            else:
                body = response(plan.name, MODES[j])
                if mode != fault:
                    clock += n or 10
                if fields:
                    raw = plan.made if j == 1 else plan.worn
                    if mode + " bytes" == fault:
                        raw = raw.replace(b"64596", b"64586") if j == 1 else plan.made
                    write(target, raw)
            if fault == mode + " rewrite":
                write(target, data[target])
            if fault == "sibling" and i == 1:
                write(root.with_name("character-Miner_01.save"), plan.start)
            if fault == "root":
                write(root, self.root)
            if isinstance(fault, tuple) and mode == fault[0]:
                self.assertIn(fault[1], body)
                body = body.replace(fault[1], fault[2], 1)
            visits.update(f"{mode} {path} {urlencode(fields or ())}\n".encode() + data[target])
            history.update(body)
            return (409 if stale else 200), body

        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t456 kB"
        with (patch.object(bench, "fixture", return_value=nullcontext(root)),
              patch.object(Path, "write_bytes", write), patch.object(Path, "stat", stat),
              patch.object(Path, "read_bytes", lambda p: data[p]), patch.object(Path, "iterdir", lambda p: iter(data)),
              patch.object(Path, "read_text", return_value=status), patch.object(bench, "instance", instance),
              patch.object(bench, "request", send), patch.object(hunt_bench, "request", send),
              patch.object(bench, "perf_counter_ns", lambda: clock), patch.object(hunt_bench, "perf_counter_ns", lambda: clock)):
            group = bench.group("game", "assets", 1, self.root, plans, self.summary)
        self.assertEqual(calls, 123)
        self.assertEqual(self.summary["visits_sha256"], visits.hexdigest())
        rows = [dict(cycle=i, **dict(zip(MODES, range(6*i-5, 6*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_recipes_ns=15,
                                     elapsed_ns=15+sum(range(1, 121))+121*21, peak_kib=456,
                                     responses_sha256=history.hexdigest(), samples_ns=rows))
        return group

    def test_reject_faults(self):
        faults = dict.fromkeys(MODES, "positive request time")
        faults.update(dict.fromkeys(("craft bytes", "equip bytes"), "field"))
        faults.update(dict.fromkeys(("cold rewrite", "recipes rewrite", "inventory rewrite", "inspect rewrite",
                                     "reload rewrite", "stale rewrite", "root", "sibling"), "rewrote"))
        faults.update({
            ("cold", b'player" value="Miner_01', b'player" value="Miner_02'): "play/craft",
            ("recipes", b'rev" value="4', b'rev" value="3'): "play/craft",
            ("recipes", b'recipe" value="74', b'recipe" value="75'): "rendered order",
            ("recipes", b'max="1"', b'max="2"'): "batch bounds",
            ("recipes", b"3 in pack", b"2 in pack"): "3 in pack",
            ("craft", b"Spent 10", b"Spent 11"): "Saved",
            ("craft", b"15 Armor", b"16 Armor"): "Saved",
            ("craft", b"gear-1000001271", b"gear-1000000676"): "Saved",
            ("craft", b"0 in pack", b"3 in pack"): "0 in pack",
            ("inventory", b"80.00", b"79.00"): "Durability",
            ("inspect", b'item" value="1000001271', b'item" value="1000000676'): "rendered order",
            ("equip", b"Armor <b>4", b"Armor <b>0"): "Armor",
            ("equip", b"1 / 24", b"2 / 24"): "slots",
            ("equip", b"103", b"102"): "remove slots",
            ("reload", b"Home", b"Changed"): "equipment replay",
            ("stale", b"STALE_FORM", b"NOT_FOUND"): "refusal code",
        })
        for fault, label in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, label):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")

    def test_recording(self):
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_recipes_ns", "elapsed_ns", "peak_kib"))
        group = self.simulate()
        groups = [dict(group, process=i) for i in range(1, 9)]
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups) as run):
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        args = result, bench, bench.MODES, bench.METRICS, bench.FIRST
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("a"*64, group["responses_sha256"]))
        for key in MODES:
            self.assertEqual(len(samples[key]), 128)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("craft", True), ("equip", 0), ("reload", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 7), ("ready_ns", 15), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("counts", dict(group["counts"], spent=199)), ("final_seed", 483019191),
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
