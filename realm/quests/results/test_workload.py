"""Offline earned-claim projection, simulated HTTP and recorded timing checks."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import arrival_restart
import hunt_bench
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    import quests_bench as bench
from realm.results import recorded


MODES = ("board", "open", "route", "out", "progress", "back", "ready", "claim", "reload")
METRICS = ("ready_ns", "first_quests_ns", "elapsed_ns", "peak_kib")
NAMES = [f"Rowan_{n:02d}" for n in (1, 2, 5, 6, 7, 8, 13, 15, 16, 18,
                                     19, 20, 21, 22, 24, 25, 27, 30, 33, 34)]


def render(name, v):
    """Small scoped pages driven by the serialized record, independent of the board object."""
    base = "/c/" + name
    rev = int(v.raw.split(b" PR5 ")[1].split()[0])

    def form(action, **extra):
        fields = "".join(f'<input type="hidden" name="{k}" value="{x}">'
                         for k, x in dict(player=name, rev=rev, terms="0-0-0", **extra).items())
        return f'<form method="post" action="{base}/play/{action}">{fields}<button>Go</button></form>'

    html = (f'<a href="{base}/">Home</a><a href="{base}/character">{name}</a>'
            f'<a href="/characters">All</a><span>Save {rev}</span>'
            '<small>Turns · Free</small><strong>64,800 <span>/ 64,800</span></strong>')
    if v.mode in ("route", "out", "back"):
        location = dict(route="World map", out="Millbrook", back="Forest Edge")[v.mode]
        html += f'<h1>{location}</h1><a href="{base}/quests">Board</a>'
        html += form("travel", destination=int(v.mode == "out"))
        receipt = f"Arrived at {location} · Free travel"
    elif rev == 1:
        html += "<b>Quest tokens · 0 available</b><p>0 earned · 0 spent in total</p>" + form("quest-open")
    else:
        fields = v.raw.split()
        tokens = int(fields[5])
        html += f"<b>Quest tokens · {tokens} available</b><p>{tokens} earned · 0 spent in total</p><p>{int(rev == 5)} / 3 daily rewards collected</p>"
        receipt = "Quest board opened" if rev == 2 else f"Quest reward collected · +{tokens} tokens"
        for i in range(14, 54, 10):
            key, kind, _, target, progress, reward, _, _, done, claimed = map(int, fields[i:i+10])
            status = "Collected" if claimed else "Completed" if done else "Active"
            html += (f'<article><h3 id="quest-{key}">{bench.TERMS[kind][0]}</h3><b>{reward} tokens</b>'
                     f'<strong>{status}</strong><span>{progress} / {target:,}</span>'
                     f'<progress value="{progress}" max="{target}"></progress>')
            if kind == 4 and not done:
                html += f'<a href="{base}/map">Choose a route</a>'
            if not claimed:
                html += form("quest-claim", quest=key) if done else form("quest-reroll", quest=key, day=19675)
            html += "</article>"
    if v.form:
        html += f'<div class="notice" role="status">Saved · {receipt}</div>'
    return ("<html><body>" + html + "</body></html>").encode()


class Workload(unittest.TestCase):
    def test_projection(self):
        with patch("subprocess.Popen", side_effect=AssertionError("external dependency")), \
                patch.object(bench, "instance", side_effect=AssertionError("live instance")):
            root, cycles, result = bench.schedule()
            self.assertEqual(bench.schedule(), (root, cycles, result))
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES), (8, 4, 20))
        self.assertEqual((tuple(bench.MODES), tuple(bench.METRICS), bench.FIRST), (MODES, METRICS, METRICS[1]))
        self.assertEqual(list(cycles), NAMES)
        self.assertEqual(root, arrival_restart.ROOT)
        replies = sha256()
        for name, cycle in cycles.items():
            arrival_restart.initial(cycle[0].raw, name)
            self.assertEqual([v.mode for v in cycle], list(MODES))
            self.assertEqual([v.rev for v in cycle], [1, 2, 2, 3, 3, 4, 4, 5, 5])
            replies.update((name+"\n").encode())
            for post, read in zip(cycle[1::2], cycle[2::2]):
                self.assertEqual(post.raw, read.raw)
                fields = post.raw.split(b" ", 54)
                self.assertEqual(fields[:3], [b"PR22", b"0", b"2" if post.rev == 5 else b"1"])
                replies.update(b"OK\t"+b"\t".join(fields[3:54])+b"\n")
                body = cycle[0].raw.replace(b" PR5 1 ", f" PR5 {post.rev} ".encode())
                if post.rev == 3:
                    body = body.replace(b" 1 0 1700000000000 12345 ", b" 0 1 1700000000000 12345 ")
                self.assertEqual(fields[54], body)
        # quest-reference.mjs at 49b2bb4, ASCII name + LF, then each original
        # OPEN, PROGRESS(4,1,0) twice and CLAIM reply + LF, refreshing before each action.
        self.assertEqual(replies.hexdigest(), "ebfb47caf2f6958d710f5774b8a7c18085af7c01ab7b92bda5f3156dc7ffb048")
        self.assertEqual(result, dict(clock=1700000000000, final_rev=5, final_turns=86400, final_seed=12345,
            counts=dict(characters=20, openings=20, trips=40, claims=20, tokens=68, spent=0,
                        stale=2, refused=4, restarts=1, reopened=20),
            save_sha256="a775859831870b6cba855c683e51f72937ddf9d2fb498f621ec5bdbc5b8aaab0",
            saves_sha256="5d9a3aa36e6166c29833fb2351e82d9257a8232f495ac0bc31acf706271362f3",
            visits_sha256="d3e4c7957181738e75df231ca89d16a220401e089b8b9a054d51572542e95ac5"))

    def simulate(self, fault=None):
        with patch.object(bench, "CYCLES", 2 if fault else 20):
            root, cycles, result = bench.schedule()
        calls = [(n, v) for n, cycle in cycles.items() for v in cycle]
        calls.insert(0, calls[0])
        last = next(reversed(cycles))
        prefix = f"/c/{last}/play/quest-"
        current = dict(player=last, rev=5, quest=2 if fault else 3)
        refused = [
            (prefix+"open", dict(player=last, rev=1), 409, "STALE_FORM"),
            (prefix+"claim", dict(current, rev=4), 409, "STALE_FORM"),
            (prefix+"claim", current, 400, "QUEST_NOT_CLAIMABLE"),
            (prefix+"claim", dict(current, quest=5), 400, "QUEST_NOT_CLAIMABLE"),
            (prefix+"bonus", dict(current, quest=5), 400, "QUEST_NOT_ACTIVE"),
            (prefix+"claim", dict(current, player=NAMES[0]), 400, "WRONG_CHARACTER"),
        ]
        reads = list(cycles)
        clock = starts = measured = 0
        digest = sha256()

        @contextmanager
        def instance(binary, assets, directory, epoch):
            nonlocal starts, clock, folder
            self.assertEqual((binary, assets, epoch), ("game", "assets", 1700000000000))
            starts += 1
            if starts == 1:
                folder = directory
                clock = 5
            else:
                self.assertEqual((directory, calls), (folder, []))
            yield starts, SimpleNamespace(pid=123)

        folder = None

        def send(port, path, form=None):
            nonlocal clock, measured
            status = 200
            if port == 2 and refused:
                url, body, status, code = refused.pop(0)
                html = f'<html><body><a href="/c/{last}/">Home</a><small>{code}</small></body></html>'.encode()
                if fault == "denial":
                    html = html.replace(b"STALE_FORM", b"QUEST_NOT_ACTIVE")
                if fault == "denial write":
                    (folder/"realm.save").write_bytes(b"changed")
            else:
                if port == 1:
                    name, v = calls.pop(0)
                else:
                    name = reads.pop(0)
                    v = cycles[name][-1]
                url, body = v.path, v.form
                html = render(name, v)
                target = folder/f"character-{name}.save"
                if v.form:
                    raw = v.raw
                    if fault == "seed":
                        raw = raw.replace(b"276235706", b"276235707")
                    if fault == "award" and v.mode == "claim":
                        raw = raw.replace(b"276235706 3 ", b"276235706 4 ")
                    copy = target if fault == "in place" else target.with_suffix(".tmp")
                    copy.write_bytes(raw)
                    if copy != target:
                        copy.replace(target)
                if fault == "sibling" and name == NAMES[1]:
                    (folder/"character-Rowan_01.save").write_bytes(b"changed")
                if fault == "leak" and name == NAMES[1] and v.mode == "out":
                    html = html.replace(b"Home", b"Rowan_01")
                if fault == "rewrite" and v.mode == "ready":
                    copy = target.with_suffix(".tmp")
                    copy.write_bytes(v.raw)
                    copy.replace(target)
                if fault == "other" and v.mode == "out":
                    (folder/"character-Other.save").write_bytes(b"extra")
                if fault == "restart" and port == 2:
                    html = html.replace(b"Home", b"changed")
                if isinstance(fault, tuple) and v.mode == fault[0]:
                    self.assertIn(fault[1], html)
                    html = html.replace(fault[1], fault[2], 1)
            self.assertEqual((path, urlencode(form or ())), (url, urlencode(body or ())))
            digest.update(html)
            clock += 10
            return status, html

        def sample(*args):
            nonlocal measured
            measured += 1
            return send(*args), measured

        with patch.object(bench, "instance", instance), patch.object(bench, "request", send), \
                patch.object(hunt_bench, "request", side_effect=AssertionError("live timing")), \
                patch.object(bench, "timed", sample), patch.object(bench, "perf_counter_ns", lambda: clock*100), \
                patch.object(Path, "read_text", return_value="VmHWM: 1200 kB"):
            group = bench.group("game", "assets", 1, root, cycles, result)
        self.assertEqual((starts, refused, reads, measured), (2, [], [], 144))
        rows = [dict(cycle=i, **dict(zip(MODES, range((i-5)*9+1, (i-4)*9+1)))) for i in range(5, 21)]
        self.assertEqual(group, dict(result, process=1, ready_ns=500, first_quests_ns=1500, peak_kib=1200,
                                     elapsed_ns=181500, responses_sha256=digest.hexdigest(), samples_ns=rows))
        return group

    def test_corruptions(self):
        failures = {
            "seed": "field 3", "award": "field 4", "rewrite": "rewrote", "other": "campaign files",
            "in place": "save replaced", "sibling": "rewrote|format", "leak": "out response",
            "denial": "refusal code", "denial write": "rewrote|format", "restart": "restart replay",
            ("board", b'player" value="Rowan_01', b'player" value="Rowan_02'): "quest-open",
            ("open", b"quest-1", b"quest-4"): "assignment IDs",
            ("route", b'destination" value="0', b'destination" value="1'): "rendered order",
            ("out", b"Millbrook", b"Forest Edge"): "destination",
            ("progress", b'value="1" max="2"', b'value="0" max="2"'): "visible progress",
            ("back", b"Save 4", b"Save 3"): "revision",
            ("ready", b'quest" value="1', b'quest" value="2'): "ordered controls",
            ("ready", b"/c/Rowan_01/play/quest-claim", b"/play/quest-claim"): "quest-claim",
            ("claim", b"+3 tokens", b"+4 tokens"): "receipt",
            ("reload", b"0 spent in total", b"1 spent in total"): "earned",
            ("claim", b"Collected", b"Active"): "assignment",
            ("reload", b"tokens \xc2\xb7 3", b"tokens \xc2\xb7 0"): "balance",
            ("reload", b"Home", b"Changed"): "claim replay",
            ("reload", b"</html>", b""): "complete page",
        }
        for fault, message in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, message):
                self.simulate(fault)

    def test_recording(self):
        group = self.simulate()
        groups = [deepcopy(dict(group, process=i)) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups) as run:
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))

        def validate(data):
            return recorded.validate(data, bench, MODES, METRICS, bench.FIRST)

        samples, identity = validate(result)
        self.assertEqual(identity, ("b"*64, group["responses_sha256"]))
        self.assertEqual([len(samples[k]) for k in MODES], [128]*9)
        repeat = deepcopy(result)
        repeat["processes"][0]["samples_ns"][0]["claim"] += 1
        lines = recorded.table(result, repeat, validate, bench.MODES, bench.METRICS)
        self.assertEqual(sum("| 128 |" in line for line in lines), 9)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            recorded.table(result, result, validate, bench.MODES, bench.METRICS)
        row = groups[0]["samples_ns"][0]
        for key, value in (("cycle", 4), ("open", True), ("claim", 0), ("back", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                validate(result)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            validate(result)
        for key, value in (("ready_ns", 1500), ("peak_kib", 0), ("elapsed_ns", 1600), ("final_seed", 1),
                           ("saves_sha256", "a"*64), ("visits_sha256", "f"*64), ("responses_sha256", "d"*64),
                           ("samples_ns", []), ("process", 7), ("counts", dict(group["counts"], tokens=69))):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                validate(result)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
