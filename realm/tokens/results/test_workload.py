"""Offline projections, simulated Linux requests and recording corruption."""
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
    import tokens_bench as bench
import arrival_restart
import hunt_bench
from realm.results import recorded


AT = 1700086400000
MODES = ("board", "shop", "buy", "forge", "quote", "upgrade", "reload")
PATHS = ("/quests", "/quest-shop", "/play/buy-scroll", "/forge",
         "/forge/1000001271", "/play/forge-upgrade", "/quest-shop")
REVS = (1016, 1016, 1017, 1017, 1017, 1018, 1018)


def response(name, mode):
    """Independent fragments of the rendered pages, including both receipts."""
    base = "/c/" + name
    rev = REVS[MODES.index(mode)]
    turns = "64,496" if rev == 1018 else "64,596"
    uses = {1016: 0, 1017: 3, 1018: 2}[rev]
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
    if mode == "buy":
        html += ('<div class="notice" role="status">Saved · Purchased Forge Luck Scroll · Spent 35 tokens'
                 f' · 3 tokens left · 3 charges active · <a href="{base}/forge">Choose an upgrade</a></div>')
    if mode == "upgrade":
        html += ('<div class="notice" role="status">Saved · <strong>Upgrade succeeded</strong>'
                 ' · Spent 100 turns · 64,496 remaining\n'
                 f'<br>Target · {helm}<br>Sacrifice consumed · {buckler}<br>Used one charge of Forge Luck'
                 f'<br>Result · <a href="{base}/equipment#gear-1000001271">{result}</a>'
                 f' · <a href="{base}/forge/1000001271">Choose again</a>{bonus}</div>')
    if mode in ("board", "shop", "buy", "reload"):
        html += (f'<b>Quest tokens · {3 if uses else 38} available</b>'
                 f'<p>38 earned · {35 if uses else 0} spent in total</p>')
    if mode == "board":
        html += f'<h1>Quest board</h1><a href="{base}/quest-shop">Token shop</a>'
        for key, target in [(5, 8), (6, 2), (7, 200), (4, 75)]:
            html += f'<h3 id="quest-{key}"></h3><progress value="{target}" max="{target}"></progress>'
        html += form("quest-claim", "Claim reward", quest=7)
    elif mode in ("shop", "buy", "reload"):
        html += (f'<h1>Token shop</h1><a href="{base}/quests">Board</a>'
                 f'<a href="{base}/forge">Forge ›</a>')
        for i, title, price in [(1, "Talent Reset", 40), (3, "Forge Luck", 35), (4, "Forge Protection", 75)]:
            count = int(i == 3 and uses > 0)
            html += (f'<article><b>{price} tokens</b><span>{count} / {1 if i == 1 else 2} this week</span>'
                     f'<h3 id="scroll-{i}">{title} Scroll</h3><p>Lifetime purchases · {count}</p>')
            if count:
                html += f'<strong>Active · {uses} charges left</strong>'
            elif i == 3:
                html += ('<summary aria-label="Review purchase · 35 tokens · Forge Luck Scroll">Review</summary>'
                         '<p>You will have <b>3 tokens left</b>.</p>')
                html += form("buy-scroll", "Confirm Forge Luck Scroll · 35 tokens", item=3)
            html += "</article>"
        # The other products, shop_restart.py buys them. Two of them have the same price.
        html += "<article><b>35 tokens</b>You will have <b>3 tokens left</b></article>" * 2 + "<article></article>" * 10
    else:
        html += (f'<small>Millbrook · {turns} turns available</small><h1>Forge</h1>'
                 f'<a href="{base}/quest-shop">Token shop</a> · Forge Luck · {uses} left · Forge Protection · 0 left')
        if mode == "quote":
            risk = ("100.0% success · 0.0% chance the target is destroyed."
                    " Forge Luck doubles the chance up to 100% and uses one charge on every attempt.")
            html += (f'<h3>{helm}</h3><b>100 turns</b>Advance to <b>Uncommon</b><p class="wear-alert">{risk}</p>'
                     f'<h3>{buckler}</h3><p>Target · <b>{helm}</b><br>Permanent sacrifice · <b>{buckler}</b></p>'
                     f'<p>{risk} The sacrifice is always consumed. This cannot be undone.</p>')
            html += form("forge-upgrade", "Start upgrade · 100 turns<br>Target #1000001271 · Sacrifice #1000000676",
                         item=1000001271, sacrifice=1000000676)
        html += '<h2 id="targets">Choose equipment</h2>'
        if uses == 3:
            html += f'<article class="piece"><h3>{buckler}</h3><p>Backpack</p>Durability <b>40.00 / 40</b></article>'
        link = ('<a href="#upgrade">Selected</a>' if mode == "quote" else
                f'<a href="{base}/forge/1000001271">Choose #1000001271</a>')
        roll = bonus if uses == 2 else '<span class="rolls">Crafted</span>'
        html += (f'<article class="piece"><h3>{result if uses == 2 else helm}</h3><p>Backpack</p>'
                 f'Durability <b>80.00 / 80</b>{roll}{link}</article>'
                 '<article class="piece"><h3>Common Copper Helm #1000002271</h3><p>Equipped</p>'
                 f'Durability <b>80.00 / 80</b><a href="{base}/equipment#gear-1000002271">Remove in Equipment</a></article>')
    return (html + "</body></html>").encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("subprocess.Popen", side_effect=AssertionError("offline projection")):
            cls.root, cls.plans, cls.summary = bench.schedule()

    def test_projection(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.plans)), (8, 4, 20, 20))
        self.assertEqual(self.root, arrival_restart.ROOT)
        seed = 1702883732
        draws = []
        for _ in range(3):
            seed = (1664525*seed + 1013904223) & 0xffffffff
            draws.append(seed)
        self.assertGreater(draws[0] / 2**32, .60)  # unboosted destruction
        self.assertEqual(5*draws[1] // 2**32, 2)  # third head stat, +1 health
        history = sha256(self.root)
        for i, plan in enumerate(self.plans, 1):
            self.assertEqual(plan.name, f"Miner_{i:02d}")
            self.assertEqual(plan.start.replace(plan.name.encode(), b"Miner_01"), self.plans[0].start)
            board, body = plan.start.split(b"PR19 ", 1)
            # Pinned Rowan_01 after the second daily claim, before purchase.
            self.assertEqual(sha256(board).hexdigest(),
                             "19bcf855242285c78e6464268bc76c7d56ff774dee77adbf8bf4d587482dfaff")
            self.assertIn(f"PR14 {plan.name} ".encode(), body)
            self.assertIn(b"PR12 4 3 1000000676 4000 40 0 1000001271 8000 80 2 65335 "
                          b"1000002271 8000 80 3 65335 0 PR5 1016 64596 0 1700086400000 ", body)
            debit = b"PR23 1699833600000 35 0 0 0 1 1 3 0 0 0 "
            self.assertEqual(plan.paid, debit + plan.start.replace(b"PR5 1016 ", b"PR5 1017 "))
            overlay = b"PR21 1 1 1000001271 249911 PR19 "
            survivor = body.replace(b"PR12 4 3 1000000676 4000 40 0 ", b"PR12 4 2 ")
            survivor = survivor.replace(b"PR5 1016 64596 ", b"PR5 1018 64496 ")
            self.assertEqual(survivor.count(b" 1702883732 "), 1)
            survivor = survivor.replace(b" 1702883732 ", f" {seed} ".encode())
            self.assertEqual(plan.final, debit.replace(b"1 1 3 ", b"1 1 2 ") + board + overlay + survivor)
            history.update(plan.start + plan.paid + plan.final)
        summary = self.summary.copy()
        summary.pop("visits_sha256")  # Checked against actual requests in simulate().
        self.assertEqual(summary, dict(
            counts=dict(characters=20, purchases=20, tokens_spent=700, upgrades=20, sacrifices=20,
                        charges_used=20, turns_spent=2000, draws=60, restarts=1, stale=2),
            clock=AT, final_rev=1018, final_tokens=3, final_luck=2, final_turns=64496, final_seed=seed,
            final_item=1000001271, final_code=249911, save_sha256=sha256(plan.final).hexdigest(),
            saves_sha256=history.hexdigest()))

    def simulate(self, fault=""):
        root = Path("private/realm.save")
        plans = self.plans[:2] if fault else self.plans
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
            self.assertEqual((binary, assets, directory, at), ("game", "assets", root.parent, AT))
            self.assertEqual(data, {root: self.root} | {
                root.with_name(f"character-{p.name}.save"): p.final if launches else p.start for p in plans})
            launches += 1
            active = True
            clock += 5
            yield launches, SimpleNamespace(pid=123)
            active = False

        def send(port, path, fields=None):
            nonlocal calls, clock
            n = calls
            calls += 1
            extra = n - 7*len(plans)
            self.assertTrue(active)
            self.assertEqual(port, 2 if extra > 0 else 1)
            if extra > 0:
                i, j = len(plans)-1, (6, 2, 5)[extra-1]
                mode = "restart" if extra == 1 else "stale"
            else:
                i, j = divmod(max(0, n-1), 7)
                mode = MODES[j] if n else "cold"
            plan = plans[i]
            self.assertEqual(path, f"/c/{plan.name}" + PATHS[j])
            if j == 2:
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev=1016&item=3")
            elif j == 5:
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev=1017&item=1000001271&sacrifice=1000000676")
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
                    raw = plan.paid if j == 2 else plan.final
                    if fault == "in place":
                        data[target] = raw
                    else:
                        write(target, raw)
            if fault == mode + " rewrite":
                write(target, data[target])
            if fault == "sibling" and i == 1 and mode == "buy":
                write(root.with_name("character-Miner_01.save"), plan.paid)
            if fault == "root":
                write(root, self.root)
            if fault == "extra":
                write(root.with_name(".tmp"), b"")
            if fault == "leak" and i == 1 and mode == "quote":
                body = body.replace(b"Home", b"Miner_01")
            if isinstance(fault, tuple) and mode == fault[0]:
                _, where, old, new = fault
                source = data[target] if where == "save" else body
                self.assertIn(old, source)
                if where == "save":
                    data[target] = source.replace(old, new, 1)
                else:
                    body = source.replace(old, new, 1)
            visits.update(f"{mode} {path} {urlencode(fields or ())}\n".encode() + data[target])
            history.update(body)
            return (409 if mode == "stale" and fault != "stale success" else 200), body

        peak = "VmHWM: 0 kB" if fault == "peak" else "VmHWM: 456 kB"
        with (patch.object(bench, "fixture", return_value=nullcontext(root)),
              patch.object(Path, "write_bytes", write), patch.object(Path, "stat", stat),
              patch.object(Path, "read_bytes", lambda p: data[p]), patch.object(Path, "iterdir", lambda p: iter(data)),
              patch.object(Path, "read_text", return_value=peak), patch.object(bench, "instance", instance),
              patch.object(bench, "request", send), patch.object(hunt_bench, "request", send),
              patch.object(bench, "perf_counter_ns", lambda: clock),
              patch.object(hunt_bench, "perf_counter_ns", lambda: clock)):
            group = bench.group("game", "assets", 1, self.root, plans, self.summary)
        self.assertEqual((calls, launches, active), (144, 2, False))
        self.assertEqual(self.summary["visits_sha256"], visits.hexdigest())
        rows = [dict(cycle=i, **dict(zip(MODES, range(7*i-6, 7*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_board_ns=15,
                                     elapsed_ns=15+sum(range(1, 141))+141*21, peak_kib=456,
                                     responses_sha256=history.hexdigest(), samples_ns=rows))
        return group

    def test_reject_faults(self):
        faults = dict.fromkeys(MODES, "positive request time")
        faults.update(dict.fromkeys(("cold rewrite", "board rewrite", "shop rewrite", "forge rewrite",
                                     "quote rewrite", "reload rewrite", "restart rewrite", "stale rewrite",
                                     "sibling", "root"), "rewrote"))
        faults.update({
            "cold": "startup order", "in place": "save replaced", "leak": "quote response",
            "stale success": "STALE_FORM", "extra": "campaign files",
            ("board", "html", b"Home", b"Wrong"): "cold replay",
            ("board", "html", b"38 available", b"3 available"): "Quest tokens",
            ("shop", "html", b"35 tokens", b"30 tokens"): "35 tokens",
            ("shop", "html", b"3 tokens left", b"38 tokens left"): "You will have",
            ("shop", "html", b'item" value="3', b'item" value="4'): "scroll controls",
            ("shop", "html", b'player" value="Miner_01', b'player" value="Miner_02'): "play/buy-scroll",
            ("shop", "html", b"<article></article>",
             "<article><button>Confirm Forge Luck Scroll · 35 tokens</button></article>".encode()): "Confirm Forge Luck",
            ("buy", "html", b"<article></article>",
             "<article><strong>Active · 3 charges left</strong></article>".encode()): "Active",
            ("buy", "html", b"Spent 35", b"Spent 34"): "Saved",
            ("buy", "html", b"35 spent", b"0 spent"): "earned",
            ("buy", "save", b" 35 ", b" 34 "): "field",
            ("buy", "save", b"1 1 3 ", b"1 1 2 "): "field",
            ("buy", "save", b"3619364002", b"3619364001"): "field",
            ("buy", "save", b"1702883732", b"4121112547"): "field",
            ("forge", "html", b"3 left", b"0 left"): "Forge Luck",
            ("quote", "html", b"100.0%", b"60.0%"): "success",
            ("quote", "html", b"<b>100 turns", b"<b>0 turns"): "100 turns",
            ("quote", "html", b'sacrifice" value="1000000676', b'sacrifice" value="1000002271'): "rendered order",
            ("quote", "html", b'rev" value="1017', b'rev" value="1016'): "play/forge-upgrade",
            ("upgrade", "html", b"Used one charge of Forge Luck", b"Used Forge Protection"): "consumption mask",
            ("upgrade", "html", b"gear-1000001271", b"gear-1000002271"): "Saved",
            ("upgrade", "html", b"Spent 100", b"Spent 0"): "Saved",
            ("upgrade", "save", b"64496", b"64596"): "field",
            ("upgrade", "save", b"4092090893", b"1702883732"): "field",
            ("upgrade", "save", b"1 1 2 ", b"1 1 3 "): "field",
            ("upgrade", "save", b"249911", b"65335"): "field",
            ("upgrade", "save", b"4 2 1000001271", b"4 3 1000000676 4000 40 0 1000001271"): "field",
            ("upgrade", "save", b"1000002271 8000", b"1000002271 7900"): "field",
            ("reload", "html", b"2 charges", b"3 charges"): "charges",
            ("reload", "html", b"</html>", b""): "complete page",
            ("restart", "html", b"Home", b"Wrong"): "restart replay",
            ("stale", "html", b"STALE_FORM", b"NOT_FOUND"): "refusal code",
            ("stale", "html", b"</html>", b""): "complete refusal",
            ("stale", "save", b" 35 ", b" 70 "): "field",
        })
        for fault, label in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, label):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")
        with patch.dict(self.summary, visits_sha256="0"*64), self.assertRaisesRegex(AssertionError, "request history"):
            self.simulate()

    def test_recording(self):
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_board_ns", "elapsed_ns", "peak_kib"))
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
        for key, value in (("cycle", 4), ("buy", True), ("upgrade", 0), ("quote", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 7), ("ready_ns", 15), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("counts", dict(group["counts"], tokens_spent=699)), ("final_luck", 3),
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
