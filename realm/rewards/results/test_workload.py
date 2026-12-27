"""Exercise the reward forecasts, requests and timing reader without a server."""
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.rewards.results import check
import hunt_bench
import reward_restart as restart
import rewards_bench as bench


NOW = 1700000000000
MODES = ("achievements", "claim", "character", "allocate", "reload")
CLAIM = "/play/achievement-claim"
ALLOC = "/play/allocate"
STATS = ("Vitality", "Strength", "Dexterity", "Intelligence", "Luck", "Evasion")


def projections():
    # Only the reward-plans.mjs fields needed by the four save forecasts.
    hunt = [0, 1, 2, 3, 52, 53, 54]
    named = [31, 32, 33]
    trip = [13, 16, 44, 45, 46]

    def view(owned, balance, earned=0, *, fresh=(), vit=5, strength=0, **action):
        return dict(owned=owned, balance=balance, earned=earned, fresh=fresh,
                    stats=[vit, strength, 0, 0, 0, 0], **action)

    views = dict(
        tracking=view([], 99), victory=view(hunt, 99, fresh=hunt), rested=view(hunt, 99),
        two=view(hunt, 101, 2, claim=3), three=view(hunt, 102, 3, claim=2),
        vitality=view(hunt, 0, 3, vit=107, spend=[0, 102]), later=view(hunt, 0, 3, vit=107),
        optin=view([], 103, vit=0), level=view(named, 104, vit=0, fresh=named),
        veteran=view(named, 105, 1, vit=0, claim=32), legend=view(named, 108, 4, vit=0, claim=33),
        strength=view(named, 0, 4, vit=0, strength=108, spend=[1, 108]),
        forest=view([44, 45], 1, fresh=[44, 45]), exits=view(trip, 1, fresh=[13, 16, 46]),
        refund=view(trip, 1, claim=13), mixed=view(trip, 3, 2, claim=46))
    rewards = {2: [1, 0, 0], 3: [2, 0, 0], 13: [0, 1000, 0], 32: [1, 0, 0], 33: [3, 0, 0],
               46: [2, 0, 0], 54: [0, 0, 144]}
    return dict(views=views, rewards=rewards, departure=125 + int(0.4 + 107*0.04))


def response(name, mode):
    base = "/c/" + name
    rev = (20003, 20004, 20004, 20005, 20005)[MODES.index(mode)]
    html = (f'<a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {rev}</span>'
            '<small>Turns · Free</small><strong>64,620 <span>/ 64,800</span></strong>')

    def form(path, field, value, control):
        return (f'<form method="post" action="{base}{path}">'
                f'<input type="hidden" name="player" value="{name}">'
                f'<input type="hidden" name="rev" value="{rev}"><input type="hidden" name="terms" value="0-0-0">'
                f'<input type="hidden" name="{field}" value="{value}">{control}</form>')

    receipt = ""
    if mode in ("achievements", "claim"):
        pending = mode == "achievements"
        html += f'<h1>Achievements</h1><b>3 / 155 unlocked</b><span>{int(pending)} unclaimed</span>'
        if pending:
            html += form(CLAIM, "achievement", 33, "<button>Claim points</button>")
        else:
            receipt = f'Reward claimed · +3 attribute points · <a href="{base}/character">Spend points</a>'
    else:
        balance = 108 if mode == "character" else 0
        html += ('<h1>Character</h1><small>Adventurer · Level 100</small>'
                 f'<b>1,000,000 character XP · {balance} attribute points unspent</b>')
        for i, key in enumerate(STATS):
            html += f'<h3>{key}</h3><strong>{108-balance if i == 1 else 0}</strong>'
            if balance:
                html += form(ALLOC, "attribute", i, '<select name="points"><option value="108">108</option>'
                             '</select><button>Allocate</button>')
        if mode == "allocate":
            receipt = "+108 Strength · New total 108 · 0 unspent"
    if receipt:
        html += f'<div class="notice" role="status">Saved · {receipt}</div>'
    return 200, (html + "</body></html>").encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline workload")))
        cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_restart_controls(self):
        with patch.object(restart, "reference", return_value=projections()):
            result = restart.run(None)
        self.assertEqual(result, dict(check.EXPECTED["reward_restart"], http=False))

    def test_checkpoints(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES), (8, 4, 20))
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(self.root, bench.named.ROOT)
        self.assertEqual([p.name for p in self.cycles], [f"Hero_{i:02d}" for i in range(1, 21)])
        history = sha256(self.root)
        for plan in self.cycles:
            start = restart.fields(plan.start)
            self.assertEqual((start[0], start[1], start[20], start[22:24]), (20003, 64620, 483019191, [1000000, 105]))
            for i, raw in enumerate((plan.start, plan.paid, plan.final)):
                paid = int(i > 0)
                ledger = f"PR25 {1+paid} 32 20003 {NOW+1} " + (f"33 20004 {NOW+2} " if paid else "")
                book = (f"PR24 {NOW} {NOW+1+paid} 20001 {1+paid} 155 0 0 0 0 6 180 0 0 3 "
                        f"31 {NOW+1} 0 32 {NOW+1} 1 33 {NOW+1} {paid} PR14 {plan.name} ")
                self.assertTrue(raw.startswith((ledger+book).encode()))
                self.assertEqual(raw.count(b"PR11 "), int(i == 2))
                if i == 2:
                    self.assertIn(b"PR11 0 108 0 0 0 0 0 PR5 ", raw)
                expected = start.copy()
                expected[0], expected[23] = 20003+i, (105, 108, 0)[i]
                self.assertEqual(restart.fields(raw), expected)
                history.update(raw)
        self.assertEqual(self.summary, dict(
            counts=dict(characters=20, claims=20, points_claimed=60, allocations=20, points_spent=2160,
                        unfunded=1, restarts=1, stale=2, duplicate=1),
            clock=NOW+2, final_rev=20005, final_turns=64620, final_seed=483019191,
            final_earned=4, final_attributes=0, final_stats=[0, 108, 0, 0, 0, 0],
            save_sha256=sha256(self.cycles[-1].final).hexdigest(), saves_sha256=history.hexdigest(),
            visits_sha256="7c01c125cd03bc7187b94de7cf534ac040aaca4b0486e2958c4cfdb7a491259c"))

    def test_rendered_evidence(self):
        plan = self.cycles[0]
        for mode, old, new in [
            ("achievements", 'value="Hero_01"', 'value="Hero_02"'),
            ("achievements", 'value="33"', 'value="32"'),
            ("achievements", "Claim points", "Claim turns"),
            ("claim", "0 unclaimed", "1 unclaimed"),
            ("claim", "+3 attribute points", "+1 attribute point"),
            ("character", "108 attribute points", "105 attribute points"),
            ("character", 'value="20004"', 'value="20003"'),
            ("character", 'value="1"', 'value="0"'),
            ("character", 'value="108"', 'value="105"'),
            ("allocate", "New total 108", "New total 105"),
            ("allocate", "Save 20005", "Save 20004"),
            ("reload", "<strong>108", "<strong>105"),
            ("reload", "0 attribute points", "3 attribute points"),
            ("reload", "</body>", '<div role="status">Saved</div></body>'),
            ("reload", "</html>", ""),
        ]:
            with self.subTest(mode=mode, old=old):
                status, body = response(plan.name, mode)
                self.assertIn(old.encode(), body)
                with self.assertRaises(AssertionError):
                    bench.verify((status, body.replace(old.encode(), new.encode())), plan, mode)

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
            self.assertEqual((binary, assets, directory, at), ("game", "assets", root.parent, NOW+2))
            launches += 1
            clock += 5
            yield launches, SimpleNamespace(pid=123)

        # Separate the cold read, premature spend and four restart checks
        # from the 20 five-request cycles. Only funded POSTs replace files.
        extra = {0: ("cold", "achievements"), 1: ("unfunded", "allocate"),
                 102: ("restart", "reload"), 103: ("stale", "claim"),
                 104: ("stale", "allocate"), 105: ("duplicate", "claim")}
        errors = {"unfunded": (400, "INSUFFICIENT_ATTRIBUTE_POINTS"), "stale": (409, "STALE_FORM"),
                  "duplicate": (400, "ALREADY_CLAIMED")}

        def send(port, path, fields=None):
            nonlocal calls, clock
            n = calls
            calls += 1
            self.assertEqual(port, 1 if n < 102 else 2)
            i, j = divmod(max(0, n-2), 5)
            plan = self.cycles[min(i, 19)]
            mode, action = extra.get(n, (MODES[j], MODES[j]))
            suffix = {"achievements": "/achievements", "claim": CLAIM, "allocate": ALLOC}
            self.assertEqual(path, "/c/" + plan.name + suffix.get(action, "/character"))
            if action in ("claim", "allocate"):
                rev = {"unfunded": 20003, "duplicate": 20005}.get(mode, 20003 if action == "claim" else 20004)
                args = "achievement=33" if action == "claim" else "attribute=1&points=108"
                self.assertEqual(urlencode(fields), f"player={plan.name}&rev={rev}&{args}")
            else:
                self.assertIsNone(fields)
            target = root.with_name(f"character-{plan.name}.save")
            if mode in errors:
                status, code = errors[mode]
                html = f"<small>{code}</small></body></html>".encode()
                if fault == mode + " receipt":
                    html = b'<div role="status">Saved</div>' + html
                if fault == mode + " success":
                    status = 200
            else:
                status, html = response(plan.name, action)
            if mode in ("claim", "allocate"):
                raw = plan.paid if mode == "claim" else plan.final
                if fault == "in place":
                    data[target] = raw
                else:
                    write(target, raw)
            if fault == mode + " rewrite" or (fault == "stale spend rewrite" and n == 104):
                write(target, data[target])
            if fault == "sibling" and i == 1 and mode == "claim":
                first = root.with_name("character-Hero_01.save")
                write(first, data[first])
            if fault == "prior balance" and mode == "claim":
                data[target] = restart.update(data[target], {23: 105})
            if fault == "wrong stat" and mode == "allocate":
                data[target] = data[target].replace(b"PR11 0 108 ", b"PR11 108 0 ")
            if fault == "leak" and i == 1 and mode == "claim":
                html = html.replace(b"Home", b"Hero_01")
            if fault == mode + " drift":
                html = html.replace(b"Home", b"Changed")
            clock += 0 if fault == "zero" and mode == "allocate" else n+1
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
        self.assertEqual((calls, launches), (106, 2))
        self.assertEqual(visits.hexdigest(), self.summary["visits_sha256"])
        rows = [dict(cycle=i, **dict(zip(MODES, range(5*i-2, 5*i+3)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_achievements_ns=6,
                                     elapsed_ns=5+sum(range(1, 103))+102*21, peak_kib=1234,
                                     responses_sha256=bodies.hexdigest(), samples_ns=rows))
        return group

    def test_request_faults(self):
        for fault, label in [
            ("unfunded success", "INSUFFICIENT_ATTRIBUTE_POINTS"), ("unfunded rewrite", "rewrote"),
            ("stale success", "STALE_FORM"), ("stale rewrite", "rewrote"), ("stale spend rewrite", "rewrote"),
            ("stale receipt", "no receipt"),
            ("duplicate success", "ALREADY_CLAIMED"), ("duplicate rewrite", "rewrote"),
            ("sibling", "rewrote"), ("in place", "save replaced"), ("prior balance", "field"),
            ("wrong stat", "field"), ("leak", "claim response"), ("cold drift", "cold replay"),
            ("reload drift", "character replay"), ("restart drift", "restart replay"),
            ("restart rewrite", "rewrote"), ("zero", "positive"),
        ]:
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, label):
                self.simulate(fault)

    def test_recording(self):
        group = self.simulate()
        groups = [dict(deepcopy(group), process=i) for i in range(1, 9)]
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups) as run):
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        samples, identity = check.validate(result)
        self.assertEqual(identity, ("a"*64, group["responses_sha256"]))
        self.assertEqual({k: len(v) for k, v in samples.items()},
                         dict.fromkeys(MODES, 128) | dict.fromkeys(bench.METRICS, 8))
        for key, value in (("warmups", 3), ("processes", groups[:-1])):
            with patch.dict(result, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        row = groups[-1]["samples_ns"][0]
        for key, value in (("cycle", 4), ("claim", True), ("allocate", 0), ("reload", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            check.validate(result)
        for key, value in (("process", 7), ("ready_ns", 6), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("counts", dict(group["counts"], points_claimed=80)),
                           ("counts", dict(group["counts"], restarts=0)), ("final_earned", 3),
                           ("final_attributes", 3), ("final_stats", [108, 0, 0, 0, 0, 0]), ("final_rev", 20004),
                           ("samples_ns", group["samples_ns"][1:]), ("visits_sha256", "d"*64),
                           ("save_sha256", "d"*64), ("saves_sha256", "d"*64), ("responses_sha256", "d"*64)):
            with self.subTest(key=key), patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        with (patch.object(bench, "checked_binary", side_effect=["a"*64, "b"*64]),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable")):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "b"*64
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories")):
            bench.measure(None, None)

    def test_repeat(self):
        group = self.simulate()
        first = dict(binary_sha256="a"*64, warmups=4, processes=[dict(group, process=i) for i in range(1, 9)])
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            check.table(first, repeat)
        repeat["processes"][0]["samples_ns"][0]["claim"] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2+len(MODES)+len(bench.METRICS))
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)
        for process in repeat["processes"]:
            process["responses_sha256"] = "d"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
