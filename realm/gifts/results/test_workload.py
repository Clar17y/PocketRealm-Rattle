"""Test the PR6 gift workload with synthetic saves, HTTP bodies and a deterministic clock."""
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.gifts.results import check
import gift_restart as restart
import gifts_bench as bench
import hunt_bench


NOW = 1700000000000
ITEM = 1000001720
TITLE = "Ratcatcher's Gloves"
MODES = ("overview", "detail", "claim", "inspect", "equip", "reload")
METRICS = ("ready_ns", "first_gifts_ns", "elapsed_ns", "peak_kib")
CLAIM, EQUIP = "/play/achievement-claim", "/play/equip"
DETAIL = "/achievements/detail/54"


def projections():
    # Only the hunter views consumed before the two gift campaigns branch.
    owned = [0, 1, 2, 3, 52, 53, 54]
    earned = dict(owned=owned, fresh=[], balance=99, unclaimed=3)
    spent = dict(earned, balance=0, stats=[107, 0, 0, 0, 0, 0])
    views = dict(tracking=dict(owned=[], fresh=[], balance=99), victory=dict(earned, fresh=owned),
                 rested=earned, two=dict(earned, claim=3, balance=101, unclaimed=2),
                 three=dict(earned, claim=2, balance=102, unclaimed=1),
                 vitality=dict(spent, spend=[0, 102]), later=spent)
    return dict(views=views, rewards={2: [1, 0, 0], 3: [2, 0, 0]}, departure=129)


def response(name, mode):
    base = "/c/" + name
    rev = (10004, 10004, 10005, 10005, 10006, 10006)[MODES.index(mode)]
    html = (f'<a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">Characters</a><span>Save {rev}</span>'
            '<small>Turns · Free</small><strong>64,800 <span>/ 64,800</span></strong>')

    def form(path, field, value, button):
        return (f'<form method="post" action="{base}{path}">'
                f'<input type="hidden" name="player" value="{name}">'
                f'<input type="hidden" name="rev" value="{rev}"><input type="hidden" name="terms" value="0-0-0">'
                f'<input type="hidden" name="{field}" value="{value}"><button>{button}</button></form>')

    notice = ""
    if mode in ("overview", "detail", "claim"):
        pending = mode != "claim"
        status = "Unclaimed" if pending else "Claimed"
        html += (f'<h1>Achievements</h1><b>7 / 155 unlocked</b><span>{1+pending} unclaimed</span>'
                 f'<a href="{base}/achievements">Families</a> · All tiers'
                 f'<article><a href="{base}{DETAIL}"><h3>Vermin&#39;s Bane</h3></a>'
                 f'<strong>Unlocked</strong><b>5,000 / 5,000</b><b>Legendary gear · {TITLE}</b> · {status}')
        if pending:
            html += form(CLAIM, "achievement", 54, "Claim gear")
        else:
            notice = (f'Reward claimed · Legendary {TITLE} #{ITEM} '
                      f'<a href="{base}/equipment">View equipment</a>')
        html += "</article>"
    else:
        worn = mode != "inspect"
        html += (f'<h1>Equipment</h1>Attack combines Melee 1 + Strength 0 + gear {5 if worn else 0}.'
                 f'<b>{24 if worn else 25} / 24 slots used</b>')
        control = (form("/play/unequip", "slot", 107, f"Remove #{ITEM}") if worn else
                   form(EQUIP, "item", ITEM, f"Equip #{ITEM}"))
        card = (f'<article class="piece" id="gear-{ITEM}"><small>Gloves · Legendary</small>'
                f'<h3>{TITLE} #{ITEM}</h3>Durability <b>200.00 / 200</b>'
                f'<span>+5 attack</span><span>+3 dodge</span>{control}</article>')
        backpack = '<h2 id="backpack">Backpack</h2>'
        html += card + backpack if worn else backpack + card
        if mode == "equip":
            notice = f"Saved · Equipped Legendary {TITLE} #{ITEM}"
    if notice:
        html += f'<div class="notice" role="status">{notice}</div>'
    return 200, (html + "</body></html>").encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline workload")))
        cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_restart_forecasts(self):
        # Projected from seed 3794463101 with +5 attack and +3 dodge, no service or native game.
        tape = [(122, 8), (122, 8), (119, 8), (117, 8), (113, 8), (113, 5),
                (111, 5), (108, 3), (107, 3), (105, 3), (102, 2), (102, 0)]
        rounds = [(i, hp, enemy) for i, (hp, enemy) in enumerate(tape, 1)]
        health = [125, *(hp for hp, _ in tape)]
        hits = sum(a > b for a, b in zip(health, health[1:]))
        fight = dict(initiative=2665061560, rounds=rounds, drops=[0, 0], word=4027121673, taken=hits)
        plan = dict(name=TITLE, slot=7, capacity=24, gifts=[[54+3*i, 144+i] for i in range(19)],
                    current=20000-3*hits, fight=fight)
        with (patch.object(restart.reward, "reference", return_value=projections()),
              patch.object(restart, "reference", return_value=plan) as reference):
            result = restart.run(None)
        reference.assert_called_once_with(None, 3794463101)
        self.assertEqual(result, dict(check.EXPECTED["gift_restart"], http=False))

    def test_paid_full_bag(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES), (8, 4, 20))
        self.assertEqual((tuple(bench.MODES), tuple(bench.METRICS)), (MODES, METRICS))
        self.assertEqual(self.root, bench.named.ROOT)
        self.assertEqual(list(self.cycles), [f"Rowan_{i:02d}" for i in range(1, 21)])
        history = sha256(self.root)
        for name, plan in self.cycles.items():
            self.assertEqual(tuple(plan), MODES)
            for before, after in (("overview", "detail"), ("claim", "inspect"), ("equip", "reload")):
                self.assertEqual(plan[before].raw, plan[after].raw)
            start = restart.fields(plan["overview"].raw)
            self.assertEqual((start[0], start[1], start[20], start[22:24]), (10004, 64800, 12345, [1000001, 106]))
            self.assertEqual(start[249:255], [0, 0, 0, 0, 4, 24])
            self.assertEqual(start[255:], [0]*23)
            for i, mode in enumerate(("overview", "claim", "equip")):
                raw = plan[mode].raw
                history.update(raw)
                paid = f"PR25 1 3 10004 {NOW+1000} "
                issue = f"PR26 1 54 2 10005 {NOW+1001} 0 0 " if i else ""
                claimed = {3, 54} if i else {3}
                at = NOW+1001 if i else NOW+1000
                book = f"PR24 {NOW} {at} 10001 {len(claimed)} 155 0 0 0 0 0 50 0 1 0 6 7 "
                book += "".join(f"{a} {NOW} {int(a in claimed)} " for a in (0, 1, 2, 3, 52, 53, 54))
                self.assertTrue(raw.startswith((issue + paid + book + f"PR14 {name} ").encode()))
                rack = "PR12 " + ("3 2 " if i else "2 1 ") + "1000000676 4000 40 1 "
                if i:
                    rack += f"{ITEM} 20000 200 {int(i == 2)} "
                self.assertIn((rack + "0 PR6 ").encode(), raw)
                self.assertEqual(restart.fields(raw), [10004+i, *start[1:]])
        self.assertEqual(history.hexdigest(), "275af73a1aad5982e76bcff2deb18e25b40ccc2ad2abe095120a6e921a0b6980")
        self.assertEqual(self.summary, dict(
            counts=dict(characters=20, claims=20, equips=20, restarts=1, stale=2, duplicate=1, locked=1, requests=126),
            clock=NOW+1001, award=54, final_rev=10006, final_turns=64800, final_seed=12345, final_points=106,
            final_item=ITEM, final_slot=7, final_slots=24, durability_hundredths=20000,
            save_sha256=sha256(self.cycles["Rowan_20"]["reload"].raw).hexdigest(), saves_sha256=history.hexdigest(),
            visits_sha256="97ae2583dad63e40f426e35bd87e7117a3ed6db5837013c9ec79034333f81f8a"))

    def test_rendered_evidence(self):
        name = "Rowan_01"
        plan = self.cycles[name]
        for mode in MODES:
            bench.verify(response(name, mode), name, mode, plan)
        for mode, old, new in [
            ("overview", 'value="Rowan_01"', 'value="Rowan_02"'),
            ("overview", "/detail/54", "/detail/57"), ("overview", "5,000 /", "4,999 /"),
            ("detail", 'value="54"', 'value="57"'), ("detail", "<button>", "<button disabled>"),
            ("detail", "Claim gear", "Claim points"), ("detail", 'value="10004"', 'value="10003"'),
            ("claim", "1 unclaimed", "2 unclaimed"), ("claim", "#1000001720", "#10000017200"),
            ("claim", "View equipment", "View storage"), ("inspect", "25 / 24", "24 / 24"),
            ("inspect", "200.00", "199.73"), ("inspect", "Legendary", "Rare"),
            ("inspect", 'value="1000001720"', 'value="1000001725"'),
            ("inspect", "+3 dodge", "+4 dodge"), ("equip", "gear 5.", "gear 0."),
            ("equip", 'value="107"', 'value="108"'), ("equip", "Equipped", "Stored"),
            ("reload", "24 / 24", "25 / 24"), ("reload", "Save 10006", "Save 10005"),
            ("reload", "</body>", '<div role="status">Saved</div></body>'), ("reload", "</html>", ""),
        ]:
            with self.subTest(mode=mode, old=old):
                status, body = response(name, mode)
                self.assertIn(old.encode(), body)
                with self.assertRaises(AssertionError):
                    bench.verify((status, body.replace(old.encode(), new.encode())), name, mode, plan)

    def simulate(self, fault=""):
        root = Path("private/realm.save")
        data, versions = {root: self.root}, {root: 1}
        bodies = sha256()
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
            self.assertEqual((binary, assets, directory, at), ("game", "assets", root.parent, NOW+1001))
            launches += 1
            clock += 5
            yield launches, SimpleNamespace(pid=123)

        # The second process must read the last equipped character and refuse all four submissions.
        extra = {0: ("cold", "overview"), 121: ("restart", "reload"), 122: ("stale claim", "claim"),
                 123: ("stale equip", "equip"), 124: ("duplicate", "claim"), 125: ("locked", "claim")}
        errors = {"stale claim": (409, "STALE_FORM"), "stale equip": (409, "STALE_FORM"),
                  "duplicate": (400, "ALREADY_CLAIMED"), "locked": (400, "NOT_UNLOCKED")}

        def send(port, path, fields=None):
            nonlocal calls, clock
            n = calls
            calls += 1
            self.assertEqual(port, 1 if n <= 120 else 2)
            i, j = divmod(max(0, n-1), 6)
            name = f"Rowan_{min(i+1, 20):02d}"
            mode, action = extra.get(n, (MODES[j], MODES[j]))
            suffix = {"overview": "/achievements", "detail": DETAIL, "claim": CLAIM, "equip": EQUIP}
            self.assertEqual(path, "/c/" + name + suffix.get(action, "/equipment"))
            expected = None
            if action == "claim":
                rev = 10006 if mode in ("duplicate", "locked") else 10004
                expected = dict(player=name, rev=rev, achievement=57 if mode == "locked" else 54)
            if action == "equip":
                expected = dict(player=name, rev=10005, item=ITEM)
            self.assertEqual(fields, expected)
            target = root.with_name(f"character-{name}.save")
            if mode in errors:
                status, code = errors[mode]
                body = f"<small>{code}</small></body></html>".encode()
                if fault == mode + " receipt":
                    body = b'<div role="status">Saved</div>' + body
                if fault == mode + " success":
                    status = 200
            else:
                status, body = response(name, action)
            if mode in ("claim", "equip"):
                raw = self.cycles[name][mode].raw
                if fault == "in place":
                    data[target] = raw
                else:
                    write(target, raw)
            if fault == mode + " rewrite":
                write(target, data[target])
            if fault == "sibling" and mode == "equip" and i == 1:
                other = root.with_name("character-Rowan_01.save")
                write(other, data[other])
            if fault == "root" and mode == "claim":
                write(root, self.root)
            if fault == "leak" and mode == "claim" and i == 1:
                body = body.replace(b"Home", b"Rowan_01")
            if fault == mode + " drift":
                body = body.replace(b"Home", b"Changed")
            if mode == "claim" and fault == "lost payment":
                data[target] = data[target].replace(b"PR25 1 3 ", b"PR25 1 2 ")
            if mode == "claim" and fault == "capacity":
                data[target] = restart.update(data[target], {254: 23})
            if mode == "equip" and fault == "other gift":
                data[target] = data[target].replace(b"1000001720 ", b"1000001725 ")
            if mode == "equip" and fault == "broken":
                data[target] = data[target].replace(b"20000 200 1 ", b"0 200 1 ")
            clock += 0 if fault == "zero" and mode == "equip" else n+1
            bodies.update(body)
            return status, body

        with (patch.object(bench, "fixture", return_value=nullcontext(root)),
              patch.object(Path, "write_bytes", write), patch.object(Path, "stat", stat),
              patch.object(Path, "read_bytes", lambda p: data[p]), patch.object(Path, "iterdir", lambda p: iter(data)),
              patch.object(Path, "read_text", return_value="VmHWM: 1234 kB"),
              patch.object(bench, "instance", instance), patch.object(bench, "request", send),
              patch.object(hunt_bench, "request", send), patch.object(bench, "perf_counter_ns", lambda: clock),
              patch.object(hunt_bench, "perf_counter_ns", lambda: clock)):
            group = bench.group("game", "assets", 1, self.root, self.cycles, self.summary)
        self.assertEqual((calls, launches), (126, 2))
        rows = [dict(cycle=i, **dict(zip(MODES, range(6*i-4, 6*i+2)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_gifts_ns=6,
                                     elapsed_ns=5+sum(range(1, 122))+121*21, peak_kib=1234,
                                     responses_sha256=bodies.hexdigest(), samples_ns=rows))
        return group

    def test_request_faults(self):
        for fault, label in [
            ("cold drift", "cold replay"), ("reload drift", "equipment replay"), ("restart drift", "restart replay"),
            ("inspect rewrite", "rewrote"), ("restart rewrite", "rewrote"), ("stale claim rewrite", "rewrote"),
            ("stale equip rewrite", "rewrote"), ("duplicate rewrite", "rewrote"), ("locked rewrite", "rewrote"),
            ("stale equip success", "STALE_FORM"), ("duplicate success", "ALREADY_CLAIMED"),
            ("locked success", "NOT_UNLOCKED"), ("stale claim receipt", "no false receipt"),
            ("root", "rewrote"), ("sibling", "rewrote"), ("leak", "claim response"), ("in place", "save replaced"),
            ("lost payment", "field"), ("capacity", "field"), ("other gift", "field"), ("broken", "field"),
            ("zero", "positive request time"),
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
        self.assertEqual({k: len(v) for k, v in samples.items()}, dict.fromkeys(MODES, 128) | dict.fromkeys(METRICS, 8))
        for key, value in (("warmups", 3), ("processes", groups[:-1]), ("binary_sha256", "bad")):
            with patch.dict(result, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        row = groups[-1]["samples_ns"][0]
        for key, value in (("cycle", 4), ("claim", True), ("equip", 0), ("reload", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            check.validate(result)
        for key in group["counts"]:
            with self.subTest(count=key), patch.dict(groups[-1]["counts"], {key: 0}), self.assertRaises(ValueError):
                check.validate(result)
        for key, value in (("process", 7), ("ready_ns", 6), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("award", 57), ("final_item", ITEM+5), ("final_slot", 8), ("final_slots", 25),
                           ("final_points", 104), ("final_rev", 10005), ("durability_hundredths", 19973),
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
        self.assertEqual(len(lines), 2+len(MODES)+len(METRICS))
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)
        for process in repeat["processes"]:
            process["responses_sha256"] = "d"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
