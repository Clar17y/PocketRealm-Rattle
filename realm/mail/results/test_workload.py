"""Drive the private mail benchmark entirely in memory, including replay and restart."""
from contextlib import contextmanager, nullcontext, redirect_stderr, redirect_stdout
from copy import deepcopy
from email.message import Message
from hashlib import sha256
from html import escape
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from secrets import token_hex
from struct import pack
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.mail.results import check
import mail_bench as bench
import mail_restart as restart
from friend_restart import Client, NAMES, require

party = bench.party
SAVE = Path("offline/realm.save")
MAIL = SAVE.with_name("mail.save")
MODES = ("compose", "send", "inbox", "read", "delete", "sent")
METRICS = ("ready_ns", "first_login_ns", "elapsed_ns", "peak_kib")


def reply(html, status=200):
    headers = Message()
    headers["Content-Type"] = "text/html; charset=utf-8"
    return status, headers, html.encode()


def owner(name, scope, rev):
    client = Client(1, name, scope, f"pr_session_{scope[3:-1]}={token_hex(32)}", rev)
    client.csrf = token_hex(32)
    return client


def form(client, path, **fields):
    controls = "".join(f'<input type="hidden" name="{k}" value="{v}">'
                       for k, v in client.fields(**fields).items())
    label = "Sign out · " + client.name if path == "/logout" else "Open"
    if path == "/play/mail-send":
        controls += '<select name="to"></select><input name="subject"><textarea name="body"></textarea>'
        label = "Send (25 gold)"
    return f'<form method="post" action="{client.base}{path}">{controls}<button>{label}</button></form>'


def navigation(client):
    return f'<a href="{client.base}/friends">Friends</a>' + form(client, "/logout")


def page(client, step):
    """Only the controls, labels and visible copies consumed by the benchmark."""
    state, mode, actor = step.after, step.mode, step.actor
    peer = NAMES[2-actor]
    sent = [r for r in reversed(state.history) if r.sender == actor and r.flags & 2]
    inbox = [r for r in state.history if r.recipient == actor and r.flags & 4]
    unread = sum(r.flags == 6 for r in inbox)
    html = navigation(client) + f"<b>Inbox ({len(inbox)})</b><b>Sent ({len(sent)})</b><b>{unread} unread</b>"
    if mode == "compose":
        html += f'<p>You have {state.balance(actor)} gold.</p><option value="{3-actor}" selected>{peer}</option>'
        last = max((r.key for r in state.history if r.sender == actor), default=0)
        return html + form(client, "/play/mail-send", rev=last)
    if mode in ("read", "sent"):
        row = state.history[-1]
        folder = "Inbox" if mode == "read" else "Sent"
        html += (f'<a href="{client.base}/mail/{folder.lower()}/1">Back to {folder}</a>'
                 f'<p>From <strong>{NAMES[row.sender-1]}</strong> · To <strong>{NAMES[row.recipient-1]}</strong>'
                 f'<br>Just now · 2023-11-14 22:13:20 UTC</p><h2 dir="auto">{escape(row.subject)}</h2>'
                 f'<p class="message" dir="auto">{escape(row.body)}</p>')
        if mode == "read":
            html += f'<a href="{client.base}/mail/reply/{row.key}">Reply</a>'
        return html + form(client, "/play/mail-delete", rev=int(mode == "read"), id=row.key)
    if mode == "send":
        html += '<p class="notice" role="status">Mail sent · 25 gold</p>'
    incoming = mode in ("inbox", "delete")
    html += "<h2>Inbox</h2>" if incoming else "<h2>Sent</h2>"
    label = "From" if incoming else "To"
    for row in inbox if incoming else sent:
        mark = ' · <strong class="unread">Unread</strong>' if incoming else ""
        html += (f'<article class="mail-row"><div><p>{label} <strong>{peer}</strong> · Just now{mark}</p>'
                 f'<h3 dir="auto">{escape(row.subject)}</h3></div></article>')
        for action in ("open", "delete"):
            html += form(client, "/play/mail-" + action, rev=0, id=row.key)
    return html


class Offline:
    """Substitute the process, transport, clock and files. Keep the actual harness clients."""
    def __init__(self, plan, fault=None):
        self.plan, self.fault = plan, fault
        self.clock = self.calls = self.launches = 0
        self.files = {}

    def write(self, path, data):
        self.files[path] = (self.files.get(path, (0,))[0]+1, self.clock, data)

    @contextmanager
    def create(self, path, mode):
        require(path not in self.files and mode == "xb", "exclusive setup")
        with BytesIO() as buffer:
            yield buffer
            self.write(path, buffer.getvalue())

    @contextmanager
    def process(self, app, save, args):
        self.launches += 1
        require(args == ("party",) and save == SAVE, "start private party")
        require((self.launches, self.calls) in ((1, 0), (2, 121)), "restart boundary")
        if self.launches == 2 and self.fault == "restart rewrite":
            self.write(MAIL, self.files[MAIL][2])
        if self.launches == 1 or self.fault != "old scope":
            self.scope = f"/w/{token_hex(16)}/"
        self.clients = {}
        self.codes = {name: token_hex(32) for name in NAMES}
        self.port = 12000 + self.launches
        lines = [f"http://127.0.0.1:{self.port}/"]
        lines.extend(f"Invite {n} {v}" for n, v in self.codes.items())
        lines.extend(f"Invite {n} {token_hex(32)}" for n in NAMES[:2])
        self.clock += 10
        yield SimpleNamespace(pid=123, stdout=iter(lines))

    def join(self, fields):
        name = NAMES[len(self.clients)]
        require(fields == dict(code=self.codes[name]), "client invitation")
        client = owner(name, self.scope, 2 if self.launches == 1 else 12)
        if self.fault == "shared token" and self.clients:
            client.csrf = self.clients[NAMES[0]].csrf
        if self.launches == 1:
            self.old_token = client.csrf
        elif self.fault == "old token" and not self.clients:
            client.csrf = self.old_token
        self.clients[name] = client
        response = reply(navigation(client) + f"<span>Save {client.rev}</span>")
        response[1]["Set-Cookie"] = f"{client.cookie}; Path={self.scope}; SameSite=Strict; Max-Age=3600; HttpOnly"
        self.clock += 1
        return response

    def frame(self, port, path, fields=None, *, cookie=None):
        require(port == self.port, "current server")
        if path == "/":
            self.clock += 5
            return reply('<form method="post" action="/join"><input name="code"></form>')
        if path == "/join":
            require(cookie is None, "fresh login")
            return self.join(fields)

        recovery, cycles, _ = self.plan
        index = self.calls
        self.calls += 1
        # The first send is replayed verbatim before the first Inbox request.
        stale = index == 2
        slot = index - int(index >= 2)
        i, j = divmod(slot, 6)
        step = cycles[i][j] if i < 20 else recovery[j]
        client = self.clients[NAMES[step.actor-1]]
        require(cookie == client.cookie, "client isolation")
        mode, state = step.mode, step.after
        expected = None
        if mode == "compose":
            suffix = f"/mail/write/{3-step.actor}"
        elif mode in ("inbox", "list"):
            suffix = "/mail/inbox/1" if mode == "inbox" else "/mail/sent/1"
        elif mode == "send":
            suffix = "/play/mail-send"
            row = state.history[-1]
            expected = client.fields(max(0, 3*i-5), to=3-step.actor, subject=row.subject,
                                     body=row.body.replace("\n", "\r\n"))
        else:
            suffix = "/play/mail-open" if mode in ("read", "sent") else "/play/mail-delete"
            expected = client.fields(int(mode == "delete"), id=min(3*i+1, 58))
        require(path == client.base+suffix and fields == expected, "ordered owner request")
        if stale:
            self.clock += 1
            if self.fault == "stale write":
                self.write(MAIL, self.files[MAIL][2])
            body = navigation(client) + "<small>STALE_FORM</small>"
            if self.fault == "stale copy":
                body += row.subject
            return reply(body, 200 if self.fault == "stale status" else 409)

        if self.fault != "zero time":
            self.clock += slot+1
        if mode == "send" and self.fault != "free letter":
            self.write(party.member(SAVE, client.name), state.members[step.actor-1])
        if mode in ("send", "read", "delete", "retire") and self.fault != "missing " + mode:
            self.write(MAIL, state.mailbox)
        if mode == "read" and self.fault == "sibling":
            path = party.member(SAVE, NAMES[2])
            self.write(path, self.files[path][2])
        if mode == "sent" and self.fault == "rewrite":
            self.write(MAIL, state.mailbox)
        html = page(client, step)
        if mode == "retire" and self.fault == "restart text":
            html += "<p>Changed</p>"
        return reply(html)

    def run(self):
        directory = SimpleNamespace(st_mode=0o755 if self.fault == "directory" else 0o700)
        peak = "VmHWM: 0 kB" if self.fault == "peak" else "VmHWM: 321 kB"
        with (patch.object(party, "fixture", return_value=nullcontext(SAVE)),
              patch.object(Path, "stat", return_value=directory), patch.object(Path, "iterdir", return_value=()),
              patch.object(Path, "open", lambda p, mode: self.create(p, mode)),
              patch.object(Path, "chmod", lambda p, mode: require(mode == 0o600, "private file")),
              patch.object(Path, "read_text", return_value=peak),
              patch.object(party, "snapshot", lambda save: dict(self.files)),
              patch.object(party, "process", self.process), patch.object(party, "line", next),
              patch.object(party, "frame", self.frame), patch.object(bench, "perf_counter_ns", lambda: self.clock)):
            group = bench.group("game", "assets", 1, *self.plan)
        require((self.calls, self.launches) == (125, 2), "complete workload")
        return group


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline workload")))
        cls.plan = bench.schedule()

    def test_projection(self):
        recovery, cycles, summary = self.plan
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(cycles)), (8, 4, 20, 20))
        self.assertEqual((tuple(bench.MODES), tuple(bench.METRICS)), (MODES, METRICS))
        self.assertEqual([(s.mode, s.actor, s.after.rev) for s in recovery],
                         [("list", 1, 60), ("list", 2, 60), ("sent", 2, 60), ("retire", 2, 61)])
        self.assertTrue(bench.WORLD == restart.INITIAL)
        history = sha256()
        rows, last, paid = [], [0, 0, 0], [0, 0]

        def committed(state):
            members = [restart.funded(name, funds-25*paid[i], 2+paid[i], last[i], strength)
                       for i, (name, funds, strength) in enumerate(zip(NAMES, (250, 274), (5, 2)))]
            members.append(party.campaign(NAMES[2]))
            mailbox = restart.mailbox(state.rev, last, rows)
            self.assertTrue(state.members == tuple(members) and state.mailbox == mailbox)
            for raw in (*members, mailbox):
                history.update(pack("<I", len(raw)) + raw)

        self.assertIsNone(cycles[0][0].after.mailbox)
        for i, steps in enumerate(cycles):
            sender, recipient = 1+i%2, 2-i%2
            self.assertEqual(tuple(s.mode for s in steps), MODES)
            self.assertEqual([s.actor for s in steps], [sender, sender, recipient, recipient, recipient, sender])
            self.assertEqual([s.after.rev for s in steps], [3*i+n for n in (0, 1, 1, 2, 3, 3)])
            row = steps[1].after.history[-1]
            last[sender-1] = 3*i+1
            paid[sender-1] += 1
            rows.append(restart.Letter(3*i+1, sender, recipient, 6, row.subject, row.body))
            for index, flags in ((1, 6), (3, 7), (4, 3)):
                rows[-1] = rows[-1]._replace(flags=flags)
                committed(steps[index].after)
        rows.pop()
        final = recovery[-1].after
        committed(final)
        self.assertEqual([final.balance(i) for i in (1, 2)], [0, 24])
        self.assertEqual(summary, dict(
            counts=dict(players=3, clients=2, sent=20, gold_spent=500, first_reads=20, inbox_deletes=20,
                        sent_deletes=1, stale=1, restarts=1), final_rev=61, social_rev=2,
            world_sha256=sha256(restart.INITIAL).hexdigest(), saves_sha256=history.hexdigest(),
            members_sha256=sha256(b"".join(final.members)).hexdigest(), mail_sha256=sha256(final.mailbox).hexdigest()))
        self.assertEqual(history.hexdigest(), "b52d2806ce9ac8b23f995af2db771268aa461d31dae4613e3d02903ede6440ff")

    def test_request_faults(self):
        faults = dict.fromkeys(("free letter", "missing send", "missing read", "missing delete", "missing retire"),
                               "complete save set")
        faults.update(dict.fromkeys(("rewrite", "sibling", "restart rewrite"), "unexpected rewrite"))
        faults.update({"stale write": "refused write", "stale status": "HTTP status", "stale copy": "private refusal",
                       "old scope": "fresh restart", "old token": "fresh restart", "shared token": "separate sessions",
                       "zero time": "positive request time", "directory": "private directory", "peak": "peak memory"})
        for fault, reason in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                Offline(self.plan, fault).run()

    def test_read_digest(self):
        step = self.plan[1][0][3]
        row = step.after.history[-1]

        def digest(client, html, header=None):
            response = reply(html)
            if header:
                response[1][header] = token_hex(32)
            history = sha256()
            bench.verify(step, client, response, history)
            return history.digest()

        a, b = (owner(NAMES[1], f"/w/{token_hex(16)}/", 2) for _ in range(2))
        html = page(a, step)
        expected = digest(a, html)
        self.assertEqual(expected, digest(b, page(b, step)))
        self.assertNotEqual(expected, digest(a, html + "<p>Changed</p>"))
        for header in ("Set-Cookie", "X-Extra"):
            with self.assertRaises(AssertionError):
                digest(a, html, header)
        for leak in (a.csrf, b.csrf, a.cookie, b.cookie, token_hex(32), a.base, b.base, NAMES[2]):
            with self.assertRaises(AssertionError) as failure:
                digest(a, html + leak)
            self.assertTrue(leak not in str(failure.exception))
        for old, new in ((a.csrf, b.csrf), (a.base, b.base), ("0 unread", "1 unread"),
                         ("mail/reply/1", "mail/read/1"), ("mail-delete", "mail-open"),
                         ('name="id" value="1"', 'name="id" value="2"'), ("22:13:20", "22:13:21"),
                         (escape(row.subject), row.subject), (escape(row.body), row.body)):
            self.assertTrue(old in html)
            with self.assertRaises(AssertionError):
                digest(a, html.replace(old, new, 1))

    def test_private_failure(self):
        output = StringIO()
        secret = token_hex(32) + self.plan[1][0][1].after.history[-1].body
        with (patch.object(sys, "argv", ["mail_bench.py", "game", "assets"]),
              patch.object(bench, "measure", side_effect=ValueError(secret)),
              redirect_stdout(output), redirect_stderr(output), self.assertRaises(SystemExit) as stopped):
            bench.main()
        self.assertFalse(output.getvalue())
        self.assertTrue(stopped.exception.__suppress_context__)
        self.assertTrue(re.fullmatch(r"mail_bench failed at lines [0-9]+(?:, [0-9]+)*", str(stopped.exception)))

    def test_transport(self):
        group = Offline(self.plan).run()
        self.assertTrue(group == Offline(self.plan).run())
        changed = Offline(self.plan, "restart text").run()
        self.assertNotEqual(group["responses_sha256"], changed["responses_sha256"])
        samples = [dict(cycle=i, **dict(zip(MODES, range(6*i-5, 6*i+1)))) for i in range(5, 21)]
        # Only startup, both joins, one stale retry and the first 120 requests precede the stop.
        self.assertTrue(group == dict(self.plan[2], process=1, ready_ns=10, first_login_ns=15, peak_kib=321,
                                      elapsed_ns=15+2+1+sum(range(1, 121)), samples_ns=samples,
                                      responses_sha256=group["responses_sha256"]))
        raw = json.dumps(group)
        row = self.plan[1][0][1].after.history[-1]
        self.assertFalse(any(v in raw for v in (*NAMES, "/w/", "csrf", "pr_session_", "Invite ", "<",
                                                row.subject, row.body)))

    def recording(self):
        group = Offline(self.plan).run()
        groups = [dict(deepcopy(group), process=i) for i in range(1, 9)]
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups) as run):
            result = bench.measure(None, None)
            self.assertEqual([call.args[2] for call in run.call_args_list], list(range(1, 9)))
        return result

    def test_recording(self):
        result = self.recording()
        groups = result["processes"]
        samples, identity = check.validate(result)
        self.assertEqual(identity, ("a"*64, groups[0]["responses_sha256"]))
        self.assertEqual({k: len(v) for k, v in samples.items()}, dict.fromkeys(MODES, 128) | dict.fromkeys(METRICS, 8))
        for key, value in (("warmups", 3), ("processes", groups[:-1]), ("binary_sha256", "bad")):
            with patch.dict(result, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        group = groups[-1]
        for key, value in group["counts"].items():
            with (self.subTest(count=key), patch.dict(group["counts"], {key: value+1}),
                  self.assertRaises(ValueError)):
                check.validate(result)
        row = group["samples_ns"][0]
        for key, value in (("cycle", 4), ("read", True), ("send", 0), ("compose", -1), ("sent", 2**63)):
            with patch.dict(row, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            check.validate(result)
        for key, value in (("process", 7), ("ready_ns", 15), ("elapsed_ns", 20), ("peak_kib", 0),
                           ("final_rev", 60), ("social_rev", 3), ("samples_ns", group["samples_ns"][1:]),
                           ("mail_sha256", "b"*64), ("world_sha256", "b"*64), ("members_sha256", "b"*64),
                           ("saves_sha256", "b"*64), ("responses_sha256", "b"*64)):
            with self.subTest(key=key), patch.dict(group, {key: value}), self.assertRaises(ValueError):
                check.validate(result)
        for target in (result, group, row, group["counts"]):
            secret = token_hex(32)
            with patch.dict(target, csrf=secret), self.assertRaises(ValueError) as failure:
                check.validate(result)
            self.assertTrue(secret not in str(failure.exception))
        with (patch.object(bench, "checked_binary", side_effect=["a"*64, "b"*64]),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable")):
            bench.measure(None, None)
        group["responses_sha256"] = "c"*64
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories")):
            bench.measure(None, None)

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            check.table(first, repeat)
        repeat["processes"][0]["samples_ns"][0]["send"] += 1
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
