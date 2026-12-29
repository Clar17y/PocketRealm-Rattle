"""Private Linux party acceptance. Run with python3 -B friend_restart.py BINARY ASSETS.

Only the synthetic, fixed-clock save records contribute to the report. Operator
output, request headers, forms, response bodies and process details stay private.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import pbkdf2_hmac, sha256
from http.client import HTTPResponse
import json
import os
from pathlib import Path
import re
from secrets import token_bytes, token_hex
import select
import socket
from stat import S_ISREG
from struct import pack
import subprocess
import sys
from threading import Barrier
from time import monotonic, sleep
from unittest.mock import patch as replaced
from urllib.parse import urlencode

import arrival_restart as named
from artisan_restart import birth
from build_restart import player
from compare import BROWSER, canonical
from hunt_restart import patch
from lifecycle import FORM, NOW, fixture


NAMES = A, B, C = ("Alder", "Briar", "Cedar")
PARTY = ("party", *NAMES)
FRIEND = "/play/friend-"
HEX = r"[0-9a-f]{64}"


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def world(rev=0, *rows, pending=False, names=NAMES):
    raw = pack("<4sBQQIB", b"PRF1", pending, NOW, NOW, rev, len(names))
    for name in names:
        raw += bytes([len(name)]) + name.encode("ascii")
    raw += pack("<H", len(rows))
    for number, sender, receiver, kind in rows:
        raw += pack("<IBBBQ", number, sender, receiver, kind, NOW)
        if kind == 2:
            raw += pack("<Q", NOW)
    return raw


def campaign(name, strength=0):
    raw = birth().replace(named.FIRST.encode(), name.encode(), 1)
    if not strength:
        return raw
    outer, base = player(raw)
    # Named births have zero vitality, unlike legacy solo starters.
    stats = f"PR11 0 {strength} 0 0 0 0 0 ".encode("ascii")
    return outer + stats + patch(base, {0: 2, 23: 5-strength})


def corruptions():
    # One accepted relationship followed by a separate pending request.
    good = world(3, (1, 1, 2, 2), (3, 2, 3, 1))
    first = len(world())
    second = first + 23
    for offset, new in [
        (0, b"X"), (4, b"\x02"), (4, b"\x01"), (5, pack("<Q", NOW+1)),
        (13, pack("<Q", NOW+1)), (25, b"\x01"), (27, b"-"),
        (33, b"ALDER"), (first-2, b"\x03"), (first, b"\x00"),
        (first+4, b"\x00"), (first+5, b"\x01"), (first+5, b"\x04"),
        (first+15, pack("<Q", NOW-1)), (second, b"\x01"), (second, b"\x04"),
        (second+5, b"\x01"), (second+6, b"\x04"), (second+7, pack("<Q", NOW+1)),
    ]:
        yield good[:offset] + new + good[offset+len(new):]
    for end in (0, 4, 20, 25, first-1, first+14, second-1, len(good)-1):
        yield good[:end]
    yield good + b"\0"
    yield world(1, (1, 1, 2, 2))  # acceptance needs its own revision


def unfinished(path):
    """A copy that a running game is about to put in the place of a save. Only a killed game leaves one behind."""
    return path.name.startswith(".realm.save.tmp.") and Path("/proc", path.name.split(".")[4]).exists()


def snapshot(save, *, polling=False):
    """Every file beside the save. An unfinished copy is none of them and can be gone before it is read,
    so the folder is read again until the game has put it in its place."""
    end = monotonic() + 30
    while True:
        files = {}
        try:
            for path in save.parent.iterdir():
                if path.name == "copies":
                    require(path.is_dir() and not path.is_symlink() and path.stat().st_mode & 0o777 == 0o700, "private copies")
                    continue
                # A stopped writer can leave a copy. Keep it visible to storage
                # audits, but never treat it as a save while polling.
                if polling and re.fullmatch(r"\.realm\.save\.tmp\.[0-9]+\.[0-9]+", path.name):
                    continue
                if unfinished(path):
                    break
                st = path.lstat()
                require(S_ISREG(st.st_mode), "unexpected directory entry")
                files[path] = (st.st_ino, st.st_mtime_ns, path.read_bytes())
            else:
                return files
        except FileNotFoundError:
            pass
        require(monotonic() < end, "a copy stays unfinished")
        sleep(.001)


def member(save, name, names=NAMES):
    return save.with_name(f"member-P{names.index(name)+1:02}.save")


def accounts(data, group):
    """The password record of every member with an account, from the exact file of this group."""
    # Both files hold the time at which the group began.
    start = b"PRA1" + group[5:13]
    head = len(start)
    require(data.startswith(start) and len(data) > head, "account file header")
    count, rest, found = data[head], data[head+1:], {}
    for _ in range(count):
        size = rest[0] + 1
        name, flag = rest[1:size].decode("ascii"), rest[size]
        end = size + 1 + 52*flag
        require(flag in (0, 1) and len(rest) >= end, "account record")
        if flag:
            found[name] = rest[size+1:end]
        rest = rest[end:]
    require(found and not rest, "complete account file")
    return found


def enrolled(group):
    """An account file of this group with the usual password for everybody. Its single round makes each
    sign-in quick, for drivers that measure something else or have to be on time."""
    raw, rest = b"PRA1" + group[5:13] + group[25:26], group[26:]
    for _ in range(group[25]):
        size, salt = rest[0] + 1, token_bytes(16)
        raw += rest[:size] + b"\1" + pack("<I", 1) + salt + pbkdf2_hmac("sha256", PASSWORD.encode(), salt, 1)
        rest = rest[size:]
    return raw


def passwords(files, save):
    entry = files.pop(save.with_name("accounts.save"), None)
    return accounts(entry[2], files[save][2]) if entry else {}


def saves(save, *, polling=False):
    """Every other file. Passwords have random salts and their own check."""
    files = snapshot(save, polling=polling)
    passwords(files, save)
    return files


def records(save, group, strengths=None, names=NAMES):
    strengths = strengths or {}
    expected = {save: group}
    for name in names:
        expected[member(save, name, names)] = campaign(name, strengths.get(name, 0))
    files = snapshot(save)
    require(set(passwords(files, save)) <= set(names), "account owners")
    require({p: entry[2] for p, entry in files.items()} == expected, "complete save set")


@contextmanager
def guard(save, change=None, expected=None, *, added=None):
    before = snapshot(save)
    yield
    after = snapshot(save)
    # A first sign-in adds an account. It never touches an older one.
    require(passwords(before, save).items() <= passwords(after, save).items(), "changed account")
    for name, raw in (added or {}).items():
        path = save.with_name(name)
        require(path not in before and after.pop(path)[2] == raw, "exact new file")
    if change is not None:
        old = before.pop(change)
        new = after.pop(change)
        # A function decides when a part of the record is checked elsewhere.
        choices = expected if isinstance(expected, tuple) else (expected,)
        exact = expected(new[2]) if callable(expected) else new[2] in choices
        require(old[0] != new[0] and exact, "atomic replacement and exact record")
    require(before == after, "unrelated or refused write")


# A driver that reads the error output puts an open file here.
ERRORS = subprocess.DEVNULL


@contextmanager
def process(app, save, args):
    binary, assets = app
    proc = subprocess.Popen(
        [binary, save.parent, assets, "0", str(NOW), *args], cwd=save.parent, env={},
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=ERRORS,
    )
    try:
        yield proc
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)


def refused(app, save, args=PARTY):
    before = snapshot(save)
    with process(app, save, args) as proc:
        require(proc.wait(timeout=5) == 1 and not proc.stdout.read(1), "refusal before serving")
    require(snapshot(save) == before, "refused start without a write")


def line(pipe):
    # No buffered read-ahead across the URL and the following invitation lines.
    # A game that ends closes the pipe, so only a busy machine waits this long.
    end = monotonic() + 30
    data = bytearray()
    while len(data) < 128 and select.select([pipe], [], [], max(0, end-monotonic()))[0]:
        ch = os.read(pipe.fileno(), 1)
        if ch == b"\n":
            return data.decode("ascii")
        if not ch:
            raise AssertionError("the game ended without an operator line")
        data.extend(ch)
    raise AssertionError("missing operator line")


# A sign-in takes its time on purpose, and more of it on a busy machine.
SLOW = 60
PASSWORD = "T-" + token_hex(8)
LOGIN = [("/login", ["name", "password"])]


class Server:
    def __init__(self, proc, names, registered=()):
        self.proc = proc
        url = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/", line(proc.stdout))
        require(url and int(url[1]) <= 65535, "loopback announcement")
        self.port = int(url[1])
        self.codes = {}
        self.seen = set()
        self.scope = None
        self.registered = set(registered)
        for name in names:
            if name in self.registered:
                continue
            invite = re.fullmatch(f"Invite {name} ({HEX})", line(self.proc.stdout))
            require(invite and invite[1] not in self.seen, "fresh ordered invitation")
            self.codes[name] = invite[1]
            self.seen.add(invite[1])
        host = re.fullmatch(f"Host ({HEX})", line(self.proc.stdout))
        require(host and host[1] not in self.seen, "code of the host after the invitations")
        self.host = host[1]
        self.seen.add(host[1])

    def submit(self, path, **fields):
        return frame(self.port, path, fields, timeout=SLOW)

    def register(self, name, code, password=PASSWORD):
        return self.submit("/register", name=name, code=code, password=password, confirm=password)

    def enter(self, name, rev=1):
        """Register once or sign in, then open the game that the reply leads to."""
        if name in self.registered:
            moved = self.submit("/login", name=name, password=PASSWORD)
        else:
            moved = self.register(name, self.codes[name])
        require(moved[0] == 303 and not moved[2], "empty redirect after the form")
        self.registered.add(name)
        scope, cookie = session(moved[1])
        require(self.scope in (None, scope), "one world per server")
        self.scope = scope
        client = Client(self.port, name, scope, cookie, rev)
        require(moved[1]["Location"] == client.base+"/", "own game")
        reply = client.request("/")
        page = client.page(reply)
        require(client.base+"/friends" in page.links and
                any(path == client.base+"/logout" for path, _ in page.forms), "account navigation")
        require(all(secret not in page.html for secret in (cookie.split("=")[1], PASSWORD, *self.seen)),
                "private credentials")
        return client, reply, page

    def login(self, name, rev=1):
        return self.enter(name, rev)[0]


@contextmanager
def server(app, save, args=PARTY, names=NAMES, known=None):
    # A benchmark tells who has an account, so that no file is read in its time.
    if known is None:
        known = passwords(snapshot(save), save)
    with process(app, save, args) as proc:
        yield Server(proc, names, known)


def front(port):
    """The sign-in page. The printed address leads to it."""
    moved = frame(port, "/")
    require(moved[0] == 303 and "Set-Cookie" not in moved[1], "start redirect")
    return frame(port, moved[1]["Location"])


def frame(port, path, form=None, *, cookie=None, extra=(), origin="same", abandon=False, timeout=5):
    # lifecycle.frame with response headers retained and explicit cookie handling.
    host = f"127.0.0.1:{port}"
    method = "GET" if form is None else "POST"
    headers = [f"{method} {path} HTTP/1.1", f"Host: {host}", "Connection: close", *extra]
    if cookie:
        headers.append("Cookie: " + "; ".join((cookie, *BROWSER.values())))
    body = ""
    if form is not None:
        body = urlencode(form)
        headers.extend([f"Content-Type: {FORM}", f"Content-Length: {len(body)}"])
        if origin is not None:
            headers.append("Origin: " + ("http://" + host if origin == "same" else origin))
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as sock:
        sock.sendall(("\r\n".join(headers) + "\r\n\r\n" + body).encode("ascii"))
        if abandon:
            sock.shutdown(socket.SHUT_WR)
            return
        with HTTPResponse(sock) as response:
            response.begin()
            require(response.getheader("Connection") == "close" and
                    response.getheader("Cache-Control") == "no-store", "response headers")
            return response.status, response.headers, response.read()


def session(headers, clear=False):
    values = headers.get_all("Set-Cookie", [])
    require(len(values) == 1, "single cookie")
    pair, *attrs = [field.strip() for field in values[0].split(";")]
    match = re.fullmatch(r"pr_session_([a-f0-9]{32})=(.*)", pair)
    require(match and (not match[2] if clear else re.fullmatch(HEX, match[2])), "session syntax")
    scope = f"/w/{match[1]}/"
    age = 0 if clear else 31*24*3600
    require(sorted(attrs) == sorted(["HttpOnly", "SameSite=Strict", f"Path={scope}", f"Max-Age={age}"]),
            "cookie scope and lifetime")
    return scope, pair


def expect(reply, status, code=None):
    actual, headers, body = reply
    require(actual in (status if isinstance(status, tuple) else (status,)), "HTTP status")
    if actual != 200:
        require("Set-Cookie" not in headers, "refusal changed session")
    if code:
        require(re.search(rb"\b" + code.encode() + rb"\b", body), "service refusal")
    return body


class Client:
    def __init__(self, port, name, scope, cookie, rev):
        self.port = port
        self.name = name
        self.base = scope + "c/" + name
        self.cookie = cookie
        self.rev = rev
        self.csrf = None

    def request(self, path, form=None, **options):
        return frame(self.port, self.base+path, form, cookie=self.cookie, **options)

    def fields(self, rev=None, **values):
        fields = dict(csrf=self.csrf, player=self.name)
        if rev is not None:
            fields["rev"] = rev
        return dict(fields, **values)

    def page(self, reply, social=None, saved=False):
        body = expect(reply, 200)
        require(reply[1].get_content_type() == "text/html", "HTML page")
        page = named.Page(body.decode())
        require(page.forms and all(link.startswith((self.base+"/", "#")) for link in page.links),
                "scoped navigation")
        if social is None:
            require(re.findall(r"<span>Save (\d+)</span>", page.html) == [str(self.rev)], "game revision")
        else:
            require(page.values(self.base+FRIEND+"search", "rev") == [str(social)], "search form")
            require("revision" not in page.html, "no word of the program")
        if saved:
            require('role="status"' in page.html, "action notice")
        for action, controls in page.forms:
            require(action.startswith(self.base+"/play/") or action == self.base+"/logout", "scoped action")
            if self.csrf is None:
                self.csrf = controls[0]["value"]
                require(re.fullmatch(HEX, self.csrf) and self.csrf != self.cookie.split("=")[1],
                        "independent form token")
            keys = [c["name"] for c in controls]
            hidden = [("csrf", self.csrf), ("player", self.name)]
            if action == self.base+"/logout":
                require(len(keys) == 2, "logout fields")
            else:
                is_friend = action.startswith(self.base+FRIEND)
                if is_friend:
                    key = "query" if action.endswith("-search") else "target"
                    require(keys[3:] == [key], "social action fields")
                hidden.append(("rev", str(social if is_friend else self.rev)))
            require([(c["name"], c.get("value")) for c in controls[:len(hidden)]
                     if c.get("type") == "hidden"] == hidden, "ordered hidden fields")
            require(not set(keys[len(hidden):]).intersection(("csrf", "player", "rev")), "duplicate scope")
        return page

    def friends(self, rev):
        return self.page(self.request("/friends"), rev)

    def action(self, op, rev, target, **options):
        return self.request(FRIEND+op, self.fields(rev, target=target), **options)

    def api(self, path):
        reply = self.request("/api/v1/"+path)
        require(reply[1].get_content_type() == "application/json", "API media type")
        return json.loads(expect(reply, 200))

    def stats(self, points):
        data = self.api("player/attributes")
        require(data["attributePoints"] == 5-points and data["attributes"]["strength"] == points,
                "personal attributes")


def access(server, a, b):
    port = server.port
    spend = "/play/allocate"
    form = a.fields(1, attribute=1, points=5)
    for path in ("/", "/friends", "/api/v1/turns", "/quests"):
        expect(frame(port, a.base+path), 403)
        expect(frame(port, b.base+path, cookie=a.cookie), 403)
    for path in ("/characters", "/api/v1/hp", "/friends", "/c/"+A+"/", "/realm.save"):
        expect(frame(port, path, cookie=a.cookie), 403)
    expect(frame(port, "/play/create", dict(name=C), cookie=a.cookie), 403)
    expect(frame(port, a.base+spend, form), 403)
    expect(frame(port, b.base+spend, form, cookie=a.cookie), 403)
    expect(a.request("/no-such-page"), (400, 404))
    expect(a.request(spend, dict(form, player=B)), 400, "WRONG_CHARACTER")
    expect(a.request(spend, dict(form, csrf=b.csrf)), 403)
    expect(a.request(spend, list(form.items())[1:]), 403)
    expect(a.request(spend, [*form.items(), ("csrf", a.csrf)]), 403)
    expect(a.request(FRIEND+"send", dict(a.fields(0, target=2), csrf=b.csrf)), 403)
    for origin in (None, "null", "http://127.0.0.1"):
        expect(a.request(spend, form, origin=origin), 403)
    for header in ("Cookie: "+a.cookie, "Authorization: invalid", "Origin: null",
                   "Host: 127.0.0.1"):
        expect(a.request(spend, form, extra=[header]), (400, 403))
    expect(frame(port, a.base+spend, form, cookie=a.cookie+"; "+a.cookie), (400, 403))
    expect(frame(port, a.base+"/", cookie=a.cookie[:-1]), (400, 403))
    a.page(a.request("/"))
    require(a.api("turns")["currentTurns"] == 64800 and a.api("hp")["currentHp"] == 100 and
            a.api("resources")["stamina"]["current"] == 100, "birth APIs")
    quests = a.page(a.request("/quests"))
    require(any(path == a.base+"/play/quest-open" for path, _ in quests.forms), "quest form")
    sheet = a.page(a.request("/character"))
    require("1" in sheet.values(a.base+spend, "attribute"), "allocation offered")


def clients(server):
    port = server.port
    page = named.Page(expect(front(port), 200).decode())
    require([(path, [c["name"] for c in fields]) for path, fields in page.forms] == LOGIN, "public login")
    require(expect(frame(port, "/style.css"), 200), "public stylesheet")
    code = server.codes[A]
    expect(server.register(B, code), 400)
    first = server.login(A)
    expect(server.register(A, code), 400)
    b = server.login(B)
    a = server.login(A)
    require(len({a.csrf, b.csrf, first.csrf}) == len({a.cookie, b.cookie, first.cookie}) == 3,
            "separate sessions")
    expect(a.request("/logout", first.fields()), 403)
    expect(first.request("/logout", first.fields()), 200)
    expect(first.request("/"), 403)
    access(server, a, b)
    out = b.request("/logout", b.fields())
    expect(out, 200)
    require(session(out[1], clear=True)[0] == server.scope, "logout scope")
    expect(b.request("/friends"), 403)
    a.friends(0)
    return a, server.login(B), server.login(C)


STRENGTH = {A: 5, B: 2}


def games(save, a, b, c):
    for who in (a, b):
        points = STRENGTH[who.name]
        fields = who.fields(1, attribute=1, points=points)
        with guard(save, member(save, who.name), campaign(who.name, points)):
            result = who.request("/play/allocate", fields)
            who.rev += 1
            who.page(result)
        with guard(save):
            expect(who.request("/play/allocate", fields), 409, "STALE_FORM")
            who.friends(0)
            a.stats(5)
            b.stats(0 if who is a else 2)
            c.stats(0)
    records(save, world(), STRENGTH)


def offered(client, page, op, target):
    return str(target) in page.values(client.base+FRIEND+op, "target")


def search(client, rev, query, target=None):
    page = client.page(client.request(FRIEND+"search", client.fields(rev, query=query)), rev)
    matches = page.values(client.base+FRIEND+"send", "target")
    require(matches == ([] if target is None else [str(target)]), "search results")
    if target is not None:
        require(NAMES[target-1] in page.html, "matched name")
    else:
        require("No matching player" in page.html, "empty search")
    return page


def change(save, client, op, rev, target, *rows):
    with guard(save, save, world(rev+1, *rows)):
        return client.page(client.action(op, rev, target), rev+1, saved=True)


def relationships(save, a, b, c):
    with guard(save):
        search(a, 0, "rIa", 2)
        search(a, 0, "ldE")
        search(a, 0, "X"*32)
        search(a, 0, "C", 3)
        for invalid in ("", "X"*33, "a-b"):
            expect(a.request(FRIEND+"search", a.fields(0, query=invalid)), 400)
        expect(a.action("send", 0, 1), 400, "SELF_REQUEST")
        expect(a.action("send", 0, 4), 404, "NOT_FOUND")
    pending = change(save, a, "send", 0, 2, (1, 1, 2, 1))
    with guard(save):
        incoming = b.friends(1)
        require(offered(a, pending, "decline", 1) and not offered(a, pending, "accept", 1)
                and offered(b, incoming, "accept", 1) and offered(b, incoming, "decline", 1),
                "request roles")
        expect(a.action("send", 0, 2), 409, "STALE_FORM")
        expect(b.action("send", 1, 1), 400, "ALREADY_PENDING")
        expect(a.action("accept", 1, 1), 404, "NOT_FOUND")
        expect(c.action("decline", 1, 1), 404, "NOT_FOUND")
    accepted = change(save, b, "accept", 1, 1, (1, 1, 2, 2))
    with guard(save):
        require(offered(b, accepted, "remove", 1) and offered(a, a.friends(2), "remove", 1),
                "mutual friendship")
        expect(b.action("decline", 1, 1), 409, "STALE_FORM")
        expect(c.action("remove", 2, 1), 404, "NOT_FOUND")
        expect(a.action("send", 2, 2), 400, "ALREADY_FRIENDS")
    change(save, a, "remove", 2, 1)
    change(save, a, "send", 3, 2, (4, 1, 2, 1))
    with guard(save):
        expect(b.action("accept", 4, 1), 404, "NOT_FOUND")
    change(save, b, "decline", 4, 4)
    change(save, b, "send", 5, 1, (6, 2, 1, 1))
    change(save, b, "decline", 6, 6)
    change(save, a, "send", 7, 2, (8, 1, 2, 1))
    block = (9, 2, 1, 3)
    reverse = (11, 1, 2, 3)
    change(save, b, "block", 8, 1, block)
    again = change(save, b, "block", 9, 1, block)
    with guard(save):
        require(offered(b, again, "unblock", 9), "stable block ID")
        require(B not in search(a, 10, "rIa").html, "hidden blocker")
        found = b.page(b.request(FRIEND+"search", b.fields(10, query="ldE")), 10)
        require("You blocked this player" in found.html, "blocker can find blocked account")
        search(c, 10, "rIa", 2)
        expect(b.action("accept", 10, 8), 404, "NOT_FOUND")
        expect(a.action("send", 10, 2), 400, "BLOCKED")
        expect(a.action("unblock", 10, 9), 404, "NOT_FOUND")
    change(save, a, "block", 10, 2, block, reverse)
    change(save, b, "unblock", 11, 9, reverse)
    with guard(save):
        require(A not in search(b, 12, "ldE").html, "reverse block survives")
        expect(b.action("send", 12, 1), 400, "BLOCKED")
    change(save, a, "unblock", 12, 11)
    with guard(save):
        search(b, 13, "ldE", 1)
        a.stats(5)
        b.stats(2)


FINAL = world(17, (16, 1, 3, 2))


def delivery(save, a, b, c):
    gate = Barrier(2, timeout=5)

    def send(client):
        gate.wait()
        return client.action("send", 13, 2 if client is a else 1)

    clients = (a, b)
    outcomes = (world(14, (14, 1, 2, 1)), world(14, (14, 2, 1, 1)))
    with guard(save, save, outcomes), ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(send, clients))
        statuses = [reply[0] for reply in replies]
        require(sorted(statuses) == [200, 409], "one committed request")
        winner = statuses.index(200)
        clients[winner].page(replies[winner], 14, saved=True)
        expect(replies[1-winner], 409, "STALE_FORM")
        require(save.read_bytes() == outcomes[winner], "winner agrees with disk")
    # Either participant can retire that request. Both outcomes converge here.
    change(save, a, "decline", 14, 14)
    with guard(save, save, world(16, (16, 1, 3, 1))):
        # Nothing has ever changed between these two, so their first page is still good.
        a.action("send", 0, 3, abandon=True)
        deadline = monotonic()+5
        while save.read_bytes() == world(15):
            require(monotonic() < deadline, "unread action did not commit")
            sleep(.01)
        require(offered(c, c.friends(16), "accept", 16), "durable after lost reply")
    with guard(save):
        for rev in (0, 15):
            expect(a.action("send", rev, 3), 409, "STALE_FORM")
    change(save, c, "accept", 16, 16, (16, 1, 3, 2))
    records(save, FINAL, STRENGTH)


def failed_replacement(app):
    with fixture() as save, server(app, save) as live:
        client = live.login(A)
        other = live.login(B)
        file = member(save, A)
        original = file.read_bytes()
        file.write_bytes(b"invalid")
        with guard(save):
            expect(live.submit("/login", name=A, password=PASSWORD), 503)
            other.page(other.request("/"))
        file.write_bytes(original)
        with guard(save):
            client.page(client.request("/"))
            again = live.login(A)
            again.page(again.request("/"))
            client.page(client.request("/"))
            other.page(other.request("/"))


def restart(app):
    with fixture() as save:
        require(save.parent.stat().st_mode & 0o777 == 0o700, "private directory")
        with server(app, save) as live:
            records(save, world())
            refused(app, save)
            with guard(save):
                a, b, c = clients(live)
            games(save, a, b, c)
            relationships(save, a, b, c)
            delivery(save, a, b, c)
        refused(app, save, ())
        refused(app, save, ("party", B, A, C))
        with guard(save), server(app, save, ("party",)) as resumed:
            require(live.seen.isdisjoint(resumed.seen), "fresh startup invitations")
            for old in (a, b, c):
                expect(frame(resumed.port, old.base+"/", cookie=old.cookie), 403)
                expect(resumed.register(old.name, live.codes[old.name]), 400)
            new = resumed.login(A, 2)
            require(live.scope != resumed.scope, "fresh world URL")
            expect(frame(resumed.port, a.base+"/", cookie=new.cookie), 403)
            expect(frame(resumed.port, new.base+"/", cookie=a.cookie), 403)
            expect(new.request(FRIEND+"remove", a.fields(17, target=16)), 403)
            require(offered(new, new.friends(17), "remove", 16), "reloaded relationship")
            new.stats(5)
            resumed.login(B, 2).stats(2)
            resumed.login(C).stats(0)
            records(save, FINAL, STRENGTH)
        with server(app, save) as current:
            with guard(save):
                client = current.login(A, 2)
                client.friends(17)
            # A valid competing graph of identical length and revision defeats
            # a check that only compares metadata or the revision number.
            competing = world(17, (16, 2, 3, 2))
            save.write_bytes(competing)
            with guard(save):
                expect(client.action("remove", 17, 16), 503, "SAVE_CONFLICT")
                require(current.proc.wait(timeout=5) == 1, "stop on conflict")
        with guard(save), server(app, save) as reopened:
            other = reopened.login(B, 2)
            require(offered(other, other.friends(17), "remove", 16), "surviving external graph")
            records(save, competing, STRENGTH)


def storage(app, bad):
    large = tuple(f"Test_{i}" for i in range(64))
    small = ("A_1", "Z"*32)
    for names in ((), (A,), (A, A.lower()), (A, "AB"), (A, "X"*33), (A, "a-b"), (*large, A)):
        with fixture() as save:
            refused(app, save, ("party", *names))
    for names in (small, large):
        with fixture() as save, server(app, save, ("party", *names), names):
            records(save, world(names=names), names=names)
    with fixture() as save:
        save.parent.chmod(0o750)
        try:
            refused(app, save)
        finally:
            save.parent.chmod(0o700)
    with fixture(named.ROOT) as save:
        refused(app, save)
    # A missing social record must never turn these into unsigned solo games.
    with fixture() as save:
        member(save, A).write_bytes(campaign(A))
        refused(app, save, ("wounded",))
        refused(app, save)
    with fixture() as save:
        named.sibling(save, A).write_bytes(campaign(A))
        refused(app, save)
    with fixture(world(pending=True)) as save:
        # A partially completed birth must neither reset an advanced member
        # nor write missing members before validating the remaining files.
        last = member(save, C)
        last.write_bytes(campaign(C, 1))
        refused(app, save)
        last.write_bytes(campaign(C))
        previous = last.stat()
        with server(app, save, ("party",)):
            records(save, world())
            require(last.stat().st_ino == previous.st_ino and last.stat().st_mtime_ns == previous.st_mtime_ns,
                    "preserve completed birth")
        with guard(save), server(app, save):
            records(save, world())
        extra = save.with_name("member-P04.save")
        extra.write_bytes(campaign("Extra"))
        refused(app, save)
        extra.unlink()
        last.unlink()
        refused(app, save)
        last.write_bytes(campaign(A))
        refused(app, save)
        last.write_bytes(campaign(C))
        # Positive counterpart to the damaged graph, with both row widths.
        good = world(3, (1, 1, 2, 2), (3, 2, 3, 1))
        save.write_bytes(good)
        with guard(save), server(app, save):
            records(save, good)
        # With no names repeated at launch the member files still anchor
        # numeric account slots. A swapped roster cannot transfer an edge.
        save.write_bytes(world(3, (1, 1, 2, 2), (3, 2, 3, 1), names=(C, B, A)))
        refused(app, save, ("party",))
        for raw in bad:
            save.write_bytes(raw)
            refused(app, save)


def test_polling_snapshot():
    with fixture(b"stable") as save:
        copy = save.with_name(".realm.save.tmp.99999999.0")
        copy.write_bytes(b"partial")
        gone = save.with_name("member-P02.save")
        gone.write_bytes(b"old")
        read = Path.read_bytes

        def disappear(path):
            if path == gone:
                gone.unlink()
            return read(path)

        with replaced.object(Path, "read_bytes", disappear):
            files = saves(save, polling=True)
        require(set(files) == {save} and files[save][2] == b"stable", "retry without unfinished copies")
        require(copy in saves(save), "storage checks still see abandoned files")


def run(binary, assets):
    test_polling_snapshot()
    app = binary.resolve(), assets.resolve()
    bad = list(corruptions())
    require(len(bad) == len(set(bad)), "distinct damaged records")
    restart(app)
    failed_replacement(app)
    storage(app, bad)
    games = b"".join(campaign(n, STRENGTH.get(n, 0)) for n in NAMES)
    return dict(players=len(NAMES), gameChanges=len(STRENGTH), socialChanges=17,
                races=1, lostReplies=1, conflicts=1, corruptions=len(bad)+1, failedEnrollments=1,
                world_sha256=sha256(FINAL).hexdigest(), members_sha256=sha256(games).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: friend_restart.py BINARY ASSETS")
    try:
        print(canonical(run(Path(sys.argv[1]), Path(sys.argv[2]))))
    except Exception as exc:
        # Neither HTTP parser exceptions nor legacy assertion helpers are
        # guaranteed to redact input. Report only locations in this file.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("friend_restart failed at lines " + ", ".join(lines))
