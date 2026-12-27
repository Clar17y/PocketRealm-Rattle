"""Offline party timing, shared record, and scoped response checks."""
from contextlib import contextmanager, nullcontext, redirect_stderr, redirect_stdout
from email.message import Message
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from secrets import token_hex
from struct import pack
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "realm/checks"), str(ROOT)]
import friend_restart as party
import friends_bench as bench
from entrance import Entrance
from realm.results import recorded


MODES = ("search", "send", "incoming", "accept", "list", "remove")
NOW = 1_700_000_000_000
NAMES = ("Alder", "Briar", "Cedar")
SAVE = Path("offline/realm.save")


def graph(rev):
    """Independent wire projection for this alternating sequence only."""
    i, state = divmod(rev, 3)
    raw = b"PRF1\0" + pack("<QQI", NOW, NOW, rev) + b"\x03\x05Alder\x05Briar\x05Cedar"
    if not state:
        return raw + b"\0\0"
    raw += pack("<HIBBBQ", 1, rev-state+1, 1+i%2, 2-i%2, state, NOW)
    return raw + (pack("<Q", NOW) if state == 2 else b"")


def page(owner, mode, rev, key=0):
    """Render just the controls, names and rows observed by the workload."""
    name, base, token = owner.name, owner.base, owner.csrf

    def form(op, target=None):
        path = "/logout" if op == "logout" else "/play/friend-" + op
        fields = [("csrf", token), ("player", name)]
        if op != "logout":
            fields.append(("rev", rev))
        if target is not None:
            fields.append(("target", target))
        controls = "".join(f'<input type="hidden" name="{k}" value="{v}">' for k, v in fields)
        if op == "search":
            controls += '<input type="search" name="query" required>'
        label = "Sign out · " + name if op == "logout" else op
        return f'<form method="post" action="{base}{path}">{controls}<button>{label}</button></form>'

    body = f'<a href="{base}/friends">Friends</a>' + form("logout")
    if mode == "game":
        return body + f"<span>Save {rev}</span>"
    if mode == "stale":
        return body + "<small>STALE_FORM</small>"
    notice = {"send": "Friend request sent", "accept": "Friend request accepted", "remove": "Friend removed"}
    if mode in notice:
        body += f'<p class="notice" role="status">{notice[mode]}</p>'
    body += form("search")
    other = 2 if name == "Alder" else 1
    heading = f"<h3>{NAMES[other-1]} <span>Level 1</span>"
    if mode == "search":
        body += f'<div class="friend-row">{heading}</h3>' + form("send", other) + form("block", other) + "</div>"
    section = {"send": "Outgoing", "incoming": "Incoming", "accept": "Friends", "list": "Friends"}.get(mode)
    for title in ("Friends", "Incoming", "Outgoing", "Blocked"):
        body += f'<a href="#{title}">{title} ({int(title == section)})</a>'
    if section:
        body += f'<section class="panel" id="{section}"><article class="friend-row" id="relation-{key}">{heading}'
        if section == "Friends":
            body += ' <span class="online">Online</span></h3>' + form("remove", key)
        else:
            body += "</h3>" + (form("accept", key) if section == "Incoming" else "") + form("decline", key)
        body += form("block", other) + "</article></section>"
    return body


def reply(body, status=200):
    headers = Message()
    headers["Content-Type"] = "text/html; charset=utf-8"
    return status, headers, body.encode()


class Offline(Entrance):
    """Use real harness clients, cookie parsing, file guards and record checks in memory."""
    save, names = SAVE, NAMES

    def __init__(self, fault):
        self.fault = fault
        self.clock = self.calls = self.launches = 0
        self.files = {}

    def write(self, path, data):
        self.files[path] = (self.files.get(path, (0,))[0]+1, self.clock, data)

    @contextmanager
    def process(self, app, save, args):
        self.launches += 1
        if self.launches == 1:
            party.require(args == ("party", *NAMES), "ordered roster")
            self.write(save, graph(0))
            for name in NAMES:
                self.write(party.member(save, name), party.campaign(name))
        else:
            party.require(args == ("party",) and self.calls == 125, "recovery boundary")
            if self.fault == "restart rewrite":
                self.write(save, graph(62))
        self.scope = f"/w/{token_hex(16)}/"
        self.port = 12000 + self.launches
        self.clients = {}
        lines = [f"http://127.0.0.1:{self.port}/", *self.invite()]
        self.clock += 10
        yield SimpleNamespace(pid=10, stdout=iter(lines))

    def admit(self, name):
        party.require(name == NAMES[len(self.clients)], "login order")
        client = party.Client(self.port, name, self.scope, f"pr_session_{self.scope[3:-1]}={token_hex(32)}", self.launches)
        client.csrf = token_hex(32)
        self.clients[name] = client
        return client, page(client, "game", self.launches)

    def frame(self, port, path, form=None, *, cookie=None, timeout=None):
        party.require(port == self.port, "current process")
        if opened := self.door(path, form, cookie):
            return opened
        if path.endswith("/allocate"):
            name = form["player"]
            client = self.clients[name]
            points = 5 if name == "Alder" else 2
            party.require(path == client.base + "/play/allocate" and cookie == client.cookie and
                          form == client.fields(1, attribute=1, points=points), "campaign owner")
            self.write(party.member(SAVE, name), party.campaign(name, points))
            return reply(page(client, "game", 2))

        index = self.calls
        self.calls += 1
        i, j = divmod(index, 6)
        sender, receiver = (0, 1) if i%2 == 0 else (1, 0)
        key = i*3+1
        actor = receiver if j in (2, 3) else sender
        mode = MODES[j]
        rev = 3*i + (0, 0, 1, 1, 2, 2)[j]
        if index == 124:
            actor, mode, rev = 1, "accept", 61
        elif index > 124:
            actor, mode, rev, key = index-125, "list", 62, 61
        client = self.clients[NAMES[actor]]
        party.require(cookie == client.cookie, "client isolation")
        expected = None
        suffix = "/friends"
        if mode not in ("list", "incoming"):
            suffix = "/play/friend-" + mode
            if mode == "search":
                expected = client.fields(rev, query=("rIa", "ldE")[sender])
            else:
                expected = client.fields(rev, target=receiver+1 if mode == "send" else key)
        party.require(path == client.base + suffix and form == expected, "ordered request")
        if index == 124:
            if self.fault == "stale write":
                self.write(SAVE, graph(62))
            return reply(page(client, "stale", 62), 400 if self.fault == "stale status" else 409)
        if self.fault != "zero time":
            self.clock += self.calls
        if mode in ("send", "accept", "remove"):
            rev += 1
            self.write(SAVE, graph(rev-1 if self.fault == mode else rev))
        if self.fault == "sibling" and mode == "accept":
            path = party.member(SAVE, "Cedar")
            self.write(path, self.files[path][2])
        if self.fault == "read rewrite" and mode == "list":
            self.write(SAVE, graph(rev))
        if self.fault == "restart id" and self.launches == 2:
            key = 1
        return reply(page(client, mode, rev, key))

    def run(self, plan):
        def now():
            return self.clock

        def snapshot(save):
            self.clock += 1
            return dict(self.files)

        directory = SimpleNamespace(st_mode=0o755 if self.fault == "directory" else 0o700)
        peak = "VmHWM: 0 kB" if self.fault == "peak" else "VmHWM: 321 kB"
        with patch.object(party, "fixture", return_value=nullcontext(SAVE)), \
                patch.object(Path, "stat", return_value=directory), patch.object(Path, "iterdir", return_value=()), \
                patch.object(Path, "read_text", return_value=peak), patch.object(party, "snapshot", snapshot), \
                patch.object(party, "process", self.process), patch.object(party, "line", next), \
                patch.object(party, "frame", self.frame), patch.object(bench, "perf_counter_ns", now):
            group = bench.group("game", "assets", 1, *plan)
        party.require((self.calls, self.launches) == (127, 2), "complete history")
        return group


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = bench.schedule()

    def test_projection(self):
        recovery, cycles, summary = self.plan
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(cycles)), (8, 4, 20, 20))
        self.assertEqual(tuple(bench.MODES), MODES)
        self.assertEqual(tuple(bench.METRICS), ("ready_ns", "first_login_ns", "elapsed_ns", "peak_kib"))
        writes = [graph(0)]
        for i, steps in enumerate([*cycles, recovery]):
            self.assertEqual(tuple(s.mode for s in steps), MODES if i < 20 else MODES[:4])
            self.assertEqual({s.relation for s in steps}, {3*i+1})
            writes.extend(s.write for s in steps if s.write is not None)
        self.assertTrue(writes == [graph(i) for i in range(63)])
        members = b"".join(party.campaign(n, p) for n, p in zip(NAMES, (5, 2, 0)))
        self.assertEqual(summary, dict(
            counts=dict(players=3, campaigns=2, searches=21, sent=21, accepted=21, removed=20, stale=1, restarts=1),
            final_rev=62, final_relation=61, save_sha256=sha256(graph(62)).hexdigest(),
            saves_sha256=sha256(b"".join(writes)).hexdigest(), members_sha256=sha256(members).hexdigest()))

    def test_faults(self):
        faults = dict.fromkeys(("send", "accept", "remove"), "exact record")
        faults.update(dict.fromkeys(("read rewrite", "sibling", "stale write", "restart rewrite"), "unrelated"))
        faults.update({"stale status": "HTTP status", "restart id": "public identity", "zero time": "positive",
                       "peak": "peak memory", "directory": "private directory"})
        for fault, reason in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                Offline(fault).run(self.plan)

    def test_public_rankings(self):
        def visit(html):
            bench.record(sha256(), reply(html)[1], party.named.Page(html))

        html = '<section id="rankings"><b>Cedar</b></section><section class="tiles" id="features"></section>'
        visit(html)
        gap = html.replace("</section><section", "</section>Cedar<section")
        for leak in ("Cedar" + html, gap, html + "Cedar", html.replace("rankings", "other")):
            with self.assertRaisesRegex(AssertionError, "unexpected player"):
                visit(leak)

    def test_scoped_digest(self):
        step = self.plan[1][0][2]

        def actor():
            scope = f"/w/{token_hex(16)}/"
            client = party.Client(1, "Briar", scope, "private="+token_hex(32), 2)
            client.csrf = token_hex(32)
            return client

        def digest(client, body, header=None):
            response = reply(body)
            if header:
                response[1][header] = token_hex(32)
            history = sha256()
            bench.verify(client, response, step, history)
            return history.digest()

        a, b = actor(), actor()
        html = page(a, "incoming", 1, 1)
        expected = digest(a, html)
        self.assertTrue(expected == digest(b, page(b, "incoming", 1, 1)))
        self.assertTrue(expected != digest(a, html + "<p>Different public text</p>"))
        for header in ("Set-Cookie", "X-Extra"):
            with self.assertRaises(AssertionError):
                digest(a, html, header)
        for leak in (a.csrf, b.csrf, a.cookie, token_hex(32), a.base, b.base, "/c/Alder/", "Cedar"):
            with self.assertRaises(AssertionError) as failure:
                digest(a, html + leak)
            self.assertTrue(leak not in str(failure.exception))
        for old, new in ((a.csrf, b.csrf), (a.base, b.base), ("Alder", "Briar"),
                         ("Sign out · Briar", "Sign out · Alder"), ('player" value="Briar', 'player" value="Alder'),
                         ('id="Incoming"', 'id="Outgoing"'), ("friend-accept", "friend-remove"),
                         ('target" value="1', 'target" value="2'), ('rev" value="1', 'rev" value="2')):
            self.assertTrue(old in html)
            with self.assertRaises(AssertionError):
                digest(a, html.replace(old, new, 1))

    def test_private_failure(self):
        output = StringIO()
        with patch.object(sys, "argv", ["friends_bench.py", "game", "assets"]), \
                patch.object(bench, "measure", side_effect=ValueError(token_hex(32))), \
                redirect_stdout(output), redirect_stderr(output), self.assertRaises(SystemExit) as stopped:
            bench.main()
        self.assertFalse(output.getvalue())
        self.assertTrue(stopped.exception.__suppress_context__)
        self.assertTrue(str(stopped.exception).startswith("friends_bench failed at lines "))
        self.assertFalse(bench.sensitive(str(stopped.exception)))

    def test_recording(self):
        group = Offline(None).run(self.plan)
        self.assertTrue(group == Offline(None).run(self.plan))
        self.assertEqual(group["samples_ns"], [
            dict(cycle=i, **dict(zip(MODES, range(6*i-5, 6*i+1)))) for i in range(5, 21)])
        self.assertEqual((group["ready_ns"], group[bench.FIRST], group["peak_kib"]), (10, 15, 321))
        groups = [dict(group, process=i) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="a"*64), \
                patch.object(bench, "group", side_effect=groups) as run:
            data = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        self.assertFalse(any(k in json.dumps(data) for k in (*NAMES, "/w/", "csrf", "pr_session_", "Invite ", "<")))
        args = (data, bench, bench.MODES, bench.METRICS, bench.FIRST)
        samples, identity = recorded.validate(*args)
        self.assertEqual(identity, ("a"*64, group["responses_sha256"]))
        for mode in MODES:
            self.assertEqual(len(samples[mode]), 128)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("send", True), ("list", 0), ("incoming", -1), ("remove", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            recorded.validate(*args)
        for key, value in (("process", 7), ("peak_kib", 0), ("ready_ns", 15), ("elapsed_ns", 20),
                           ("save_sha256", "b"*64), ("members_sha256", "d"*64), ("final_relation", 58),
                           ("samples_ns", group["samples_ns"][1:]), ("responses_sha256", "c"*64)):
            with patch.dict(groups[-1], {key: value}), self.assertRaises(ValueError):
                recorded.validate(*args)
        with patch.object(bench, "checked_binary", side_effect=["a"*64, "b"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "e"*64
        with patch.object(bench, "checked_binary", return_value="a"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)
