"""Offline checks of the earned upgrade, HTTP transcript and recording schema."""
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
    import forge_bench as bench
import arrival_restart
import hunt_bench
from realm.results import recorded


NOW = 1_700_000_000_000
MODES = ("forge", "quote", "upgrade", "inspect", "equip", "reload")
PATHS = ("/forge", "/forge/1000001271", "/play/forge-upgrade", "/equipment", "/play/equip", "/equipment")
REVS = (6, 6, 7, 7, 8, 8)


def response(name, mode):
    """Independent application fragments for the two common pieces and survivor."""
    base = "/c/" + name
    rev = REVS[MODES.index(mode)]
    turns = "64,596" if rev == 6 else "64,496"
    helm = "Common Copper Helm #1000001271"
    buckler = "Common Wayfinder Buckler #1000000676"
    result = "Uncommon Copper Helm #1000001271"
    bonus = '<span class="rolls">Forged · +1 health</span>'

    def form(action, label, **fields):
        inputs = "".join(f'<input type="hidden" name="{k}" value="{v}">'
                         for k, v in dict(player=name, rev=rev, terms="0-0-0", **fields).items())
        return f'<form method="post" action="{base}/play/{action}">{inputs}<button>{label}</button></form>'

    html = (f'<html><body><a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {rev}</span>'
            f'<small>Turns · Free</small><strong>{turns} <span>/ 64,800</span></strong>')
    if mode == "upgrade":
        html += ('<div class="notice" role="status">Saved · <strong>Upgrade succeeded</strong>'
                 ' · Spent 100 turns · 64,496 remaining\n'
                 f'<br>Target · {helm}<br>Sacrifice consumed · {buckler}'
                 f'<br>Result · <a href="{base}/equipment#gear-1000001271">{result}</a>'
                 f' · <a href="{base}/forge/1000001271">Choose again</a>{bonus}</div>')
    if mode == "equip":
        html += f'<div class="notice" role="status">Saved · Equipped {result}</div>'
    if mode in ("forge", "quote", "upgrade"):
        html += f"<small>Millbrook · {turns} turns available</small><h1>Forge</h1>"
        target = (f"<h3>{helm if rev == 6 else result}</h3><p>Backpack</p>Durability <b>80.00 / 80</b>"
                  + ('<span class="rolls">Crafted</span>' if rev == 6 else bonus))
        other = f"<h3>{buckler}</h3><p>Backpack</p>Durability <b>40.00 / 40</b>"
        if mode == "quote":
            odds = "60.0% success · 40.0% chance the target is destroyed."
            html += (f'<h2>Selected item</h2><article class="piece selected">{target}'
                     '<p>Known · Recipe level 1 · Yours 1</p></article><b>100 turns</b>'
                     '<p>Advance to <b>Uncommon</b></p><p>Luck · 0 allocated + 0 from working gear</p>'
                     f'<p class="wear-alert">{odds}</p><article class="piece">{other}'
                     '<details><summary>Review upgrade · Sacrifice #1000000676 · 100 turns</summary>'
                     f'<p>Target · <b>{helm}</b><br>Permanent sacrifice · <b>{buckler}</b></p>'
                     f'<p>{odds} The sacrifice is always consumed. This cannot be undone.</p>')
            html += form("forge-upgrade", "Start upgrade · 100 turns<br>Target #1000001271 · Sacrifice #1000000676",
                         item=1000001271, sacrifice=1000000676)
            html += '</details></article><p>Common gear cannot be rerolled.</p>'
        html += '<h2 id="targets">Choose equipment</h2>'
        if rev == 6:
            html += (f'<article class="piece">{other}'
                     f'<a href="{base}/forge/1000000676">Choose #1000000676 ›</a></article>')
        link = ('<a href="#upgrade">Selected · Review options ↑</a>' if mode == "quote" else
                f'<a href="{base}/forge/1000001271">Choose #1000001271 ›</a>')
        html += f'<article class="piece">{target}{link}</article>'
    else:
        html += (f'<h1>Equipment</h1>Armor <b>{4 if rev == 8 else 0}</b>'
                 f'HP bonus <b>+{rev-7}</b><h2>Equipped</h2>')
        bag = f'<h2 id="backpack">Backpack</h2><b>{9-rev} / 24 slots used</b>'
        card = ('<article class="piece" id="gear-1000001271"><small>Head · Uncommon</small>'
                '<h3>Copper Helm #1000001271</h3>Durability <b>80.00 / 80</b><span>+4 armor</span>' + bonus)
        if rev == 7:
            html += bag + card + form("equip", "Equip #1000001271", item=1000001271) + "</article>"
        else:
            html += card + form("unequip", "Remove #1000001271", slot=103) + "</article>" + bag
    return (html + "</body></html>").encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("subprocess.Popen", side_effect=AssertionError("offline projection")):
            cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_projection(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        self.assertEqual(self.root, arrival_restart.ROOT)
        # Six gathers, one common craft, then success, head slot stat and amount.
        seed = 12345
        draws = []
        for _ in range(10):
            seed = (1664525*seed + 1013904223) & 0xffffffff
            draws.append(seed)
        self.assertLess(draws[7] / 2**32, .60)
        digit = 1 + (5*draws[8] // 2**32)
        self.assertEqual(digit, 3)  # health, zero base so the minimum is +1
        code = (digit << 16) | (208 << 8) | 55
        self.assertEqual(code, 249911)
        history = sha256(self.root)
        for i, plan in enumerate(self.cycles, 1):
            self.assertEqual(plan.name, f"Miner_{i:02d}")
            for rev, raw in enumerate((plan.start, plan.upgraded, plan.worn), 6):
                history.update(raw)
                prefix = f"PR21 1 1 1000001271 {code} " if rev > 6 else ""
                prefix += f"PR19 2 PR18 8 15 15 {NOW} 0 0 0 "
                inventory = "3 2 1000000676 4000 40 0 " if rev == 6 else "3 1 "
                inventory += f"1000001271 8000 80 {3 if rev == 8 else 2} 65335 0 "
                header, base = raw.split(b"PR5 ")
                character, rack = header.split(b"PR12 ")
                self.assertEqual(rack, inventory.encode())
                self.assertTrue(character.startswith(prefix.encode() + f"PR14 {plan.name} ".encode()))
                values = list(map(int, base.split()))
                self.assertEqual(base, " ".join(map(str, values)).encode() + b"\n")
                self.assertEqual(values[:4], [rev, 64596 if rev == 6 else 64496, 0, NOW+1000])
                self.assertEqual(values[17:25], [0, 1, NOW, draws[6 if rev == 6 else 9], 0, 20, 5, 0])
                self.assertEqual(values[30:32], [30, 30])
                self.assertEqual(values[45], 2)
                self.assertEqual(values[55:57], [24, 24])
                # Undo only the known changes and check every other birth field.
                values[:4] = [1, 86400, 0, NOW]
                values[17:25] = [1, 0, NOW, 12345, 0, 0, 5, 6]
                values[30:32] = values[55:57] = [0, 0]
                values[45] = 0
                birth = character[len(prefix):] + b"PR12 2 1 1000000676 4000 40 1 0 PR5 "
                arrival_restart.initial(birth + " ".join(map(str, values)).encode() + b"\n", plan.name)
        summary = dict(self.summary)
        summary.pop("visits_sha256")  # Rebuilt from the requests in simulate().
        self.assertEqual(summary, dict(
            counts=dict(characters=20, upgrades=20, sacrifices=20, equips=20, spent=2000,
                        draws=60, restarts=1, stale=2),
            clock=NOW+1000, final_rev=8, final_turns=64496, final_seed=draws[9],
            final_item=1000001271, final_code=code, final_slots=1,
            save_sha256=sha256(plan.worn).hexdigest(), saves_sha256=history.hexdigest()))

    def simulate(self, fault=None):
        root = Path("private/realm.save")
        plans = self.cycles[:2] if fault else self.cycles
        data, versions = {root: self.root}, {root: 1}
        visits, history = sha256(), sha256()
        clock = calls = launches = 0
        active = False

        def write(path, raw):
            data[path] = raw
            versions[path] = versions.get(path, 0) + 1

        def stat(path):
            nonlocal clock
            clock += 1
            return SimpleNamespace(st_ino=versions[path], st_mtime_ns=0)

        @contextmanager
        def instance(binary, assets, directory, at):
            nonlocal active, launches, clock
            self.assertFalse(active)
            self.assertEqual((binary, assets, directory, at), ("game", "assets", root.parent, NOW+1000))
            self.assertEqual(data, {root: self.root} | {
                root.with_name(f"character-{p.name}.save"): p.worn if launches else p.start for p in plans})
            launches += 1
            active = True
            clock += 5
            yield 40 + launches, SimpleNamespace(pid=123)
            active = False

        def send(port, path, fields=None):
            nonlocal calls, clock
            n = calls
            calls += 1
            extra = n - 6*len(plans)
            self.assertTrue(active)
            self.assertEqual(port, 42 if extra > 0 else 41)
            if extra > 0:
                i, j = len(plans)-1, (5, 2, 4)[extra-1]
                mode = "restart" if extra == 1 else "stale"
            else:
                i, j = divmod(max(0, n-1), 6)
                mode = MODES[j] if n else "cold"
            plan = plans[i]
            self.assertEqual(path, f"/c/{plan.name}" + PATHS[j])
            if j == 2:
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev=6&item=1000001271&sacrifice=1000000676")
            elif j == 4:
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev=7&item=1000001271")
            else:
                self.assertIsNone(fields)
            target = root.with_name(f"character-{plan.name}.save")
            if fault != mode:
                clock += 1000 if extra > 0 else n or 10
            if mode == "stale":
                body = b"<html><body><small>STALE_FORM</small></body></html>"
            else:
                body = response(plan.name, MODES[j])
                if fields:
                    raw = plan.upgraded if j == 2 else plan.worn
                    if fault == "in place":
                        data[target] = raw
                    else:
                        write(target, raw)
            if fault == mode + " rewrite":
                write(target, data[target])
            if fault == "sibling" and i == 1:
                write(root.with_name("character-Miner_01.save"), plan.start)
            if fault == "leaked name" and i == 1 and mode == "quote":
                body = body.replace(b"Home", b"Miner_01")
            if fault == "root":
                write(root, self.root)
            if fault == "extra":
                write(root.with_name(".tmp"), b"")
            if isinstance(fault, tuple) and mode == fault[0]:
                _, where, old, new = fault
                if where == "save":
                    self.assertIn(old, data[target])
                    data[target] = data[target].replace(old, new, 1)
                else:
                    self.assertIn(old, body)
                    body = body.replace(old, new, 1)
            visits.update(f"{mode} {path} {urlencode(fields or ())}\n".encode() + data[target])
            history.update(body)
            return (409 if mode == "stale" and fault != "stale success" else 200), body

        peak = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t456 kB"
        with (patch.object(bench, "fixture", return_value=nullcontext(root)),
              patch.object(Path, "write_bytes", write), patch.object(Path, "stat", stat),
              patch.object(Path, "read_bytes", lambda p: data[p]), patch.object(Path, "iterdir", lambda p: iter(data)),
              patch.object(Path, "read_text", return_value=peak), patch.object(bench, "instance", instance),
              patch.object(bench, "request", send), patch.object(hunt_bench, "request", send),
              patch.object(bench, "perf_counter_ns", lambda: clock),
              patch.object(hunt_bench, "perf_counter_ns", lambda: clock)):
            group = bench.group("game", "assets", 1, self.root, plans, self.summary)
        self.assertEqual((calls, launches, active), (124, 2, False))
        self.assertEqual(self.summary["visits_sha256"], visits.hexdigest())
        rows = [dict(cycle=i, **dict(zip(MODES, range(6*i-5, 6*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_forge_ns=15,
                                     elapsed_ns=15+sum(range(1, 121))+121*21, peak_kib=456,
                                     responses_sha256=history.hexdigest(), samples_ns=rows))
        return group

    def test_reject_faults(self):
        faults = dict.fromkeys(MODES, "positive request time")
        faults.update(dict.fromkeys(("cold rewrite", "forge rewrite", "quote rewrite", "inspect rewrite",
                                     "reload rewrite", "restart rewrite", "stale rewrite", "root", "sibling"), "rewrote"))
        faults.update({
            "cold": "startup order", "extra": "campaign files", "in place": "save replaced",
            "leaked name": "quote response", "stale success": "STALE_FORM",
            ("cold", "html", b"forge/1000001271", b"forge/1000000676"): "Choose",
            ("forge", "html", b"Home", b"Wrong"): "cold replay",
            ("quote", "html", b'player" value="Miner_01', b'player" value="Miner_02'): "play/forge-upgrade",
            ("quote", "html", b'rev" value="6', b'rev" value="5'): "play/forge-upgrade",
            ("quote", "html", b'item" value="1000001271', b'item" value="1000000676'): "rendered order",
            ("quote", "html", b'sacrifice" value="1000000676', b'sacrifice" value="1000001271'): "rendered order",
            ("quote", "html", b'hidden" name="sacrifice', b'text" name="sacrifice'): "hidden sacrifice",
            ("quote", "html", b"80.00", b"79.00"): "Durability",
            ("quote", "html", b"<b>100 turns", b"<b>0 turns"): "100 turns",
            ("quote", "html", b"40.0%", b"0.0%"): "chance",
            ("upgrade", "html", b"Upgrade succeeded", b"Target destroyed"): "Saved",
            ("upgrade", "html", b"Spent 100", b"Spent 200"): "Saved",
            ("upgrade", "html", b"gear-1000001271", b"gear-1000000676"): "Saved",
            ("upgrade", "save", b"64496", b"64396"): "field",
            ("upgrade", "save", b"3364893915", b"2129828778"): "field",
            ("upgrade", "save", b"1000001271 249911", b"1000000676 249911"): "field",
            ("upgrade", "save", b"249911", b"65335"): "field",
            ("upgrade", "save", b"65335", b"249911"): "field",
            ("upgrade", "save", b"3 1 1000001271", b"3 2 1000000676 4000 40 0 1000001271"): "field",
            ("inspect", "html", b"80.00", b"79.00"): "Durability",
            ("inspect", "html", b"+1 health", b"+1 luck"): "Forged",
            ("inspect", "html", b'item" value="1000001271', b'item" value="1000000676'): "consumed",
            ("equip", "html", b"HP bonus <b>+1", b"HP bonus <b>+0"): "HP bonus",
            ("equip", "html", b"103", b"102"): "remove slots",
            ("equip", "save", b"80 3 65335", b"80 2 65335"): "field",
            ("reload", "html", b"Home", b"Wrong"): "equipment replay",
            ("reload", "html", b"</html>", b""): "complete page",
            ("restart", "html", b"Uncommon", b"Common"): "restart replay",
            ("restart", "save", b"249911", b"249912"): "field",
            ("stale", "html", b"STALE_FORM", b"NOT_FOUND"): "refusal code",
            ("stale", "html", b"</html>", b""): "complete refusal",
            ("stale", "save", b"64496", b"64396"): "field",
        })
        for fault, label in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, label):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")

    def test_recording(self):
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_forge_ns", "elapsed_ns", "peak_kib"))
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
        for key, value in (("cycle", 4), ("quote", True), ("upgrade", 0), ("reload", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 7), ("ready_ns", 15), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("counts", dict(group["counts"], spent=1999)), ("final_code", 65335),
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
