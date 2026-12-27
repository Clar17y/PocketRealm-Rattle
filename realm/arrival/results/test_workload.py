"""Offline PR14, named form, isolated save and timing corruption checks."""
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
import arrival_bench as bench
import hunt_bench
from realm.results import recorded


NOW = 1_700_000_000_000
STATS = ("Vitality", "Strength", "Dexterity", "Intelligence", "Luck", "Evasion")
MODES = ("create", "character", "allocate", "replay")
METRICS = ("ready_ns", "first_characters_ns", "elapsed_ns", "peak_kib")


def directory(names):
    page = ('<h1>Characters</h1><form method="post" action="/play/create"><input name="name" required><input type="checkbox" name="tracking" value="1" checked>'
            '</form><a href="/">Existing adventurer</a>')
    return (page + "".join(f'<a href="/c/{n}/"><img alt="" src="/wayfinder_buckler.webp">{n}</a>'
                           for n in names)).encode()


def body(plan, mode):
    """Fragments from the named home and character pages."""
    path = "/c/" + plan.name
    paid = mode in ("allocate", "replay")
    page = (f'Playing as <a href="{path}/character">{plan.name}</a><span>Save {2 if paid else 1}</span>'
            '<small>Turns · Free</small><strong>64,800 <span>/ 64,800</span></strong>'
            '<b>100 <span>/ 104</span></b><b>100 <span>/ 103</span></b><b>50 <span>/ 53</span></b>'
            f'<a href="{path}/equipment#gear-1000000676">Wayfinder Buckler</a><br>Equipped')
    if mode == "create":
        return (page + f'<h1>Forest Edge</h1><a href="{path}/character">Character · Level 1 · 5 unspent ›</a>').encode()
    if mode == "allocate":
        page += (f'<div class="notice" role="status">Saved · +5 {STATS[plan.attribute]} · '
                 'New total 5 · 0 unspent</div>')
    page += (f'<h1>Character</h1><b>0 character XP · {0 if paid else 5} attribute points unspent</b>'
             '<b>100 / 104 HP</b> · 100 base + 0 from Vitality + 4 from gear')
    for i, name in enumerate(STATS):
        page += f'<h3>{name}</h3><strong>{5 if paid and i == plan.attribute else 0}</strong>'
        if not paid:
            page += (f'<form method="post" action="{path}/play/allocate">\n'
                     f'<input type="hidden" name="player" value="{plan.name}">'
                     f'<input type="hidden" name="rev" value="1"><input type="hidden" name="terms" value="0-0-0">'
                     f'<input type="hidden" name="attribute" value="{i}">\n'
                     f'<label>Points to spend on {name}<select name="points" required>')
            for n in range(1, 6):
                page += f'<option value="{n}">{n} point{"s" if n > 1 else ""} → {n} {name}</option>'
            page += "</select></label></form>"
    return page.encode()


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.cycles, cls.summary = bench.schedule()

    def test_schedule(self):
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(self.cycles)), (8, 4, 20, 20))
        skill = [0, 0, NOW, 0]
        history = sha256(self.root)
        self.assertEqual(history.hexdigest(), "98a0339e21a14bd126aaffa51b342bfe2c4af34ec7f8ecb4cb159aa02e598a0b")
        for i, plan in enumerate(self.cycles):
            name, attr = f"Rowan_{i+1:02}", i % 5 + 1
            self.assertEqual((plan.name, plan.attribute), (name, attr))
            self.assertEqual(list(plan.form.items()), [("player", name), ("rev", 1), ("attribute", attr), ("points", 5)])
            head = ["PR14", name, NOW, 0, "PR13", *skill, *skill, 0, 0, "PR12", 2, 1, 1000000676, 4000, 40, 1, 0]
            stats = [0]*6
            stats[attr] = 5
            for rev, raw in enumerate((plan.created, plan.allocated), 1):
                profile = [] if rev == 1 else ["PR11", *stats, 0]
                hero = [rev, 86400, 0, NOW, 0, 100, NOW, 100, NOW, 50, NOW, *([0]*6)]
                field = [1, 0, NOW, 12345, 0, 0, 5 if rev == 1 else 0, 6, 0, 6, 0, 0, 0] + skill*3 + [0]*6
                shop = [0]*7 + skill*2
                hunt = skill + [0]*(5 + 11*15 + 12)
                site = [0, 0, 4, *([0]*20), 0, 1, 3, NOW, 0, 0, 1, 1, 0, 0, 1, 0]
                words = [*head, *profile, "PR5", *hero, *field, *shop, *hunt, *site]
                self.assertEqual(raw, (" ".join(map(str, words)) + "\n").encode("ascii"))
                history.update(raw)
        self.assertEqual(self.summary, dict(
            counts=dict(creations=20, allocations=20, reads=40, spent=100), final_characters=20,
            final_rev=2, final_turns=86400, final_attributes=0, final_stats=[0, 0, 0, 0, 0, 5],
            save_sha256=sha256(raw).hexdigest(), saves_sha256=history.hexdigest()))
        with patch.object(bench, "LIMIT", len(plan.created)), self.assertRaisesRegex(AssertionError, "input limit"):
            bench.schedule()

    def test_pages(self):
        plan = self.cycles[0]
        for mode, markers in (
            ("create", (">Rowan_01</a>", "Save 1", "Forest Edge", "5 unspent", "Equipped", "/ 104", "64,800")),
            ("character", ("5 attribute points", "100 / 104", "0 from Vitality", 'player" value="Rowan_01',
                           'action="/c/Rowan_01', 'rev" value="1', 'terms" value="0-0-0', 'attribute" value="1', "5 points → 5 Strength")),
            ("allocate", ("Save 2", "New total 5", "0 attribute points", "Strength</h3><strong>5", "+5 Strength")),
        ):
            page = body(plan, mode)
            for marker in markers:
                with self.subTest(marker=marker), self.assertRaises(AssertionError):
                    bench.verify_page((200, page.replace(marker.encode(), b"?", 1)), plan, mode)
        duplicate = b'<input type="hidden" name="player" value="Rowan_01"></form>'
        with self.assertRaisesRegex(AssertionError, "allocation fields"):
            bench.verify_page((200, body(plan, "character").replace(b"</form>", duplicate, 1)), plan, "character")

    def simulate(self, fault=None):
        save = Path("private/realm.save")
        files = {save: self.root}
        stamps = {save: 0}
        clock = calls = 0
        history = sha256(directory([]))
        probes = [("/characters", None, 200, directory([])),
                  ("/play/create", dict(name="Rowan_20"), 409, b"<small>NAME_TAKEN</small>"),
                  ("/c/Rowan_20/play/allocate", self.cycles[-1].form, 409, b"<small>STALE_FORM</small>"),
                  ("/characters", None, 200, directory([p.name for p in self.cycles]))]

        def launch(binary, assets, folder, now):
            nonlocal clock
            self.assertEqual((binary, assets, folder, now), ("binary", "assets", save.parent, NOW))
            clock = 0 if fault == "ready" else 5
            return nullcontext((42, SimpleNamespace(pid=7)))

        def probe(port, path, form=None):
            nonlocal clock
            route, fields, status, page = probes.pop(0)
            self.assertEqual((port, path, form), (42, route, fields))
            self.assertEqual(calls, 0 if len(probes) == 3 else 80)
            clock += 10
            if fault == "stale" and len(probes) == 1:
                stamps[save] += 1
            if fault == "duplicate" and len(probes) == 2:
                status = 200
            if fault == "listing" and not probes:
                page = directory([])
            return status, page

        def request(port, path, form):
            nonlocal clock, calls
            i, j = divmod(calls, 4)
            plan, mode = self.cycles[i], MODES[j]
            base = "/c/" + plan.name
            route = ("/play/create", base + "/character", base + "/play/allocate", base + "/character")[j]
            controls = (dict(name=plan.name), None, plan.form, None)[j]
            self.assertEqual((port, path, form), (42, route, controls))
            calls += 1
            if fault != mode:
                clock += calls
            target = save.with_name(f"character-{plan.name}.save")
            page = body(plan, mode)
            if j in (0, 2) and fault != "missing":
                files[target] = plan.created if j == 0 else plan.allocated
                stamps[target] = calls
                if fault == "bad " + mode:
                    files[target] += b" "
            if fault == "root":
                files[save] += b" "
            if fault == "other" and i == 1:
                stamps[save.with_name("character-Rowan_01.save")] += 1
            if fault == "rewrite" and j == 1:
                stamps[target] += 1
            if fault == "mutate" and j == 3:
                files[target] = plan.created
            if fault == "refresh" and j == 3:
                page += b" "
            history.update(page)
            return (500 if fault == "failed" and j == 1 else 200), page

        def stat(path):
            links = 2 if fault == "linked" and path != save else 1
            return SimpleNamespace(st_ino=stamps[path], st_mtime_ns=1, st_mode=S_IFREG, st_nlink=links)

        def tick():
            return clock + int(calls == 80 and fault != "elapsed")

        status = "VmHWM: 0 kB" if fault == "peak" else "VmHWM:\t123 kB\n"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(bench, "instance", launch), patch.object(bench, "request", probe), \
                patch.object(bench, "perf_counter_ns", tick), patch.object(hunt_bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "request", request), \
                patch.object(Path, "stat", stat), patch.object(Path, "lstat", stat), \
                patch.object(Path, "glob", lambda p, pattern: [f for f in files if f.match(pattern)]), \
                patch.object(Path, "read_bytes", lambda p: files[p]), patch.object(Path, "read_text", return_value=status):
            group = bench.group("binary", "assets", 1, self.root, self.cycles, self.summary)
            fixture.assert_called_once_with(self.root)
        self.assertEqual((calls, probes), (80, []))
        rows = [dict(cycle=i, **dict(zip(MODES, range(4*i-3, 4*i+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(self.summary, process=1, ready_ns=5, first_characters_ns=15, peak_kib=123,
                                     elapsed_ns=16+sum(range(1, 81)), samples_ns=rows, responses_sha256=history.hexdigest()))
        return group

    def test_corruption(self):
        faults = dict(ready="startup order", root="save bytes", other="rewrote", rewrite="rewrote", mutate="field",
                      missing="campaign files", refresh="character replay", failed="success", duplicate="NAME_TAKEN",
                      stale="rewrote", listing="directory links", elapsed="elapsed time", linked="private regular",
                      **{"bad create": "save bytes", "bad allocate": "save bytes"},
                      **dict.fromkeys(MODES, "positive request"))
        for fault, reason in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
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
        args = (result, bench, MODES, METRICS, "first_characters_ns")
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[k]) for k in MODES], [128]*4)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("create", True), ("character", 0), ("allocate", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        with patch.dict(groups[0]["counts"], allocations=0), self.assertRaises(ValueError):
            recorded.validate(*args)
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
