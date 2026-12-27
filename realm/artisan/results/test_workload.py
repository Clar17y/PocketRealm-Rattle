"""Offline checks for the named tanning workload and recorded timing schema."""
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
import artisan_bench as bench
import hunt_bench
from realm.results import recorded


MODES = ("recipes", "craft", "storage", "deposit", "withdraw", "inventory", "sell", "reload")
PATHS = ("/recipes/2", "/play/craft", "/storage", "/play/deposit", "/play/withdraw",
         "/inventory", "/play/sell-world", "/inventory")
NOW = 1_700_000_000_000


def body(name, mode, s):
    """Relevant recipe, storage and inventory fragments from the application."""
    base = "/c/" + name
    n = s.leather

    def form(action, maximum, key="100000261"):
        craft = action == "craft"
        field = "recipe" if craft else "item"
        button = '<button aria-label="Craft Rat Leather">Craft</button>' if craft else f"<button>{action}</button>"
        return (f'<form method="post" action="{base}/play/{action}">'
                f'<input type="hidden" name="player" value="{name}">'
                f'<input type="hidden" name="rev" value="{s.rev}"><input type="hidden" name="terms" value="0-0-0">'
                f'<input type="hidden" name="{field}" value="{key}">'
                f'<input type="number" name="quantity" min="1" max="{maximum}" '
                f'value="{1 if craft else maximum}" required>{button}</form>')

    html = (f'<a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {s.rev}</span>'
            f'<strong>{s.turns:,} <span>/ 64,800</span></strong>')
    notes = {"craft": f"Crafted {n} × Rat Leather · +{n*8} Tanning XP · +{24 if n == 10 else 21} character XP"
                      f" · Spent {n*5} turns · {s.turns} remaining",
             "deposit": "Deposited 3 × Rat Leather", "withdraw": "Withdrew 3 × Rat Leather",
             "sell": "Sold 2 × Rat Leather · +2 gold"}
    if mode in notes:
        html += f'<div class="notice" role="status">Saved · {notes[mode]}</div>'
    if mode in ("recipes", "craft"):
        maximum = 22 - n
        html += (f'<h1>Tanning</h1><article class="panel" id="recipe-20">\n'
                 f'<h3>Rat Leather</h3><p>Tanning level 1 · Yours {2 if n == 10 else 1}</p>'
                 f'<p>Forge · Millbrook or Thornwall</p><p>5 turns · 8 base XP each</p>'
                 f'<p>Owned · {n} in pack · 0 in stash</p><div>2 × Rat Pelt'
                 f'<p>{s.pelts} in pack · {s.stashed} in stash</p></div>Batch · Max {maximum}'
                 + form("craft", maximum, "20") + "</article>")
    else:
        html += "<b>2 / 24 slots used</b>"
        if mode in ("storage", "deposit", "withdraw"):
            html += ("<h1>Storage</h1>"
                     f"<h3>Rat Pelt</h3><p>× {s.pelts} · {s.stashed} in stash</p>"
                     + form("deposit", s.pelts, "15")
                     + f"<h3>Rat Leather</h3><p>× {n} · {s.stored} in stash</p>"
                     + form("deposit", n)
                     + f"<h3>Rat Pelt</h3><p>× {s.stashed} · {s.pelts} in backpack</p>"
                     + form("withdraw", s.stashed, "15"))
            if s.stored:
                html += f"<h3>Rat Leather</h3><p>× 3 · {n} in backpack</p>" + form("withdraw", 3)
        else:
            html += (f'<h1>Inventory</h1><div><img src="/gold.webp">{s.gold} gold</div>'
                     f"<h3>Rat Pelt</h3><p>{s.pelts} in pack · 1 gold each</p>"
                     f"<h3>Rat Leather</h3><p>{n} in pack · 1 gold each</p>"
                     + form("sell-world", n))
    return html.encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_schedule(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        self.assertEqual(self.root, arrival_restart.ROOT)
        history = sha256(self.root)
        for i, plan in enumerate(self.cycles):
            self.assertEqual(plan.name, f"Tanner_{i+1:02d}")
            qty, xp, gained, point = (9, 72, 21, 0) if i % 2 == 0 else (10, 80, 24, 1)
            older = (3, 3, 7, 7)[i % 4]
            left = (16, 14, 20, 18)[i % 4]
            for state, rev, leather, stored, gold in (
                (plan.start, 7, 0, 0, 0), (plan.made, 8, qty, 0, 0), (plan.split, 9, qty-3, 3, 0),
                (plan.merged, 10, qty, 0, 0), (plan.sold, 11, qty-2, 0, 2),
            ):
                raw = state.save
                history.update(raw)
                ledger, character = raw.split(b"PR14 ")
                expected = (f"PR18 1 {xp} {xp} {NOW} {point} 1 100000261 {leather} {stored} "
                            f"{leather if stored else 0} 0 ").encode() if rev > 7 else b""
                self.assertEqual(ledger, expected)
                header, tail = character.split(b"PR8 ")
                bag, base = tail.split(b"PR5 ")
                self.assertEqual(bag, (f"1 1 15 {left} 0 0 0 " if rev > 7 else f"1 1 15 31 {older} 0 0 ").encode())
                values = list(map(int, base.split()))
                turns = 1000 if rev == 7 else (955 if qty == 9 else 950)
                self.assertEqual(values[:4], [rev, turns, 37, NOW])
                self.assertEqual(values[17:23], [0, 1, NOW, 12345, gold, gained if rev > 7 else 0])
                self.assertEqual(values[68], 13 if rev == 7 else 13-older)
                # Undo only the projected edits and check every other field
                # against the independent fixed-clock named birth layout.
                values[:3] = [1, 86400, 0]
                values[17:19] = [1, 0]
                values[21:23] = [0, 0]
                values[68] = 0
                birth = b"PR14 " + header + b"PR5 " + " ".join(map(str, values)).encode() + b"\n"
                arrival_restart.initial(birth, plan.name)
        self.assertEqual(self.summary, dict(
            counts=dict(characters=20, crafts=20, produced=190, pelts=380, spent=950, tanning_xp=1520,
                        character_xp=450, deposits=20, withdrawals=20, sold=40, stale=1),
            final_rev=11, final_turns=950, final_gold=2, final_pelts=6, final_stashed=18,
            final_leather=8, final_stored=0, save_sha256=sha256(plan.sold.save).hexdigest(),
            saves_sha256=history.hexdigest()))

    def simulate(self, fault=None):
        plans = self.cycles[:2] if fault else self.cycles
        calls = clock = 0
        history = sha256()
        stale = []
        root = None

        @contextmanager
        def instance(binary, assets, directory, now):
            nonlocal clock, root
            self.assertEqual((binary, assets, now), ("game", "assets", NOW))
            root = directory / "realm.save"
            self.assertEqual(root.read_bytes(), self.root)
            for p in plans:
                self.assertEqual(bench.sibling(root, p.name).read_bytes(), p.start.save)
            clock += 5
            yield 42, SimpleNamespace(pid=321)

        def send(port, path, fields=None):
            nonlocal calls, clock
            self.assertEqual(port, 42)
            if calls == 0:
                self.assertEqual((path, fields), ("/c/Tanner_01/recipes/2", None))
                calls += 1
                clock += 10
                page = body(plans[0].name, "recipes", plans[0].start)
                history.update(page)
                return 200, page
            i, j = divmod(calls-1, 8)
            if i == len(plans):
                stale.append((path, fields))
                if fault == "stale write":
                    bench.sibling(root, plans[-1].name).write_bytes(b"double charge")
                clock += 500
                refusal = b"<small>STALE_FORM</small>" if fault != "stale code" else b"<small>NOT_FOUND</small>"
                history.update(refusal)
                return 409, refusal
            p = plans[i]
            mode = MODES[j]
            self.assertEqual(path, "/c/" + p.name + PATHS[j])
            s = (p.start, p.made, p.made, p.split, p.merged, p.merged, p.sold, p.sold)[j]
            target = bench.sibling(root, p.name)
            if j in (1, 3, 4, 6):
                key = ("recipe", "20") if j == 1 else ("item", "100000261")
                qty = {1: 9+i%2, 3: 3, 4: 3, 6: 2}[j]
                self.assertEqual(fields, [("player", p.name), ("rev", str(s.rev-1)), ("terms", "0-0-0"), key, ("quantity", str(qty))])
                raw = s.save
                if fault == mode + " bytes":
                    raw = raw.replace(b" 37 ", b" 38 ", 1)
                if fault == "pool clock":
                    raw = raw.replace(b" 100 1700000000000 ", b" 100 1699999999999 ", 1)
                target.write_bytes(raw)
            else:
                self.assertIsNone(fields)
                if fault == mode + " rewrite":
                    other = target.with_suffix(".new")
                    other.write_bytes(target.read_bytes())
                    other.replace(target)
            if fault == "root":
                root.write_bytes(b"changed")
            if fault == "sibling" and i == 1:
                bench.sibling(root, plans[0].name).write_bytes(b"changed")
            if fault == "extra":
                root.with_suffix(".other").write_bytes(b"unexpected")
            page = body(p.name, mode, s)
            if isinstance(fault, tuple) and fault[0] == mode:
                self.assertIn(fault[1], page)
                page = page.replace(fault[1], fault[2], 1)
            history.update(page)
            if fault != mode:
                clock += calls
            calls += 1
            return 200, page

        def timestamp():
            nonlocal clock
            clock += 1
            return clock

        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t456 kB"
        with patch.object(bench, "instance", instance), patch.object(bench, "request", send), \
                patch.object(hunt_bench, "request", send), patch.object(Path, "read_text", return_value=status), \
                patch.object(bench, "perf_counter_ns", timestamp), patch.object(hunt_bench, "perf_counter_ns", lambda: clock):
            group = bench.group("game", "assets", 1, self.root, plans, self.summary)
        self.assertEqual(calls, 161)
        self.assertEqual(stale, [("/c/Tanner_20/play/craft", [
            ("player", "Tanner_20"), ("rev", "7"), ("terms", "0-0-0"), ("recipe", "20"), ("quantity", "10")])])
        rows = [dict(cycle=i, **dict(zip(MODES, range(8*i-7, 8*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=6, first_recipes_ns=17,
                                     elapsed_ns=18+sum(range(1, 161)), peak_kib=456,
                                     responses_sha256=history.hexdigest(), samples_ns=rows))
        return group

    def test_faults(self):
        faults = dict.fromkeys(MODES, "positive request time")
        faults.update(dict.fromkeys((m+" bytes" for m in ("craft", "deposit", "withdraw", "sell")), "field"))
        faults.update(dict.fromkeys((m+" rewrite" for m in ("recipes", "storage", "inventory", "reload")), "rewrote"))
        faults.update(dict.fromkeys(("root", "sibling", "stale write"), "rewrote|preserved save"))
        faults.update({
            "extra": "campaign files", "stale code": "refusal code", "pool clock": "field",
            ("recipes", b'player" value="Tanner_01', b'player" value="Tanner_02'): "play/craft",
            ("recipes", b'rev" value="7', b'rev" value="6'): "play/craft",
            ("recipes", b'recipe" value="20', b'recipe" value="21'): "offer key",
            ("recipes", b'max="22"', b'max="21"'): "batch bounds",
            ("recipes", b"5 turns", b"6 turns"): "base XP",
            ("craft", b"Spent 45", b"Spent 44"): "receipt",
            ("craft", b"72 Tanning", b"71 Tanning"): "receipt",
            ("craft", b"Yours 1", b"Yours 2"): "Tanning level",
            ("craft", b"955 <span>", b"954 <span>"): "turn bank",
            ("craft", b"10 in pack", b"13 in pack"): "10 in pack",
            ("storage", b"2 / 24", b"1 / 24"): "slots",
            ("deposit", b"3 in stash", b"4 in stash"): "storage rows",
            ("withdraw", b"Withdrew 3", b"Withdrew 2"): "receipt",
            ("inventory", b"100000261", b"100000262"): "offer count",
            ("sell", b"2 gold</div>", b"3 gold</div>"): "gold",
            ("reload", b"7 in pack", b"9 in pack"): "pack",
        })
        for fault, message in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, message):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")

    def test_recording(self):
        group = self.simulate()
        groups = [dict(group, process=i) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="a"*64), \
                patch.object(bench, "group", side_effect=groups) as run:
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_recipes_ns", "elapsed_ns", "peak_kib"))
        args = (result, bench, bench.MODES, bench.METRICS, bench.FIRST)
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("a"*64, group["responses_sha256"]))
        for mode in MODES:
            self.assertEqual(len(samples[mode]), 128)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("craft", True), ("deposit", 0), ("sell", -1), ("reload", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("ready_ns", 17), ("peak_kib", 0), ("elapsed_ns", 20), ("final_turns", 951),
                           ("saves_sha256", "d"*64), ("samples_ns", group["samples_ns"][1:]),
                           ("responses_sha256", "c"*64)):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.object(bench, "checked_binary", side_effect=["a"*64, "b"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "e"*64
        with patch.object(bench, "checked_binary", return_value="a"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
