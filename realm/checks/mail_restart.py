"""Offline mail forecasts or Linux private-party checks. Run with python3 -B.

Use --reference-only --game ../turns-lab or BINARY ASSETS [--game PATH].
All fixtures are synthetic. Never print responses, sessions, text or save bytes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
from struct import pack
import subprocess
import sys
from threading import Barrier
from time import monotonic, sleep
from typing import NamedTuple
from unittest.mock import patch as replaced

import friend_restart as party
from chat_records import forest_home
from friend_restart import A, B, C, NAMES, NOW, canonical, expect, fixture, guard, require, world
from build_restart import player
from hunt_restart import patch
from lifecycle import HERO, encode, instance, request

MAIL = "mail.save"
GROUP = "realm.save"
ALDER, BRIAR, CEDAR = MEMBERS = tuple(f"member-P{i:02}.save" for i in (1, 2, 3))
SEND, OPEN, DELETE = ("/play/mail-" + op for op in ("send", "open", "delete"))
INITIAL = world(2, (1, 1, 2, 2))
REJOINED = world(9, (8, 1, 2, 2))


class Letter(NamedTuple):
    id: int
    actor: int
    target: int
    flags: int
    subject: str
    body: str


FIRST = Letter(1, 1, 2, 6, 'Orion7 <star> & "月"', 'River8 <note> & 海 🌱')
REPLY = Letter(3, 2, 1, 6, "Re: " + FIRST.subject, "Grove9 & 雪")
LAST = Letter(9, 1, 2, 6, "Leaf4", "Hill5")
PRIVATE = ("Orion7", "River8", "Grove9", "Leaf4", "Hill5")



# Revision one must be an exact birth. The supplied gold predates our first action.
FUNDED = 2


def funded(name, gold, rev=FUNDED, last=0, strength=0):
    outer, base = player(party.campaign(name, strength))
    tag = f"PR27 {last} ".encode() if last else b""
    return tag + outer + patch(base, {0: rev, 21: gold})


def text_bytes(value):
    raw = value.encode()
    return pack("<H", len(raw)) + raw


def mailbox(rev, issued, rows, pending=None, names=NAMES):
    """Encode prior state plus optional (social revision, letter, prior sender bytes)."""
    require(len(issued) == len(names), "roster width")
    raw = pack("<4sBQB", b"PRM1", pending is not None, NOW, len(names))
    for name, last in zip(names, issued):
        raw += bytes([len(name)]) + name.encode("ascii") + pack("<I", last)
    raw += pack("<IQH", rev, NOW, len(rows))
    for row in rows:
        raw += pack("<IBBQB", row.id, row.actor, row.target, NOW, row.flags)
        raw += text_bytes(row.subject) + text_bytes(row.body)
    if pending:
        social, row, prior = pending
        raw += pack("<IBBQ", social, row.actor, row.target, NOW)
        raw += text_bytes(row.subject) + text_bytes(row.body) + pack("<I", len(prior)) + prior
    return raw


# Explicit checkpoints, indexed by mail revision. Reads/deletes use up IDs.
READ = FIRST._replace(flags=7)
ANSWER = REPLY._replace(flags=7)
ROWS = ((), (FIRST,), (READ,), (READ, REPLY), (READ, ANSWER),
        (READ._replace(flags=5), ANSWER), (ANSWER,), (ANSWER._replace(flags=3),), (), (LAST,))


def issued(rev):
    return (9 if rev >= 9 else int(rev >= 1), 3 if rev >= 3 else 0, 0)


def files(rev, *, group=None, allocated=False):
    a, b, _ = issued(rev)
    sends = int(a > 0) + int(a == 9)
    result = {
        GROUP: group if group is not None else INITIAL if rev < 3 else REJOINED,
        ALDER: funded(A, 50-25*sends, FUNDED+sends+allocated, a, int(allocated)),
        BRIAR: funded(B, 25-25*bool(b), FUNDED+bool(b), b),
        CEDAR: party.campaign(C),
    }
    if rev:
        result[MAIL] = mailbox(rev, issued(rev), ROWS[rev])
    return result


def interrupted(row, paid):
    rev = row.id-1
    key = MEMBERS[row.actor-1]
    before = files(rev, group=INITIAL if not rev else REJOINED)
    decision = (2 if not rev else 9, row, before[key])
    before[MAIL] = mailbox(rev, issued(rev), ROWS[rev], decision)
    if paid:
        before[key] = files(row.id)[key]
    return before


def damaged():
    # Start from known positive controls. Each root must fail before announcing a port.
    stable = files(3)
    prior = interrupted(REPLY, False)
    paid = interrupted(REPLY, True)
    for state, key in ((paid, MAIL), (prior, BRIAR), (paid, CEDAR)):
        yield {k: v for k, v in state.items() if k != key}
    yield stable | {BRIAR: files(2)[BRIAR]}
    yield files(8) | {ALDER: funded(A, 25, FUNDED+1)}
    yield files(0) | {ALDER: files(1)[ALDER]}
    yield files(9) | {MAIL: files(8)[MAIL]}
    # Even a legitimate later attribute spend is a third actor version.
    yield interrupted(LAST, True) | {ALDER: files(9, allocated=True)[ALDER]}
    yield prior | {BRIAR: funded(B, 24)}
    yield paid | {BRIAR: funded(B, 1, FUNDED+1, 3)}
    yield prior | {BRIAR: prior[ALDER]}
    yield paid | {GROUP: INITIAL}
    yield prior | {GROUP: world(9)}
    for state in (stable, prior):
        yield state | {GROUP: world(9, (8, 1, 2, 2), names=(B, A, C)),
                       ALDER: state[BRIAR], BRIAR: state[ALDER]}
        raw = state[MAIL]
        for bad in (raw[:4], raw[:-1], raw+b"\0", b"X"+raw[1:], raw[:4]+b"\2"+raw[5:],
                    raw[:5]+pack("<Q", NOW-1)+raw[13:], raw.replace(b"Alder", b"Cedar", 1)):
            yield state | {MAIL: bad}
    for row in (READ._replace(flags=8), READ._replace(flags=1), READ._replace(id=3),
                READ._replace(target=1), READ._replace(actor=0), READ._replace(subject="")):
        yield stable | {MAIL: mailbox(3, issued(3), (row, REPLY))}
    yield stable | {MAIL: stable[MAIL].replace(b"Orion", b"\xffrion")}
    yield stable | {MAIL: mailbox(3, (1, 2, 0), ROWS[3])}
    for row, sender in ((REPLY._replace(target=2), prior[BRIAR]),
                        (REPLY._replace(target=3), prior[BRIAR]),
                        (REPLY._replace(actor=0), prior[BRIAR]),
                        (REPLY._replace(body=""), prior[BRIAR]),
                        (REPLY, prior[CEDAR]), (REPLY, funded(B, 26))):
        yield prior | {MAIL: mailbox(2, issued(2), ROWS[2], (9, row, sender))}
    poor = funded(B, 24)
    yield prior | {BRIAR: poor, MAIL: mailbox(2, issued(2), ROWS[2], (9, REPLY, poor))}
    # Wrong social revision only, and an invalid prior length even with paid bytes on disk.
    prefix = len(mailbox(2, issued(2), ROWS[2]))
    raw = paid[MAIL]
    yield paid | {MAIL: raw[:prefix]+pack("<I", 8)+raw[prefix+4:]}
    start = len(raw)-len(prior[BRIAR])
    yield paid | {MAIL: raw[:start-4]+pack("<I", 65537)+raw[start:]}


def reference(game, bad):
    result = subprocess.run(
        ["node", Path(__file__).with_name("mail-plans.mjs"), game],
        input=canonical(dict(at=NOW, states=ROWS)).encode(), capture_output=True, timeout=30,
    )
    require(result.returncode == 0 and result.stdout.strip() == str(len(ROWS)).encode(),
            "original service checkpoints")
    stable = [files(i) for i in range(len(ROWS))]
    decisions = [interrupted(r, paid) for r in (FIRST, REPLY, LAST) for paid in (False, True)]
    good = stable + decisions + [files(rev, allocated=True) for rev in (8, 9)]
    digest = sha256()
    seen = set()
    for state in good + bad:
        key = tuple(sorted(state.items()))
        require(key not in seen, "distinct fixture")
        seen.add(key)
        for name, raw in key:
            digest.update(text_bytes(name) + pack("<I", len(raw)) + raw)
    for row in (FIRST, REPLY, LAST):
        prior = files(row.id-1, group=INITIAL if row == FIRST else REJOINED)
        after = stable[row.id]
        sender = MEMBERS[row.actor-1]
        require([k for k in MEMBERS if prior[k] != after[k]] == [sender], "one sender")
        require(prior[GROUP] == after[GROUP], "unchanged social graph")
        x, y = (list(map(int, player(s[sender])[1].split()[1:])) for s in (prior, after))
        x[0] += 1
        x[21] -= 25
        require(x == y and y[21] >= 0, "fixed time debit")
        before, paid = interrupted(row, False), interrupted(row, True)
        require(before == prior | {MAIL: paid[MAIL]} and paid == after | {MAIL: before[MAIL]},
                "only one payment between decisions")
        require(paid[MAIL].endswith(prior[sender]), "prior preserved")
    return dict(checkpoints=len(stable), recoveries=len(decisions), damaged=len(bad),
                saves_sha256=digest.hexdigest(), http=False)


@contextmanager
def root(records):
    with fixture() as save:
        for name, raw in records.items():
            save.with_name(name).write_bytes(raw)
        yield save


def verify(save, expected):
    require({path.name: info[2] for path, info in party.saves(save).items()} == expected,
            "exact directory")


@contextmanager
def commit(save, expected):
    before = party.saves(save)
    yield
    after = party.saves(save)
    verify(save, expected)
    for path, old in before.items():
        if old[2] == expected[path.name]:
            require(after[path] == old, "unrelated write")


def send_form(client, row, last=0):
    """Name the last letter this player sent. A letter can then be paid for only once."""
    return client.fields(last, to=row.target, subject=row.subject, body=row.body)


def copy_form(client, rev, number):
    """Name a letter as that player's page does. Only its recipient sees that it was read."""
    row = next(r for r in ROWS[rev] if r.id == number)
    return client.fields(int(client.name == NAMES[row.target-1] and row.flags & 1), id=number)


def deny(reply, status=404, code="NOT_FOUND"):
    raw = expect(reply, status, code)
    require(not any(s.encode() in raw for s in (*PRIVATE, "Mail sent")), "private refusal")


def stale(reply):
    deny(reply, 409, "STALE_FORM")


def unsent(client, form, code, status=400):
    """The writer gets a refused letter back with the reason, and nothing from any other letter."""
    html = expect(client.request(SEND, form), status, code).decode()
    require("This letter was not sent." in html and "Mail sent" not in html, "refusal")
    subject, body = (form[key].replace("\r\n", "\n") for key in ("subject", "body"))
    shown = re.search(r"<textarea[^>]*>(.*?)</textarea>", html, re.S)
    require(shown and unescape(shown[1]) == body, "message kept")
    view = party.named.Page(html)
    require(view.values(client.base+SEND, "subject") == [subject], "subject kept")
    require(not any(s in unescape(html) for s in PRIVATE if s not in subject+body), "private refusal")


def access(client, other, path, form):
    url = client.base+path
    for cookie in (None, other.cookie):
        deny(party.frame(client.port, url, form, cookie=cookie), 403, None)
    for bad in (list(form.items())[1:], dict(form, csrf=other.csrf)):
        deny(client.request(path, bad), 403, None)


def page(client, rev, response):
    html = expect(response, 200).decode()
    view = party.named.Page(html)
    require(all(link.startswith((client.base+"/", "#")) for link in view.links), "private links")
    require("<star>" not in html and "<note>" not in html, "escaped text")
    require(client.cookie.split("=")[1] not in html, "session isolation")
    actor = NAMES.index(client.name)+1
    incoming = [r for r in ROWS[rev] if r.target == actor and r.flags & 4]
    sent = [r for r in ROWS[rev] if r.actor == actor and r.flags & 2]
    unread = sum((r.flags & 1) == 0 for r in incoming)
    for label in (f"Inbox ({len(incoming)})", f"Sent ({len(sent)})", f">{unread} unread<"):
        require(label in html, "mail totals")
    if not incoming and not sent:
        require(not any(s in html for s in PRIVATE), "empty mail privacy")
    for path, fields in view.forms:
        hidden, tail = client.fields(), []
        if path == client.base+SEND:
            hidden, tail = client.fields(issued(rev)[actor-1]), ["to", "subject", "body"]
        elif path in (client.base+OPEN, client.base+DELETE):
            hidden = copy_form(client, rev, int(fields[-1]["value"]))
        else:
            require(path == client.base+"/logout", "form route")
        require([c["name"] for c in fields] == list(hidden)+tail, "ordered controls")
        for field, val in zip(fields, hidden.values()):
            require(field["type"] == "hidden" and field["value"] == str(val), "form scope")
    return view


def folder(client, rev, sent=False, response=None):
    if response is None:
        response = client.request("/mail/sent/1" if sent else "/mail")
    view = page(client, rev, response)
    actor = NAMES.index(client.name)+1
    if sent:
        rows = [r for r in reversed(ROWS[rev]) if r.actor == actor and r.flags & 2]
    else:
        rows = [r for r in reversed(ROWS[rev]) if r.target == actor and r.flags & 4]
    for path in (OPEN, DELETE):
        require(view.values(client.base+path, "id") == [str(r.id) for r in rows], "visible actions")
    for r in rows:
        peer = NAMES[(r.target if sent else r.actor)-1]
        require(r.subject in unescape(view.html) and peer in view.html and "Confirm delete" in view.html,
                "folder contents")
    require(all(r.body not in unescape(view.html) for r in ROWS[rev]), "no list bodies")
    if not rows:
        require(not any(s in view.html for s in PRIVATE), "empty folder privacy")


def read(client, rev, row, response=None, friends=True):
    if response is None:
        response = client.request(f"/mail/read/{row.id}")
    view = page(client, rev, response)
    require(all(s in unescape(view.html) for s in (row.subject, row.body, A, B)), "letter contents")
    require(view.values(client.base+DELETE, "id") == [str(row.id)], "delete own copy")
    allowed = friends and client.name == NAMES[row.target-1]
    require((client.base+f"/mail/reply/{row.id}" in view.links) == allowed, "reply offer")


def compose(client, rev, peer, reply=None):
    path = f"/mail/reply/{reply.id}" if reply else f"/mail/write/{peer}"
    view = page(client, rev, client.request(path))
    require(view.values(client.base+SEND, "subject") == [REPLY.subject if reply else ""], "reply prefix")
    require(re.findall(r'<option value="(\d+)"( selected)?>', view.html) == [(str(peer), " selected")]
            and "25 gold" in view.html, "friend and price")


def receipt(client, rev, response):
    folder(client, rev, True, response)
    require(b"Mail sent" in response[2] and b"25 gold" in response[2], "payment receipt")


def hidden(client, row):
    deny(client.request(f"/mail/read/{row.id}"))
    deny(client.request(f"/mail/reply/{row.id}"))
    for path in (OPEN, DELETE):
        for seen in (0, 1):
            deny(client.request(path, client.fields(seen, id=row.id)))


def others(client):
    """The pages of a player without letters. They have no mail forms, which mail_stress.py compares."""
    home = forest_home(expect(client.request("/"), 200))
    return [home, *(expect(client.request(path), 200) for path in ("/mail", "/mail/sent/1", "/mail/compose"))]


def relationships(save, a, b, draft):
    """Each send checks the friendship as it is now, not as it was when the draft was opened."""
    party.change(save, a, "remove", 2, 1)
    with guard(save):
        unsent(b, draft, "NOT_FRIENDS")
        deny(b.request("/mail/reply/1"), 400, "NOT_FRIENDS")
        read(b, 2, FIRST, friends=False)
    party.change(save, b, "send", 3, 1, (4, 2, 1, 1))
    with guard(save):
        unsent(b, draft, "NOT_FRIENDS")
    party.change(save, a, "accept", 4, 4, (4, 2, 1, 2))
    party.change(save, b, "block", 5, 1, (6, 2, 1, 3))
    with guard(save):
        for client, row, last in ((a, FIRST, 1), (b, REPLY, 0)):
            # A block removes the accepted edge. Friendship is checked first.
            unsent(client, send_form(client, row, last), "NOT_FRIENDS")
            deny(client.request(f"/mail/write/{row.target}"), 400, "NOT_FRIENDS")
            read(client, 2, FIRST, friends=False)
    party.change(save, b, "unblock", 6, 6)
    party.change(save, a, "send", 7, 2, (8, 1, 2, 1))
    party.change(save, b, "accept", 8, 8, (8, 1, 2, 2))
    verify(save, files(2, group=REJOINED))


def lifecycle(app):
    with root(files(0)) as save:
        with party.server(app, save) as live:
            with guard(save):
                a, c = live.login(A, FUNDED), live.login(C)
                require(a.base+"/mail/write/2" in a.friends(2).links, "write link")
                folder(a, 0)
                compose(a, 0, 2)
                quiet = others(c)
                form = send_form(a, FIRST)
                access(a, c, SEND, form)
                deny(a.request(SEND, dict(form, player=B)), 400, "WRONG_CHARACTER")
                stale(a.request(SEND, dict(form, rev=7)))
                for target, code in ((1, "SELF_MAIL"), (3, "NOT_FRIENDS")):
                    unsent(a, dict(form, to=target), code)
                unsent(a, dict(form, to=4), "NOT_FOUND", 404)
                for blank in ("subject", "body"):
                    unsent(a, dict(form, **{blank: " \r\n"}), "INVALID_LETTER")
                for extra in (("to", 3), ("rev", 0), ("game", FUNDED), ("social", 2)):
                    deny(a.request(SEND, [*form.items(), extra]), 400, "INVALID_FORM")
            # Recipient has never logged in. Browser whitespace is trimmed before storage.
            with commit(save, files(1)):
                receipt(a, 1, a.request(SEND, dict(form, subject="  "+FIRST.subject+"  ")))
                a.rev = FUNDED+1
            with guard(save):
                stale(a.request(SEND, form))
                # A second letter from an older page is not a second press of the button.
                unsent(a, dict(form, body="Two\r\nlines"), "STALE_FORM", 409)
                read(a, 1, FIRST, a.request(OPEN, copy_form(a, 1, 1)))
                deny(a.request("/mail/reply/1"))
                folder(c, 1)
                hidden(c, FIRST)
                require(others(c) == quiet, "another player's letter changed this player's pages")
        with party.server(app, save, ("party",)) as live:
            verify(save, files(1))
            with guard(save):
                b, c = live.login(B, FUNDED), live.login(C)
                deny(party.frame(live.port, a.base+"/mail/read/1", cookie=a.cookie), 403, None)
                a = live.login(A, FUNDED+1)
                folder(b, 1)
                deny(b.request("/mail/read/1"))
                deny(b.request("/mail/reply/1"))
                for cookie in (None, c.cookie):
                    deny(party.frame(live.port, b.base+"/mail/read/1", cookie=cookie), 403, None)
                quiet = others(c)
                sent = a.request("/mail/read/1")[2]
                opening = copy_form(b, 1, 1)
                for path in (OPEN, DELETE):
                    access(b, c, path, opening)
            with commit(save, files(2)):
                read(b, 2, FIRST, b.request(OPEN, opening))
            with guard(save):
                stale(b.request(OPEN, opening))
                require(a.request("/mail/read/1")[2] == sent and others(c) == quiet, "the first read is private")
                read(b, 2, FIRST, b.request(OPEN, copy_form(b, 2, 1)))
                for cookie in (None, c.cookie):
                    deny(party.frame(live.port, b.base+"/mail/read/1", cookie=cookie), 403, None)
                hidden(c, FIRST)
                compose(b, 2, 1, FIRST)
                draft = send_form(b, REPLY)
            relationships(save, a, b, draft)
            with guard(save):
                compose(b, 2, 1, FIRST)
            with commit(save, files(3)):
                receipt(b, 3, b.request(SEND, draft))
                b.rev = FUNDED+1
            with guard(save):
                folder(a, 3)
                hidden(c, REPLY)
                unsent(b, send_form(b, REPLY, 3), "INSUFFICIENT_GOLD")
            with commit(save, files(4)):
                read(a, 4, REPLY, a.request(OPEN, copy_form(a, 3, 3)))
            with guard(save):
                compose(a, 4, 2, REPLY)
            for rev, client, row in ((5, a, FIRST), (6, b, FIRST), (7, a, REPLY), (8, b, REPLY)):
                remove = copy_form(client, rev-1, row.id)
                with guard(save):
                    stale(client.request(DELETE, dict(remove, rev=1-remove["rev"])))
                with commit(save, files(rev)):
                    page(client, rev, client.request(DELETE, remove))
                with guard(save):
                    hidden(client, row)
                    folder(client, rev, client.name == NAMES[row.actor-1])
                    if rev in (5, 7):
                        read(b, rev, row)
                    else:
                        hidden(a, row)
        with party.server(app, save) as live:
            verify(save, files(8))
            a = live.login(A, FUNDED+1)
            draft = send_form(a, LAST, 1)
            with commit(save, files(8, allocated=True)):
                resp = a.request("/play/allocate", a.fields(FUNDED+1, attribute=1, points=1))
                a.rev = FUNDED+2
                a.page(resp)
            # The sender's own game has changed since this draft was made. It still goes out, and once.
            with commit(save, files(9, allocated=True)):
                receipt(a, 9, a.request(SEND, draft))
                a.rev = FUNDED+3
            with guard(save):
                stale(a.request(SEND, draft))
        with guard(save), party.server(app, save) as live:
            live.login(A, FUNDED+3).stats(1)
            folder(live.login(B, FUNDED+1), 9)


def retries(app, lost):
    with root(files(0)) as save:
        with party.server(app, save) as live:
            a = live.login(A, FUNDED)
            form = send_form(a, FIRST)
            with commit(save, files(1)):
                if lost:
                    a.request(SEND, form, abandon=True)
                    deadline = monotonic()+5
                    path = save.with_name(MAIL)
                    expected = files(1)[MAIL]
                    while not path.exists() or path.read_bytes() != expected:
                        require(monotonic() < deadline, "lost reply publication")
                        sleep(.01)
                else:
                    start = Barrier(2, timeout=5)

                    def submit(_):
                        start.wait()
                        return a.request(SEND, form)

                    with ThreadPoolExecutor(2) as workers:
                        results = sorted(workers.map(submit, range(2)), key=lambda r: r[0])
                    receipt(a, 1, results[0])
                    stale(results[1])
            with guard(save):
                stale(a.request(SEND, form))
        with guard(save), party.server(app, save) as live:
            again = live.login(A, FUNDED+1)
            stale(again.request(SEND, send_form(again, FIRST)))
            folder(live.login(B, FUNDED), 1)
            verify(save, files(1))


def recover(app, row, paid):
    prior = interrupted(row, paid)
    expected = files(row.id)
    with root(prior) as save:
        # An hour passes before the restart. The letter and its payment keep the time of the decision.
        with (commit(save, expected), replaced.object(party, "NOW", NOW+3_600_000),
              party.server(app, save, ("party",)) as live):
            verify(save, expected)
            with guard(save):
                sender = live.login(NAMES[row.actor-1], FUNDED + 1 + int(row == LAST))
                folder(sender, row.id, True)
                stale(sender.request(SEND, send_form(sender, row, issued(row.id-1)[row.actor-1])))
        with guard(save), party.server(app, save) as live:
            folder(live.login(NAMES[row.target-1], FUNDED + int(row != FIRST)), row.id)
            verify(save, expected)


def conflicts(app):
    # Same revision and length. Replace a directory entry after login, before the decision.
    for key, raw in ((MAIL, files(2)[MAIL].replace(b"Orion7", b"Comet7")),
                     (BRIAR, funded(B, 26)), (GROUP, world(2, (1, 1, 3, 2)))):
        with root(files(2)) as save, party.server(app, save) as live:
            b = live.login(B, FUNDED)
            require(len(raw) == len(save.with_name(key).read_bytes()), "equal length conflict")
            new = save.with_name("replacement")
            new.write_bytes(raw)
            new.replace(save.with_name(key))
            with guard(save):
                deny(b.request(SEND, send_form(b, REPLY)), 503, "SAVE_CONFLICT")
                require(live.proc.wait(timeout=5) == 1, "conflict fail-stop")


def compatibility(app):
    with fixture(encode(1, HERO)) as save, guard(save), instance(*app, save.parent, NOW) as (port, _):
        status, body = request(port, "/")
        require(status == 200 and b'href="/mail' not in body, "legacy solo")
        require(request(port, "/mail")[0] != 200, "party only")
    with root(files(0)) as save, guard(save), party.server(app, save, ("party",)) as live:
        folder(live.login(A, FUNDED), 0)
        verify(save, files(0))
    poor = files(0) | {ALDER: funded(A, 24)}
    with root(poor) as save, guard(save), party.server(app, save) as live:
        a = live.login(A, FUNDED)
        compose(a, 0, 2)
        unsent(a, send_form(a, FIRST), "INSUFFICIENT_GOLD")


def run(game, binary=None, assets=None):
    bad = list(damaged())
    result = reference(game, bad)
    if binary is None:
        return result
    app = binary.resolve(), assets.resolve()
    compatibility(app)
    lifecycle(app)
    for lost in (False, True):
        retries(app, lost)
    for row in (FIRST, REPLY, LAST):
        for paid in (False, True):
            recover(app, row, paid)
    for index, state in enumerate(bad):
        try:
            with root(state) as save:
                party.refused(app, save, ("party",))
        except Exception:
            raise SystemExit(f"mail_restart damaged root {index+1}") from None
    conflicts(app)
    return dict(result, http=True, lostReplies=1, races=1, conflicts=3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--game", type=Path, default=Path(__file__).resolve().parents[2] / "game")
    parser.add_argument("binary", type=Path, nargs="?")
    parser.add_argument("assets", type=Path, nargs="?")
    args = parser.parse_args()
    if (args.binary is None) != args.reference_only or (args.assets is None) != args.reference_only:
        parser.error("supply BINARY ASSETS or --reference-only")
    try:
        print(canonical(run(args.game, args.binary, args.assets)))
    except Exception as exc:
        # Even parser and helper exception messages may contain private bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("mail_restart failed at lines " + ", ".join(lines))
