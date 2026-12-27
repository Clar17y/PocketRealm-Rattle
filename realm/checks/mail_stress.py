"""Private synthetic mail. Run python3 -B mail_stress.py --reference-only
or, on Linux, supply BINARY ASSETS. No caller-supplied save, URL or port.
"""
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from http.client import HTTPConnection
from pathlib import Path
import re
from struct import pack
import sys
from urllib.parse import urlencode

import friend_restart as party
from chat_records import forest_home
from friend_restart import NOW, expect, require


A, B, C = PLAYERS = (1, 2, 3)
NAME = dict(zip(PLAYERS, party.NAMES))
# Revision one represents a pristine birth without a supplied gold balance.
FUNDED = 2
GOLD = {A: 2000, B: 74, C: 1275}
EDGES = {4: [(1, A, B, 2), (3, B, C, 2)],
         5: [(3, B, C, 2)],
         6: [(3, B, C, 2), (6, B, A, 3)]}
MAIL = "/play/mail-"
SEND = MAIL + "send"
MAXIMUM = ("界" * 100, "森" * 1000)
# Browsers submit each line break as two characters but count it once: fifty lines, 1,000 units.
SPLIT = ("q" * 95 + "🌲xyz", "\r\n".join(["🌲" * 9 + "z"] * 50) + "z")
CONTROLS = "".join(chr(i) for i in (*range(32), *range(127, 160)) if i not in (9, 10, 13))
MARKUP = ('QZ100!<form action="/play/x">&\'{{title}} + %2F',
          'ZX100!<script>probe()</script>\r\n\thttps://example.invalid/?a=1&b=2 + %26 日本語 🌲')
DIRTY = tuple(" \t" + s[:3] + controls + s[3:] + "\u00a0 "
              for s, controls in zip(MARKUP, (CONTROLS[::4], CONTROLS)))
PRIVATE = ("QZ", "ZX", "界" * 10, "森" * 10, "q" * 40, "🌲" * 9, "probe()", "example.invalid")


def typed(s):
    return re.sub(r"\r\n?", "\n", s)


def units(s):
    return len(typed(s).encode("utf-16-le")) // 2


def clean(s):
    require(0 < units(s) <= 1000, "fixture length")
    result = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", typed(s)).strip()
    require(result, "blank fixture")
    return result


def quoted(text):
    return escape(text).replace("&#x27;", "&#39;")


def sized(text):
    raw = text.encode()
    return pack("<H", len(raw)) + raw


@dataclass
class Letter:
    sender: int
    target: int
    subject: str
    body: str
    read: bool = False


class Forecast:
    """Keep two independent ordered folders. Only their union goes on disk."""

    def __init__(self):
        self.rev = 0
        self.social = 4
        self.game = dict.fromkeys(PLAYERS, FUNDED)
        self.last = dict.fromkeys(PLAYERS, 0)
        self.inbox = {p: [] for p in PLAYERS}
        self.sent = {p: [] for p in PLAYERS}
        self.letters = {}
        self.birth = {p: party.player(party.campaign(NAME[p])) for p in PLAYERS}

    def gold(self, p):
        return GOLD[p] - 25 * (self.game[p] - FUNDED)

    def friends(self, p):
        return {a + b - p for _, a, b, kind in EDGES[self.social] if kind == 2 and p in (a, b)}

    def unread(self, p):
        return sum(not self.letters[i].read for i in self.inbox[p])

    def send(self, p, to, subject, body):
        require(to in self.friends(p) and self.gold(p) >= 25 and units(subject) <= 100, "valid send")
        letter = Letter(p, to, clean(subject), clean(body))
        self.rev += 1
        self.last[p] = self.rev
        self.game[p] += 1
        self.letters[self.rev] = letter
        self.inbox[to] = [self.rev, *self.inbox[to][:99]]
        self.sent[p] = [self.rev, *self.sent[p][:49]]

    def open(self, p, i):
        require(i in self.inbox[p] or i in self.sent[p], "visible open")
        if i in self.inbox[p] and not self.letters[i].read:
            self.letters[i].read = True
            self.rev += 1

    def delete(self, p, i):
        folder = self.inbox if i in self.inbox[p] else self.sent
        folder[p].remove(i)
        self.rev += 1

    def relationship(self):
        self.social += 1

    def flags(self):
        return {i: int(row.read) + 2 * (i in self.sent[row.sender]) + 4 * (i in self.inbox[row.target])
                for i, row in self.letters.items()
                if i in self.sent[row.sender] or i in self.inbox[row.target]}

    def mailbox(self):
        raw = bytearray(pack("<4sBQB", b"PRM1", 0, NOW, len(NAME)))
        for p, name in NAME.items():
            raw += bytes([len(name)]) + name.encode("ascii") + pack("<I", self.last[p])
        flags = self.flags()
        raw += pack("<IQH", self.rev, NOW, len(flags))
        for i, mask in flags.items():
            row = self.letters[i]
            raw += pack("<IBBQB", i, row.sender, row.target, NOW, mask)
            raw += sized(row.subject) + sized(row.body)
        return bytes(raw)

    def member(self, p):
        outer, base = self.birth[p]
        tag = f"PR27 {self.last[p]} ".encode() if self.last[p] else b""
        return tag + outer + party.patch(base, {0: self.game[p], 21: self.gold(p)})

    def files(self):
        files = {"realm.save": party.world(self.social, *EDGES[self.social])}
        for p in PLAYERS:
            files[f"member-P{p:02}.save"] = self.member(p)
        if self.rev:
            files["mail.save"] = self.mailbox()
        return files


def check_files(model, actual):
    require(actual == model.files(), "exact save set")


def raw_post(client, body):
    # Keep malformed percent escapes intact. The usual helper URL-encodes '%'.
    conn = HTTPConnection("127.0.0.1", client.port, timeout=5)
    try:
        conn.request("POST", client.base + SEND, body.encode("ascii"), {
            "Origin": f"http://127.0.0.1:{client.port}", "Content-Type": party.FORM,
            "Cookie": client.cookie, "Connection": "close"})
        with conn.getresponse() as response:
            require(response.getheader("Connection") == "close" and
                    response.getheader("Cache-Control") == "no-store", "refusal headers")
            return response.status, response.headers, response.read()
    finally:
        conn.close()


def private_free(body):
    require(not any(s.encode() in body for s in PRIVATE), "unexpected private text")


def badge(client, html, unread):
    anchors = re.findall(r'<a\b[^>]*href="' + re.escape(client.base) + r'/mail"[^>]*>(.*?)</a>', html, re.S)
    require(anchors, "header mail link")
    label = re.sub("<[^>]*>", "", anchors[0])
    require("Mail" in label, "mail label")
    number = re.findall(r"[0-9]+\+?", label)
    require(number == ["99+" if unread > 99 else str(unread)] or (not unread and not number), "badge")


class Live(Forecast):
    """Derive requests from the pre-state and check responses against the post-state."""

    def __init__(self, save):
        super().__init__()
        self.save = save
        self.refusals = self.pages = 0
        require(save.parent.stat().st_mode & 0o777 == 0o700 and not any(save.parent.iterdir()),
                "fresh private directory")
        for name, raw in self.files().items():
            with save.with_name(name).open("xb") as f:
                f.write(raw)
        self.previous = {}
        self.verify(*self.files())

    def verify(self, *changed):
        current = {p.name: entry for p, entry in party.saves(self.save).items()}
        if changed:
            check_files(self, {name: entry[2] for name, entry in current.items()})
        require({k for k in current.keys() | self.previous.keys()
                 if current.get(k) != self.previous.get(k)} == set(changed), "unexpected write")
        self.previous = current

    def login(self, server):
        old = getattr(self, "clients", {})
        self.clients = {p: server.login(NAME[p], self.game[p]) for p in PLAYERS}
        self.verify()
        for p, stale in old.items():
            client = self.clients[p]
            self.reject(party.frame(server.port, stale.base + "/mail", cookie=client.cookie), 403)
            self.reject(party.frame(server.port, client.base + "/mail", cookie=stale.cookie), 403)
            self.reject(client.request(SEND, stale.fields(self.last[p], to=B, subject="QZ!", body="ZX!")), 403)

    def reject(self, reply, status, code=None):
        private_free(expect(reply, status, code))
        self.verify()
        self.refusals += 1

    def unsent(self, client, form, code, status=400):
        """The writer gets a refused letter back, and nothing from any other letter."""
        html = expect(client.request(SEND, form), status, code).decode()
        subject, body = (quoted(typed(form[key])) for key in ("subject", "body"))
        shown = re.search(r"<textarea[^>]*>(.*?)</textarea>", html, re.S)
        require(shown and shown[1] == body and f'name="subject" required maxlength="100" value="{subject}"' in html,
                "refused letter")
        private_free(html.replace(body, "").replace(subject, "").encode())
        self.verify()
        self.refusals += 1

    def get(self, p, path):
        reply = self.clients[p].request(path)
        self.verify()
        return reply

    def page(self, p, reply):
        client = self.clients[p]
        raw = expect(reply, 200)
        require(reply[1].get_content_type() == "text/html", "mail media type")
        page = party.named.Page(raw.decode())
        require(all(link.startswith((client.base + "/", "#")) for link in page.links), "link scope")
        require(client.cookie.split("=")[1] not in page.html and "<script>" not in page.html,
                "session exposure or raw markup")
        badge(client, page.html, self.unread(p))
        for label in (f"Inbox ({len(self.inbox[p])})", f"Sent ({len(self.sent[p])})",
                      f">{self.unread(p)} unread<"):
            require(label in page.html, "folder totals")
        for path, controls in page.forms:
            hidden, inputs = client.fields(), []
            if path == client.base + SEND:
                hidden, inputs = client.fields(self.last[p]), ["to", "subject", "body"]
            elif path != client.base + "/logout":
                require(path in [client.base + MAIL + op for op in ("open", "delete")], "mail form")
                hidden = self.copy(p, int(controls[-1]["value"]))
            require([a["name"] for a in controls] == [*hidden, *inputs], "field order")
            require([a.get("value") for a in controls if a.get("type") == "hidden"]
                    == list(map(str, hidden.values())), "hidden values")
        self.pages += 1
        return page

    def folder(self, p, folder, n, reply=None):
        client = self.clients[p]
        path = f"/mail/{folder}/{n}"
        page = self.page(p, reply if reply is not None else self.get(p, path))
        sent = folder == "sent"
        ids = (self.sent if sent else self.inbox)[p]
        expected = ids[20*(n-1):20*n]
        for op in ("open", "delete"):
            require(page.values(client.base + MAIL + op, "id") == list(map(str, expected)), "page order")
        rows = re.findall(r'<article class="mail-row">(.*?)</article>', page.html, re.S)
        require(len(rows) == len(expected) == page.html.count("Confirm delete"), "row count")
        for i, html in zip(expected, rows):
            letter = self.letters[i]
            other = "To <strong>" + NAME[letter.target] if sent else "From <strong>" + NAME[letter.sender]
            require(other + "</strong>" in html and ">" + quoted(letter.subject) + "</h3>" in html, "row")
            require((">Unread<" in html) == (not sent and not letter.read) and
                    ("· Read" in html) == (not sent and letter.read), "read label")
        for i, row in self.letters.items():
            require(quoted(row.body) not in page.html and (quoted(row.subject) in page.html) == (i in expected),
                    "list exposed private text")
        pages = (len(ids) + 19) // 20
        if expected and pages > 1:
            require(f"Page {n} of {pages}" in page.html, "page count")
            for label, target in (("Prev", n-1), ("Next", n+1)):
                href = f'href="{client.base}/mail/{folder}/{target}">{label}</a>'
                require((href in page.html) == (1 <= target <= pages), "paging link")
        return page

    def folders(self):
        for p in PLAYERS:
            self.folder(p, "inbox", 1, self.get(p, "/mail"))
            for folder, ids in (("inbox", self.inbox[p]), ("sent", self.sent[p])):
                for n in range(1, max(1, (len(ids)+19)//20) + 1):
                    self.folder(p, folder, n)
            home = self.clients[p].page(self.get(p, "/"))
            badge(self.clients[p], home.html, self.unread(p))
            private_free(home.html.encode())

    def compose(self, p, path, selected=None, subject=""):
        page = self.page(p, self.get(p, path))
        action = self.clients[p].base + SEND
        require(f"You have {self.gold(p)} gold" in page.html and "25 gold" in page.html, "balance")
        require(page.values(action, "subject") == ([subject] if self.friends(p) else []), "composer")
        options = re.findall(r'<option value="(\d+)"( selected)?>(\w+)</option>', page.html)
        require(sorted(options) == [(str(i), " selected" if i == selected else "", NAME[i])
                                    for i in sorted(self.friends(p))], "recipient choices")
        if self.friends(p):
            require(("<button disabled>Send" in page.html) == (self.gold(p) < 25), "payment boundary")
        require(all(quoted(row.body) not in page.html for row in self.letters.values()), "reply leaked body")

    def form(self, p, to, subject="QZ!", body="ZX!"):
        """Name the last letter this player sent. Only another send changes it."""
        return self.clients[p].fields(self.last[p], to=to, subject=subject, body=body)

    def copy(self, p, i):
        """Name a letter as this player's page does. Only its recipient sees that it was read."""
        row = self.letters[i]
        return self.clients[p].fields(int(p == row.target and row.read), id=i)

    def private(self, p):
        """This player's own pages in full. Mail between other people must not show."""
        home = forest_home(expect(self.get(p, "/"), 200))
        pages = ("/mail", "/mail/sent/1", "/mail/sent/2", "/mail/sent/3", "/mail/compose")
        return [home, *(expect(self.get(p, path), 200) for path in pages)]

    def send(self, p, to, subject, body):
        reply = self.clients[p].request(SEND, self.form(p, to, subject, body))
        super().send(p, to, subject, body)
        self.clients[p].rev = self.game[p]
        self.verify("mail.save", f"member-P{p:02}.save")
        page = self.folder(p, "sent", 1, reply)
        require("Mail sent" in page.html and "25 gold" in page.html, "receipt")

    def read(self, p, i, reply=None):
        row = self.letters[i]
        page = self.page(p, reply if reply is not None else self.get(p, f"/mail/read/{i}"))
        require(">" + quoted(row.subject) + "</h2>" in page.html and
                ">" + quoted(row.body) + "</p>" in page.html and
                f"From <strong>{NAME[row.sender]}</strong> · To <strong>{NAME[row.target]}</strong>" in page.html
                and "2023-11-14 22:13:20 UTC" in page.html, "read content")
        require(page.values(self.clients[p].base + MAIL + "delete", "id") == [str(i)], "delete action")
        require((self.clients[p].base + f"/mail/reply/{i}" in page.links) ==
                (p == row.target and row.sender in self.friends(p)), "reply authority")

    def open(self, p, i):
        client = self.clients[p]
        before = self.rev
        reply = client.request(MAIL + "open", self.copy(p, i))
        super().open(p, i)
        self.verify(*(["mail.save"] if self.rev != before else []))
        self.read(p, i, reply)

    def delete(self, p, i):
        client = self.clients[p]
        folder, ids = ("inbox", self.inbox[p]) if i in self.inbox[p] else ("sent", self.sent[p])
        n = ids.index(i) // 20 + 1
        reply = client.request(MAIL + "delete", self.copy(p, i))
        super().delete(p, i)
        self.verify("mail.save")
        # The answer stays on the page of the letter, or on the one before if that was the last there.
        self.folder(p, folder, min(n, max(1, (len(ids)+19)//20)), reply)
        self.hidden(p, i)

    def hidden(self, p, i):
        client = self.clients[p]
        for view in ("read", "reply"):
            self.reject(client.request(f"/mail/{view}/{i}"), 404, "NOT_FOUND")
        for op in ("open", "delete"):
            for seen in (0, 1):
                self.reject(client.request(MAIL + op, client.fields(seen, id=i)), 404, "NOT_FOUND")

    def relationship(self):
        draft = self.form(B, A)
        client = self.clients[B]
        op = "remove" if self.social == 4 else "block"
        reply = client.action(op, self.social, 1)
        super().relationship()
        self.verify("realm.save")
        client.page(reply, self.social, saved=True)
        self.unsent(client, draft, "NOT_FRIENDS")
        for p, to in ((A, B), (B, A)):
            self.compose(p, "/mail/compose")
            self.read(p, 100)
            self.reject(self.clients[p].request(f"/mail/write/{to}"), 400, "NOT_FRIENDS")
            self.unsent(self.clients[p], self.form(p, to), "NOT_FRIENDS")
        self.reject(client.request("/mail/reply/100"), 400, "NOT_FRIENDS")

    def invalid(self):
        client = self.clients[A]
        valid = self.form(A, B)
        for key, length in (("subject", 100), ("body", 1000)):
            for text in ("", " \t\r\n\u00a0", CONTROLS, "🌲" * (length // 2) + "x", "x" * (length+1),
                         "x" * (length//2) + "\r\n" + "x" * (length//2)):
                self.unsent(client, {**valid, key: text}, "INVALID_LETTER")
            for malformed in ("%", "%2", "%GG", "%80", "%C0%AF", "%ED%A0%80", "%F4%90%80%80", "%E2%82"):
                wire = urlencode({**valid, key: "badescape"}).replace("badescape", malformed)
                self.reject(raw_post(client, wire), 400, "INVALID_FORM")
        for key in ("rev", "to", "subject", "body", "game", "social"):
            fields = [*valid.items(), (key, "3" if key == "to" else valid.get(key, 0))]
            self.reject(client.request(SEND, fields), 400, "INVALID_FORM")
        self.reject(client.request(SEND, dict(valid, rev=valid["rev"]+1)), 409, "STALE_FORM")
        self.unsent(client, dict(valid, to=A), "SELF_MAIL")
        self.unsent(client, dict(valid, to=C), "NOT_FRIENDS")
        for path in ("/mail/sent/4", "/mail/inbox/6", "/mail/inbox/0", "/mail/read/4294967296"):
            self.reject(client.request(path), 404, "NOT_FOUND")

    def boundaries(self):
        # Letter 100 belongs to A and B. C is a friend of B and owns other letters.
        sender, owner, other = (self.clients[p] for p in PLAYERS)
        self.hidden(C, 100)
        for key, text in zip(("subject", "body"), SPLIT):
            self.unsent(sender, {**self.form(A, B), key: text + "x"}, "INVALID_LETTER")
        self.unsent(sender, dict(self.form(A, B), rev=self.last[A]-1), "STALE_FORM", 409)
        for view in ("read", "reply"):
            self.reject(owner.request(f"/mail/{view}/100"), 404, "NOT_FOUND")
        self.reject(sender.request("/mail/reply/100"), 404, "NOT_FOUND")
        for path in ("/mail", "/mail/inbox/1", "/mail/sent/1", "/mail/compose",
                     "/mail/write/1", "/mail/read/100", "/mail/reply/100"):
            self.reject(party.frame(owner.port, owner.base + path), 403)
            self.reject(party.frame(owner.port, owner.base + path, cookie=other.cookie), 403)
        for op in ("open", "delete", "send"):
            path = MAIL + op
            fields = self.form(B, A) if op == "send" else self.copy(B, 100)
            self.reject(party.frame(owner.port, owner.base + path, fields), 403)
            self.reject(party.frame(owner.port, owner.base + path, fields, cookie=other.cookie), 403)
            self.reject(owner.request(path, dict(fields, csrf=other.csrf)), 403)
            self.reject(owner.request(path, list(fields.items())[1:]), 403)
            self.reject(owner.request(path, dict(fields, player=other.name)), 400, "WRONG_CHARACTER")
            self.reject(owner.request(path, dict(fields, rev=fields["rev"]+1)), 409, "STALE_FORM")
            if op != "send":
                self.reject(owner.request(path, [*fields.items(), ("id", 99)]), 400, "INVALID_FORM")
        self.read(A, 100)
        self.compose(A, "/mail/write/2", B)
        self.compose(B, "/mail/compose")


def exercise(m):
    live = isinstance(m, Live)
    if live:
        m.folders()
        m.invalid()
    # C fills half the inbox first. A then fills both folders exactly.
    for i in range(1, 104):
        sender = C if i <= 50 or i == 102 else A
        text = {99: MAXIMUM, 100: DIRTY, 101: SPLIT}.get(i, (f"QZ{i:03}!", f"ZX{i:03}!"))
        if live and i == 101:
            replay = m.form(A, B, *text)
        m.send(sender, B, *text)
        require(m.rev == i and m.unread(B) == min(i, 100), "delivery horizon")
        if live and i in (20, 21, 50, 70, 71, 99, 100, 101, 103):
            m.folders()
        if live and i == 50:
            quiet = m.private(C)
        if i == 100:
            require(m.sent[C] == list(range(50, 0, -1)) and m.sent[A] == list(range(100, 50, -1))
                    and m.inbox[B] == list(range(100, 0, -1)), "exact capacities")
        if i == 101:
            require(m.flags() == {**dict.fromkeys(range(1, 102), 6), 1: 2, 51: 4}, "independent evictions")
            require(m.gold(C) == 25, "last affordable send")
            if live:
                require(m.private(C) == quiet, "another player's mail changed this player's pages")
                m.reject(m.clients[A].request(SEND, replay), 409, "STALE_FORM")
                m.hidden(B, 1)
                m.hidden(A, 51)
                m.read(C, 1)
                m.compose(C, "/mail/write/2", B)
                m.boundaries()
        if i == 102:
            require(1 not in m.flags() and m.flags()[2] == 2, "second eviction removes row")
            if live:
                m.hidden(C, 1)
                m.compose(C, "/mail/compose")
                m.unsent(m.clients[C], m.form(C, B), "INSUFFICIENT_GOLD")

    m.open(A, 100)
    require(m.rev == 103 and m.unread(B) == 100, "sender read has no effect")
    for i in (99, 100, 101):
        m.open(B, i)
        m.open(B, i)
        require(m.rev == i+5 and m.unread(B) == 198-i, "one read effect")
        if live:
            m.read(B, i)
            m.folder(B, "inbox", 1)
    reply = "Re: " + "q" * 95
    if live:
        m.hidden(C, 100)
        m.compose(B, "/mail/reply/101", A, reply)
        m.compose(B, "/mail/reply/100", A, "Re: " + MARKUP[0])
    m.send(B, A, reply, "ZX107!")
    m.open(A, 107)
    if live:
        m.compose(A, "/mail/reply/107", B, reply)
    m.delete(A, 107)
    require(m.flags()[107] == 3, "read sent copy survives")
    if live:
        m.read(B, 107)
    m.delete(B, 107)
    require(m.last[B] == 107 and 107 not in m.flags(), "last issued survives deletion")
    m.delete(B, 51)
    m.delete(A, 98)
    m.open(B, 98)
    m.delete(B, 98)
    m.delete(B, 97)
    if live:
        m.read(A, 97)
    m.delete(A, 97)
    require(m.rev == 116 and m.unread(B) == 94, "deletion accounting")
    m.relationship()
    m.relationship()
    m.send(B, C, "QZ117!", "ZX117!")
    if live:
        m.compose(B, "/mail/write/3", C)
        m.unsent(m.clients[B], m.form(B, C), "INSUFFICIENT_GOLD")
        m.folders()
    final_state(m)


def final_state(m):
    expected = dict.fromkeys(range(2, 104), 6)
    for removed in (51, 97, 98):
        del expected[removed]
    expected.update({2: 2, 3: 2, 52: 4, 99: 7, 100: 7, 101: 7, 117: 6})
    require(m.rev == 117 and m.social == 6 and m.flags() == expected, "final visibility")
    require(m.last == {A: 103, B: 117, C: 102} and m.game == {A: FUNDED+52, B: FUNDED+2, C: FUNDED+51}, "issuance")
    require([m.gold(p) for p in PLAYERS] == [700, 24, 0], "charges")
    require([m.unread(p) for p in PLAYERS] == [0, 94, 1], "unread")
    for i, (subject, body) in ((99, MAXIMUM), (100, MARKUP), (101, SPLIT)):
        require(m.letters[i] == Letter(A, B, subject, typed(body), True), "exact decoded text")


def self_test():
    for pair in (MAXIMUM, SPLIT):
        require(list(map(units, pair)) == [100, 1000], "UTF-16 bounds")
    require(SPLIT[1].count("\r\n") == 49 and "\r" not in clean(SPLIT[1]), "line breaks at the limit")
    require(len(urlencode(dict(zip(("subject", "body"), MAXIMUM)))) == 9914, "encoded size")
    m = Forecast()
    before = m.files()
    require("mail.save" not in before and all(not raw.startswith(b"PR27 ") for raw in before.values()),
            "no initial mail")
    for subject, body in ((SPLIT[0] + "x", "x"), ("x", SPLIT[1] + "x"), (CONTROLS, "x"), ("x", " \t")):
        try:
            m.send(A, B, subject, body)
        except AssertionError:
            check_files(m, before)
        else:
            raise AssertionError("invalid fixture accepted")
    m.send(A, B, "x", "🌲")
    # Hand-encoded one-letter record independent of pack formats and roster encoding.
    one = bytes.fromhex(
        "50524d31 00 0068e5cf8b010000 03 05 416c646572 01000000 05 4272696172 00000000 "
        "05 4365646172 00000000 01000000 0068e5cf8b010000 0100 "
        "01000000 01 02 0068e5cf8b010000 06 010078 0400f09f8cb2")
    files = m.files()
    require(files["mail.save"] == one, "wire vector")
    member = "member-P01.save"
    require(files[member] == b"PR27 1 " + before[member].replace(b" PR5 2 ", b" PR5 3 ", 1)
            .replace(b" 12345 2000 ", b" 12345 1975 ", 1), "payment vector")
    require(all(files[k] == v for k, v in before.items() if k != member), "uncharged peers")
    damaged = [one[:n] + bytes([one[n] ^ 1]) + one[n+1:] for n in (0, 4, 5, 20, 44, 56, 58, 62, 72, 76)]
    bad = [{**files, "mail.save": data} for data in [*damaged, one[:-1], one + b"!"]]
    bad.extend([{**files, member: before[member]}, {**files, "extra": b""}, before])
    for candidate in bad:
        try:
            check_files(m, candidate)
        except AssertionError:
            continue
        raise AssertionError("corruption missed")
    return len(bad)


def summary(m):
    final_state(m)
    return dict(sends=sum(m.game.values())-len(PLAYERS)*FUNDED, revision=m.rev, retained=len(m.flags()),
                inbox=sum(map(len, m.inbox.values())), sent=sum(map(len, m.sent.values())),
                unread=sum(map(m.unread, PLAYERS)), mail_sha256=sha256(m.mailbox()).hexdigest(),
                members_sha256=sha256(b"".join(m.member(p) for p in PLAYERS)).hexdigest(),
                group_sha256=sha256(m.files()["realm.save"]).hexdigest())


def native(binary, assets):
    require(sys.platform == "linux", "Linux only")
    app = Path(binary).resolve(strict=True), Path(assets).resolve(strict=True)
    require(app[0].is_file() and (app[1] / "style.css").is_file() and
            not (app[1] / "realm.save").exists(), "binary and assets only")
    with party.fixture() as save:
        m = Live(save)
        with party.server(app, save, ("party",)) as server:
            m.login(server)
            exercise(m)
        m.verify()
        with party.server(app, save, ("party",)) as restarted:
            m.login(restarted)
            m.folders()
            for p, i in ((A, 100), (B, 100), (C, 2), (B, 117)):
                m.read(p, i)
            for p, i in ((B, 2), (C, 1), (A, 52), (B, 51), (A, 107), (B, 107), (C, 100)):
                m.hidden(p, i)
            m.reject(m.clients[C].request("/mail/read/117"), 404, "NOT_FOUND")
            m.reject(m.clients[B].request("/mail/reply/100"), 400, "NOT_FRIENDS")
        m.verify()
        return summary(m), m.pages, m.refusals


def run(args):
    corruptions = self_test()
    reference = Forecast()
    exercise(reference)
    result = summary(reference)
    if args == ["--reference-only"]:
        return dict(result, mode="reference", corruptions=corruptions)
    actual, pages, refused = native(*args)
    require(actual == result, "reference mismatch")
    return dict(result, mode="http", corruptions=corruptions, pages=pages, refused=refused)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args != ["--reference-only"] and (len(args) != 2 or any(s.startswith("-") for s in args)):
        sys.exit("usage: mail_stress.py --reference-only | BINARY ASSETS")
    try:
        print(party.canonical(run(args)))
    except BaseException as exc:
        # Even parser, codec and helper errors may contain credentials or private text.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("mail_stress failed at lines " + ", ".join(lines))
