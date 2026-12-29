"""The desk of the host in private Linux games.

Run with python3 -B operations_restart.py BINARY ASSETS. Strangers and ordinary
members try everything that only the host may do. Each decision of the host is
also killed before every file that it replaces, and the next start must finish
it or leave nothing of it. All campaigns are synthetic. Never print responses,
codes, sessions, private texts or save bytes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from html import escape, unescape
from html.parser import HTMLParser
from http.client import HTTPException
import json
from pathlib import Path
import re
from struct import calcsize, pack, unpack_from
import sys
from threading import Barrier
from unittest.mock import patch as replaced

import friend_restart as party
from boss_restart import root
from boss_saves import BOSS_FILE, FIRST_WAIT, HERO, Save, decode, hunter, threshold
from compare import canonical
from controlled import controlled
from event_restart import EVENTS, HOUR, QUIET, WAIT, events_file
from friend_restart import A, B, C, HEX, NAMES, expect, frame, guard, require, world
from lifecycle import NOW

DESK, FILE, GROUP = "/host", "operations.save", "realm.save"
RESUME = ("party",)
DAY = 24 * HOUR
WHOLE = 2047  # Every zone is known.
REASON = 'Lost to a <bug> & "more" \u96ea'
SECRETS = set()
# The numbers of an entry by the kind of its decision.
DEEDS = {1: "I", 2: "I", 3: "I", 4: "15B", 5: "II", 6: "I", 7: "", 8: "I", 9: "Q", 10: "", 11: "", 12: "", 13: "", 14: "I",
         15: "III", 16: "III", 17: "I", 18: "III"}
KINDS = dict(turns=1, level=2, experience=3, skills=4, item=5, champion=6, zones=7, teleport=8, undo=9, ban=10, unban=11,
             pause=12, tokens=14, event=15, end=16, boss=17, report=18) | {"continue": 13}


# What the game measures, in the order of its file.
GROUPS = ("combat.site", "combat.start", "crafting.action", "equipment.change", "exploration.estimate", "exploration.start",
          "gathering.action", "inventory.action", "pvp.action", "zones.travel")
MINUTE = 60_000
# Four events with hours to go. Nothing else can begin.
BUSY = [NOW, 7, 4, *(n for zone in (1, 3) for template in (0, 1) for n in (template, zone, 0, NOW - HOUR))]


def member(name):
    return f"member-P{NAMES.index(name)+1:02}.save"


class Reader:
    """The file of the desk as plain values. It follows the format, not the native code."""
    def __init__(self, raw):
        self.raw, self.at = raw, 0
        self.version = self.bytes(4)
        require(self.version in (b"PRO1", b"PRO2") and self.word("Q") == NOW, "header")
        self.names = [self.bytes(self.word("B")).decode() for _ in range(self.word("B"))]
        self.updated, self.written, self.paused = self.words("QQQ")
        self.seats = [(*self.words("QIQQ"), self.reason()) for _ in self.names]
        self.log = [self.entry() for _ in range(self.word("H"))]
        self.last = (self.word("Q"), *self.decision()) if self.word("B") else None
        self.pending = self.decision() if self.word("B") else None
        self.sent = self.word("I")
        self.reports = [self.report() for _ in range(self.word("B"))]
        # Minute, group, members online, refused, failed, microseconds and eleven counts.
        self.rows = [self.words("IBBIIQ11I") for _ in range(self.word("H"))]
        if self.version == b"PRO2":
            for _ in self.names:
                marks = [self.word("Q") for _ in range(self.word("B"))]
                changes = [self.words("QIB") for _ in range(self.word("B"))]
                require(len(marks) in (0, 65) and len(changes) <= 50, "realm marks and report changes")
        require(self.at == len(raw), "the whole file")

    def bytes(self, size):
        self.at += size
        require(self.at <= len(self.raw), "file size")
        return self.raw[self.at-size:self.at]

    def words(self, form):
        return unpack_from("<"+form, self.bytes(calcsize("<"+form)))

    def word(self, form):
        return self.words(form)[0]

    def reason(self):
        return self.bytes(2*self.word("H")).decode("utf-16-le") if self.version == b"PRO2" else self.text()

    def text(self):
        return self.bytes(self.word("H")).decode()

    def entry(self):
        at, target, kind = self.words("QBB")
        return at, target, kind, self.words(DEEDS[kind]), self.word("I"), self.reason()

    def decision(self):
        return self.entry(), self.bytes(self.word("I"))

    def report(self):
        serial = self.word("I")
        if self.version == b"PRO2":
            self.bytes(16)
            if self.word("B"):
                self.bytes(self.word("B")).decode()
        actor, state, privacy, category, area, flags, count, at, updated, closed = self.words("7B3Q")
        duplicates = [self.word("I") for _ in range(count)]
        return dict(serial=serial, actor=actor, state=state, privacy=privacy, category=category, area=area, flags=flags, at=at,
                    updated=updated, closed=closed, duplicates=duplicates, texts=[self.text() for _ in range(8)])


def desk(save):
    return Reader(save.with_name(FILE).read_bytes())


class Page(HTMLParser):
    """Links, forms and what a browser would send for each field."""
    def __init__(self, html):
        super().__init__()
        self.html, self.links, self.forms, self.options = html, [], [], {}
        self.name = self.typed = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a":
            self.links.append(a["href"])
        elif tag == "form":
            self.forms.append((a["action"], {}))
        elif tag in ("input", "select", "textarea"):
            fields = self.forms[-1][1]
            require(a["name"] not in fields, "one field per name")
            self.name = a["name"]
            fields[self.name] = a.get("value", "")
            if tag == "select":
                self.options[self.name] = {}
            elif tag == "textarea":
                self.typed = ""
        elif tag == "option":
            self.typed, self.value, self.chosen = "", a.get("value"), "selected" in a

    def handle_data(self, data):
        if self.typed is not None:
            self.typed += data

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.forms[-1][1][self.name] = self.typed
        elif tag == "option":
            options, value = self.options[self.name], self.typed if self.value is None else self.value
            if self.chosen or not options:
                self.forms[-1][1][self.name] = value
            options[self.typed] = value
        if tag in ("textarea", "option"):
            self.typed = None

    def form(self, action):
        found = [fields for path, fields in self.forms if path == action]
        require(len(found) == 1, "one form for this action")
        return dict(found[0])


def cookie(reply, clear=False):
    """The session of the desk. No other address of the game ever gets it from a browser."""
    values = reply[1].get_all("Set-Cookie", [])
    require(reply[0] == 303 and not reply[2] and reply[1]["Location"] == DESK and len(values) == 1, "redirect to the desk")
    pair, *attrs = values[0].split("; ")
    match = re.fullmatch(r"pr_host_[a-f0-9]{32}=(.*)", pair)
    require(match and (not match[1] if clear else re.fullmatch(HEX, match[1])), "session of the host")
    require(sorted(attrs) == sorted(["Path="+DESK, "HttpOnly", "SameSite=Strict", f"Max-Age={0 if clear else 30*24*3600}"]), "its limits")
    return pair


class Host:
    """The browser of the person who started the game."""
    def __init__(self, live):
        self.live, self.csrf = live, None
        self.cookie = cookie(live.submit(DESK, code=live.host))
        SECRETS.update((live.host, self.cookie.split("=")[1]))
        self.csrf = self.page().form(DESK+"/leave")["csrf"]
        require(re.fullmatch(HEX, self.csrf) and self.csrf not in SECRETS, "a form token of its own")
        SECRETS.add(self.csrf)

    def request(self, path="", form=None, **options):
        return frame(self.live.port, DESK+path, form, cookie=self.cookie, timeout=party.SLOW, **options)

    def page(self, path="", reply=None, status=200):
        reply = reply or self.request(path)
        html = expect(reply, status).decode()
        require("Set-Cookie" not in reply[1] and reply[1].get_content_type() == "text/html", "a page of the desk")
        page = Page(html)
        # The foot of every page leads to the wiki, which needs no session.
        require(page.links.count("/wiki") == 1, "one link to the wiki")
        require(all(link in ("/characters", "/", "/wiki") or link.startswith(DESK) for link in page.links), "links of the desk")
        require(not any(secret in html for secret in SECRETS - {self.csrf}), "no credentials on a page")
        return page

    def fields(self, path, action, **values):
        """What the browser sends after somebody filled in this form."""
        fields = self.page(path).form(f"{DESK}/do/{action}")
        require(list(fields)[:2] == ["csrf", "rev"] and values.keys() <= fields.keys() - {"csrf", "rev"}, "fields of the form")
        return fields | values

    def send(self, path, action, **values):
        return self.request("/do/"+action, self.fields(path, action, **values))

    def decide(self, path, action, said, **values):
        page = self.page(reply=self.send(path, action, **values))
        require(f'<p role="status">{escape(said)}.</p>' in page.html, "what the desk did")
        return page

    def refuse(self, path, action, status, words, **values):
        page = self.page(reply=self.send(path, action, **values), status=status)
        require("Nothing has changed" in page.html and words in unescape(page.html), "why nothing happened")


def camp(**files):
    """Three members who have played before. Their land is quiet."""
    a, b = hunter(A, 1, level=20, turns=5000, gold=70), hunter(B, 2, level=5, turns=100)
    return {GROUP: world(), member(A): a.encode(), member(B): b.encode(), member(C): party.campaign(C), EVENTS: events_file(QUIET)} | files


def folder(save):
    """Every file but the accounts, whose passwords have random salts."""
    return {path.name: raw for path, (_, _, raw) in party.saves(save).items()}


def address(name):
    return "/member/" + name


def level(xp):
    return next(n for n in range(100, 0, -1) if xp >= (threshold(n) if n > 1 else 0))


def gifts():
    """Path, action, fields, what the desk says, the entry in the log, and what must change in the save of the member."""
    def base(name, change):
        def expected(old):
            save = Save(old)
            save.base[0] += 1
            change(save)
            return save.encode()
        return name, expected

    def turns(save):
        save.base[HERO["turns"]] += 2500

    def experience(save):
        old = save.base[HERO["character_xp"]]
        save.base[HERO["character_xp"]] = old + 90_000
        save.base[HERO["points"]] += level(old + 90_000) - level(old)

    def grown(save):
        save.base[HERO["points"]] += 40 - level(save.base[HERO["character_xp"]])
        save.base[HERO["character_xp"]] = threshold(40)

    yield A, "turns", dict(amount=2500), "2,500 turns given", ((2500,), 2500), base(A, turns)
    yield B, "experience", dict(amount=90_000), None, ((90_000,), None), base(B, experience)
    yield A, "level", dict(level=40), None, ((40,), None), base(A, grown)
    yield A, "champion", dict(days=30), "30 days of Champion time given", ((30,), 30), None
    yield A, "skills", dict(s4=60, s14=7), None, ((0, 0, 0, 0, 60, 0, 0, 0, 0, 0, 0, 0, 0, 0, 7), 2), None
    yield A, "zones", {}, None, ((), None), None
    yield B, "teleport", dict(zone=0), None, ((0,), 2), None
    yield A, "item", dict(item=None, rarity=1, quantity=12), None, ((None, 12), 12), None


def outsiders(app):
    """Nobody else opens the desk, learns whether an address exists or finds a trace of it."""
    tried = 0
    with root(camp()) as save:
        with party.server(app, save, RESUME) as old:
            first = Host(old)
            stale = first.fields("", "pause")
        with party.server(app, save, RESUME) as live:
            a = live.login(A, 100)
            SECRETS.update((party.PASSWORD, *old.seen, *live.seen, a.cookie.split("=")[1], a.csrf))
            require(live.host != old.host, "a code for each start")
            with guard(save):
                door = Page(expect(frame(live.port, DESK), 200).decode())
                require(door.forms == [(DESK, dict(code=""))] and not any(name in door.html for name in NAMES), "the door")
                for code in ("", "0"*64, live.host[:-1], live.host+"0", live.host.upper(), old.host, a.cookie.split("=")[1], a.csrf):
                    html = expect(live.submit(DESK, code=code), 403).decode()
                    require("That code is not valid." in html, "wrong code")
                    tried += 1
                host = Host(live)
                real = host.fields("", "pause")
                name = host.cookie.split("=")[0]
                cookies = [None, a.cookie, first.cookie, name+"="+"0"*64, name+"="+a.cookie.split("=")[1]]
                paths = ["/", "/log", "/log/1", "/member/Alder", "/member/Nobody", "/events/1", "/reports", "/report/1", "/decisions",
                         "/export/all", "/nothing", "/leave", "/items", "/do/pause", "/do/turns", "/do/report", "/do/nothing"]
                answers = set()
                for key in cookies:
                    for path in paths:
                        for form in (None, {}, real, stale, dict(real, csrf=a.csrf), dict(csrf=a.csrf, player=A, rev=100)):
                            answers.add(expect(frame(live.port, DESK+path, form, cookie=key), 403))
                            tried += 1
                require(len(answers) == 1 and not any(name.encode() in next(iter(answers)) for name in NAMES), "one answer for everybody")
                # The host's own browser needs the token of the form and its origin too.
                for form in ({}, stale, dict(real, csrf=a.csrf), dict(list(real.items())[1:]), dict(real, csrf=live.host)):
                    require(expect(host.request("/do/pause", form), 403) in answers, "a foreign form")
                for origin in (None, "null", "http://127.0.0.1", "https://example.com"):
                    expect(host.request("/do/pause", real, origin=origin), 403)
                    tried += 1
                # The two sessions open nothing for each other.
                expect(frame(live.port, a.base+"/", cookie=host.cookie), 403)
                expect(frame(live.port, a.base+"/", cookie=name+"="+a.cookie.split("=")[1]), 403)
                for path in ("/", "/reports", "/friends", "/settings"):
                    html = expect(a.request(path), 200).decode()
                    require("/host" not in html and not any(secret in html for secret in SECRETS - {a.csrf}), "no way to the desk")
                expect(a.request("/play/host-turns", a.fields(100, amount=5)), 404)
                for path in ("/health", "/health/live", "/health/ready"):
                    require(expect(frame(live.port, path), 200) == b'{"status":"ok"}', "health without a session")
                # Another browser with the code takes the desk over.
                second = Host(live)
                expect(host.request(), 200)
                require("Are you the host?" in host.request()[2].decode(), "the desk moved")
                require(cookie(second.request("/leave", second.page().form(DESK+"/leave")), clear=True), "left")
                require(expect(second.request("/log"), 403) in answers, "closed desk")
        raw = b"".join(path.read_bytes() for path in save.parent.rglob("*") if path.is_file())
        require(not any(secret.encode() in raw for secret in SECRETS), "secrets on the disk")
        require(not save.with_name(FILE).exists(), "nobody decided anything")
    return tried


def choices(host, name, action, values):
    """Choose from the lists of the page like a person."""
    if action != "item":
        return address(name), values
    search = host.page(address(name)).form(DESK+"/items")
    page = host.page(reply=host.request("/items", search | dict(name="ingot", kind="Resource")))
    options = page.options["item"]
    key = next(value for text, value in options.items() if text.startswith("Copper Ingot"))
    return page, dict(values, item=key)


def deliver(host, name, action, values):
    where, values = choices(host, name, action, values)
    if isinstance(where, Page):
        return host.request("/do/"+action, where.form(f"{DESK}/do/{action}") | values | dict(reason=REASON))
    return host.send(where, action, **values, reason=REASON)


def grants(app):
    """Each decision about a character: one entry, one changed file, and a way back until the member plays."""
    log, count = [], 0
    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            host = Host(live)
            for name, action, values, said, (numbers, effect), exact in gifts():
                before = folder(save)
                page = host.page(reply=deliver(host, name, action, values))
                after, state = folder(save), desk(save)
                require({key for key in after if after[key] != before.get(key)} == {FILE, member(name)}, "two changed files")
                entry = state.log[-1]
                require(entry[:3] == (NOW, NAMES.index(name)+1, KINDS[action]) and entry[5] == REASON, "who, when and why")
                require(all(want in (None, got) for want, got in zip((*numbers, effect), (*entry[3], entry[4]))), "what")
                require(state.pending is None and state.last == (state.written, entry, before[member(name)]), "the way back")
                log.append(entry)
                require(state.log == log and state.written == len(log) and state.updated == NOW, "the whole log")
                require(escape(REASON) in page.html and REASON not in page.html, "the reason as text")
                require(not said or f'<p role="status">{said}.</p>' in page.html, "what the desk did")
                old, new = Save(before[member(name)]), Save(after[member(name)])
                require(new.base[0] == old.base[0] + 1, "one revision")
                if exact:
                    require(after[member(name)] == exact[1](before[member(name)]), "exact save")
                if action == "champion":
                    require(state.seats[0][0] == NOW + 30*DAY, "end of the Champion time")
                if action == "zones":
                    require(new.parts["PR9"][3] == WHOLE, "the whole land")
                if action == "teleport":
                    require(new.parts["PR9"][0] == 0, "in the town")
                if action == "item":
                    rows, had = new.rows(), old.rows()
                    require([(key, rows[key][0] - had.get(key, [0])[0]) for key in rows if rows[key] != had.get(key)] == [(entry[3][0], 12)],
                            "one kind of item")
                # The way back restores every byte but the revision.
                host.decide(address(name), "undo", f"Entry {state.written} taken back")
                back, state = Save(folder(save)[member(name)]), desk(save)
                require(back.base[0] == old.base[0] + 2, "a new revision")
                back.base[0] = old.base[0]
                require(back.encode() == before[member(name)] and state.last is None, "as before")
                require(state.seats == [(0, 0, 0, 0, "")]*3, "nothing left at the desk")
                log.append(state.log[-1])
                require(log[-1][2:4] == (KINDS["undo"], (state.written - 1,)), "entry of the way back")
                count += 1
            # Nothing is left to take back, and the member's own game stays the last word.
            with guard(save):
                require(DESK+"/do/undo" not in [path for path, _ in host.page(address(A)).forms], "no second way back")
            host.decide(address(A), "turns", "10 turns given", amount=10)
            log.append(desk(save).log[-1])
            undo = host.fields(address(A), "undo")
            a = live.login(A, 100 + 2*sum(name == A for name, *_ in gifts()) + 1)
            page = a.page(a.request("/character"))
            expect(a.request("/play/allocate", a.fields(a.rev, attribute=1, points=1)), 200)
            require(page.forms, "the member plays on")
            with guard(save):
                html = expect(host.request("/do/undo", undo), 409).decode()
                require("character has changed since" in html, "too late")
            with guard(save):
                refusals(host)
        with party.server(app, save, RESUME) as live:
            with guard(save):
                host = Host(live)
                pages = [host.page("/log"), host.page(address(A)), host.page()]
                require(all(escape(REASON) in page.html for page in pages), "the log after a restart")
                require(desk(save).log == log, "the same log")
    return count


def refusals(host):
    """Values outside the limits, unknown names and forms that no page has."""
    here = address(A)
    for action, field, values in [("turns", "amount", (0, 1_000_001, -1, "", "1e3", "01")), ("experience", "amount", (0, 2**32)),
                                  ("level", "level", (0, 101)), ("champion", "days", (0, 3651)), ("skills", "s3", (0, 101, "x"))]:
        for value in values:
            host.refuse(here, action, 400, "outside its limits", **{field: value})
    host.refuse(here, "teleport", 400, "does not know that zone", zone=9)
    host.refuse(here, "teleport", 404, "no such page", zone=99)
    host.refuse(here, "turns", 400, "outside its limits", amount=5, reason="a"*501)
    host.refuse(address(C), "zones", 422, "has not explored")
    fields = host.fields(here, "turns", amount=5)
    for name in ("alder", "Nobody", "", "Alder "):
        host.page(reply=host.request("/do/turns", dict(fields, player=name)), status=404)
    for form in ([*fields.items(), ("more", 1)], list(fields.items())[:-1], [*fields.items(), ("amount", 6)],
                 [(k, fields[k]) for k in ("csrf", "rev", "player", "amount", "reason")]):
        host.page(reply=host.request("/do/turns", form), status=400)
    for form in (dict(fields, rev=int(fields["rev"])-1), dict(fields, rev=int(fields["rev"])+1), dict(fields, rev=""), dict(fields, rev="0"+fields["rev"])):
        host.page(reply=host.request("/do/turns", form), status=409)
    for path in ("/log/0", "/log/2", "/log/01", "/logs", "/member/", "/member/alder", "/member/Alder/", "/events/11", "/events/0x1", "/nothing", "/do/turns"):
        host.page(path, status=404)
    expect(host.request("/do/turns", dict(fields, reason="a"*21_000)), 413)


def rounds(app):
    """One form counts once, however often and however fast it arrives."""
    with root(camp()) as save, party.server(app, save, RESUME) as live:
        host, gate = Host(live), Barrier(8)
        form = host.fields(address(A), "turns", amount=100)

        def send(_):
            gate.wait()
            return host.request("/do/turns", form)[0]
        with ThreadPoolExecutor(8) as pool:
            require(sorted(pool.map(send, range(8))) == [200] + [409]*7, "one of eight")
        require(Save(folder(save)[member(A)]).base[HERO["turns"]] == 5100 and desk(save).written == 1, "one gift")


def bans(app):
    """A ban ends every session at once and stays until the host lifts it. A pause stops all play."""
    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            host, a, other, b = Host(live), live.login(A, 100), live.login(A, 100), live.login(B, 100)
            before = folder(save)
            page = host.decide(address(A), "ban", "Banned", reason=REASON)
            require("Banned since" in page.html and "Banned</b>" in host.page().html, "shown to the host")
            after = folder(save)
            require({key for key in after if after[key] != before.get(key)} == {FILE}, "one write")
            require(desk(save).seats[0][3:] == (NOW, REASON), "since when and why")
            with guard(save):
                for client in (a, other):
                    html = expect(client.request("/"), 403).decode()
                    require("The host closed this account." in html and "bug" not in html, "told without the reason")
                for form in (a.fields(100, attribute=1, points=1), other.fields(100, attribute=1, points=1)):
                    expect(a.request("/play/allocate", form), 403)
                closed = live.submit("/login", name=A, password=party.PASSWORD)
                require("The host closed this account." in expect(closed, 403).decode(), "no new session")
                wrong = expect(live.submit("/login", name=A, password="wrong password 1"), 401).decode()
                require("closed" not in wrong, "a stranger does not learn it")
                b.page(b.request("/"))
            again = host.fields(address(A), "unban")
        with party.server(app, save, RESUME) as live:
            host = Host(live)
            with guard(save):
                expect(live.submit("/login", name=A, password=party.PASSWORD), 403)
                expect(host.request("/do/ban", dict(again, csrf=host.csrf)), 409)
            host.decide(address(A), "unban", "No longer banned")
            a, b = live.login(A, 100), live.login(B, 100)
            event = next(iter(host.page("/events/1").options["event"].values()))
            start = host.fields("/events/1", "event", event=event)
            pause = host.fields("", "pause")
            host.decide("", "pause", "Game paused")
            with guard(save):
                for client in (a, b):
                    for path in ("/", "/character", "/friends", "/inventory", "/reports", "/bosses", "/events"):
                        expect(client.request(path), 200)
                    page = expect(client.request("/play/allocate", client.fields(100, attribute=1, points=1)), 423, "GAME_PAUSED")
                    require(b"The host has paused the game." in page, "why")
                    expect(client.request("/play/friend-send", client.fields(0, target=3)), 423)
                expect(host.request("/do/pause", pause), 409)
                expect(live.submit("/forgot-password", name=A), 423)
            # The host works on, only the world waits.
            host.decide(address(B), "turns", "5 turns given", amount=5)
            with guard(save):
                paused = host.page("/events/1")
                require("Resume play to start an event." in paused.html and "event" not in paused.options, "start hidden")
                # Check the pause itself as well as refusal of an out-of-date form.
                expect(host.request("/do/event", start), 409)
                start["rev"] = host.fields("", "continue")["rev"]
                page = host.page(reply=host.request("/do/event", start), status=423)
                require("Nothing has changed" in page.html and "Continue it first" in unescape(page.html), "still paused")
        with party.server(app, save, RESUME) as live:
            host, a = Host(live), live.login(A, 100)
            with guard(save):
                expect(a.request("/play/allocate", a.fields(100, attribute=1, points=1)), 423)
            host.decide("", "continue", "Game continued")
            expect(a.request("/play/allocate", a.fields(100, attribute=1, points=1)), 200)
        kinds = [entry[2] for entry in desk(save).log]
        require(kinds == [KINDS[action] for action in ("ban", "unban", "pause", "turns", "continue")], "five entries")


def killed(live, hand, send):
    """Whether the game died during this request instead of answering it."""
    try:
        reply = send()
    except (OSError, HTTPException):
        live.proc.wait(timeout=10)
        return True
    expect(reply, 200)
    hand.stop()
    return False


def remains(save, torn):
    """The files after a kill. A game that was about to replace one leaves the new one beside it."""
    parts = list(save.parent.glob(".*.save.tmp.*"))
    require(len(parts) == torn, "unfinished files")
    for path in parts:
        path.unlink()
    return folder(save)


def stops(app, held, hand, files, act, wrote=None):
    """Kill the game before each file of one decision and after the last one, and the same way the start that finishes it."""
    with root(files) as save, party.server(app, save, RESUME) as live:
        expect(act(Host(live)), 200)
        end = folder(save)
    kills, states = 0, []
    for count in range(12):
        with root(files) as save:
            with party.server(held, save, RESUME) as live:
                host = Host(live)
                host.page()
                send = act(host, ready=True)
                hand.stop(count)
                dead = killed(live, hand, send)
            hand.stop()
            if not dead:
                require(folder(save) == end, "the same end without a stop")
                break
            state = remains(save, count == 0)
            require(state == files if count == 0 else state != files, "nothing before the first file")
            with party.server(app, save, RESUME):
                pass
            require(folder(save) == (end if count else files), "finished or as if nothing was asked")
            states.append(state)
            kills += 1
    require(len(states) == wrote + 1, "files of this decision")
    for state in states[1:]:
        for count in range(12):
            with root(state) as save:
                hand.stop(count)
                with party.process(held, save, RESUME) as proc:
                    try:
                        party.line(proc.stdout)
                        dead = False
                    except AssertionError:
                        proc.wait(timeout=10)
                        dead = True
                hand.stop()
                if not dead:
                    break
                remains(save, count == 0)
                with party.server(app, save, RESUME):
                    pass
                require(folder(save) == end, "finished after two stops")
                kills += 1
    return kills


def interruptions(app, held, hand):
    """Every decision that needs more than one file, and one of each kind that needs a single write."""
    files, kills = camp(), 0

    def gift(name, action, values):
        def act(host, ready=False):
            where, chosen = choices(host, name, action, values)
            page = where if isinstance(where, Page) else host.page(where)
            form = page.form(f"{DESK}/do/{action}") | chosen | dict(reason=REASON)
            send = lambda: host.request("/do/"+action, form)
            return send if ready else send()
        return act

    def order(path, action, **values):
        def act(host, ready=False):
            form = host.fields(path, action, **values)
            send = lambda: host.request("/do/"+action, form)
            return send if ready else send()
        return act
    for name, action, values, *_ in gifts():
        kills += stops(app, held, hand, files, gift(name, action, values), 3)
    kills += stops(app, held, hand, files, order(address(A), "ban", reason=REASON), 1)
    kills += stops(app, held, hand, files, order("", "pause"), 1)
    # Taking something back is a decision of its own.
    with root(files) as save, party.server(app, save, RESUME) as live:
        expect(order(address(A), "turns", amount=10)(Host(live)), 200)
        given = folder(save)
    kills += stops(app, held, hand, given, order(address(A), "undo"), 3)
    kills += stops(app, held, hand, files, order("", "boss", zone=2), 3)
    with root(files) as save, party.server(app, save, RESUME) as live:
        event = next(iter(Host(live).page("/events/1").options["event"].values()))
        begin = order("/events/1", "event", event=event)
        expect(begin(Host(live)), 200)
        running = folder(save)
    kills += stops(app, held, hand, files, begin, 3)
    kills += stops(app, held, hand, running, order("", "end"), 3)
    return kills


def lands(app):
    """Members see what the host starts, and the land keeps its own rules."""
    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            host, a = Host(live), live.login(A, 100)
            require("No active events." in host.page().html, "a quiet land")
            offered = host.page("/events/1").options["event"]
            text, event = next(iter(offered.items()))
            title = text.split(" \u00b7 ")[0]
            page = host.page(reply=host.send("/events/1", "event", event=event))
            require(title in unescape(page.html) and "5 h" not in page.html, "started")
            raw = folder(save)[EVENTS]
            checked, _, count, template, zone, target, start = unpack_from("<QIBBBBQ", raw, len(events_file(QUIET))-13)
            require((checked, count, start) == (NOW, 1, NOW) and template*10_000 + zone*100 + target == int(event), "one event")
            require(title in unescape(expect(a.request("/events"), 200).decode()), "seen by a member")
            require(int(event) not in map(int, host.page("/events/1").options["event"].values()), "not twice")
            host.page(reply=host.request("/do/event", dict(host.fields("/events/1", "event"), event=event)), status=409)
            here = next(text for text, zone in host.page().options["zone"].items() if zone == "2")
            boss, place = here.split(" in ")
            host.decide("", "boss", f"{boss} called to {place}", zone=2)
            require(f"{boss} is in {place}." in host.page().html and BOSS_FILE in folder(save), "a boss")
            require(boss in expect(a.request("/bosses"), 200).decode(), "seen by a member")
            require(DESK+"/do/boss" not in [path for path, _ in host.page().forms], "one boss at a time")
            host.page(reply=host.send("", "end"))
            require("No active events." in host.page().html, "ended")
            kinds = [entry[2] for entry in desk(save).log]
            require(kinds == [KINDS[action] for action in ("event", "boss", "end")], "three entries")
            before = folder(save)
        with party.server(app, save, RESUME):
            pass
        require(folder(save) == before, "nothing left to do")


def waiting(held, hand):
    """While the game is paused no event and no boss comes. When it continues the land goes on."""
    files = camp()
    del files[EVENTS]
    with root(files) as save, replaced.object(party, "NOW", "live"):
        hand.clock(NOW)
        with party.server(held, save, RESUME) as live:
            host = Host(live)
            host.decide("", "pause", "Game paused")
            with guard(save):
                for later in (WAIT, HOUR, 5*HOUR):
                    hand.clock(NOW + later)
                    host.page()
            host.decide("", "continue", "Game continued")
            host.page()
            require(EVENTS in folder(save), "the land begins")


def rewound(held, hand):
    """The computer loses an hour before a sign-up, before the round is due and during a pause.

    The game keeps its latest time. It refuses nobody and holds the one round when it is due.
    """
    due = NOW + FIRST_WAIT
    files = camp(**{EVENTS: events_file(BUSY), member(B): hunter(B, 2, level=5).encode()})
    with root(files) as save, replaced.object(party, "NOW", "live"):
        hand.clock(NOW)
        with party.server(held, save, RESUME) as live:
            host, b = Host(live), live.login(B, 100)

            def back(at):
                hand.clock(at)
                host.page()
                with guard(save):
                    hand.clock(at - HOUR)
                    host.page()

            def rounds():
                fight, = decode(folder(save)[BOSS_FILE])[0]["fights"]
                return [past["at"] for past in fight["past"]]

            text = next(text for text, zone in host.page().options["zone"].items() if zone == "2")
            host.decide("", "boss", text.replace(" in ", " called to "), zone=2)
            back(NOW)
            join = b.base + "/play/boss-join"
            fields = Page(expect(b.request("/bosses"), 200).decode()).form(join)
            fields.pop("auto", None)
            expect(b.request("/play/boss-join", fields), 200)
            back(due - 1)
            host.decide("", "pause", "Game paused")
            back(due)
            require(not rounds(), "no round during the pause")
            host.decide("", "continue", "Game continued")
            back(due)
            require(rounds() == [due], "one round, on time")
            log = [(entry[0], entry[2]) for entry in desk(save).log]
            require(log == [(NOW, KINDS["boss"]), (due - 1, KINDS["pause"]), (due, KINDS["continue"])], "the desk's times")


def notices(app):
    """A member learns once what happened meanwhile, and nothing about the others."""
    with root(camp()) as save:
        def told(client, new):
            page = Page(expect(client.request("/notices"), 200).decode())
            require(page.html.count(">New<") == new and (f"Notices ({new})</a>" in page.html) == (new > 0), "how many are new")
            return page
        with party.server(app, save, RESUME) as live:
            host, a, b = Host(live), live.login(A, 100), live.login(B, 100)
            require("Nothing has happened yet." in told(a, 0).html, "a quiet day")
            boss, place = next(text for text, zone in host.page().options["zone"].items() if zone == "2").split(" in ")
            host.decide("", "boss", f"{boss} called to {place}", zone=2)
            host.decide(address(A), "turns", "59,800 of 1,000,000 turns given, then the bank was full", amount=1_000_000)
            page = told(a, 2)
            require(f"{boss} has appeared in {place}!" in page.html and "Your turns are full (64,800/64,800)!" in page.html, "both")
            require("turns" not in told(b, 1).html.split("<h1>Notices</h1>")[1], "only the boss")
            before = folder(save)
            read = page.form(a.base+"/play/notices-read")
            expect(a.request("/play/notices-read", read), 200)
            after = folder(save)
            require({key for key in after if after[key] != before.get(key)} == {FILE}, "one write")
            told(b, 1)
        with party.server(app, save, RESUME) as live:
            page = told(live.login(A, 101), 0)
            require(boss in page.html and "/play/notices-read" not in page.html, "still there and read")
            told(live.login(B, 100), 1)
            require(folder(save) == after, "reading a page writes nothing")


def reports(app):
    """Only the host reads what a member reports, and the member learns only the state."""
    texts = dict(title="Lost my <sword>", description="It was gone. Mail me at hazel@example.com", expected="", actual="Nothing",
                 steps="1. Open\r\n2. Look", screen="/inventory")
    snow = "\u96ea"  # Nine bytes in a form.
    big = dict(title="Big one", description=snow*4000, expected=snow*2000, actual=snow*2000, steps=snow*3000)
    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            host, a, b = Host(live), live.login(A, 100), live.login(B, 100)

            def send(client, status=200, **values):
                fields = Page(expect(client.request("/reports"), 200).decode()).form(client.base+"/play/report-send")
                require(next(iter(fields)) == "csrf", "the form token first")
                return expect(client.request("/play/report-send", fields | values), status).decode()
            before = folder(save)
            require("SUP-00000001 is with your host now" in send(a, privacy=0, category=0, area=3, **texts), "sent")
            require("SUP-00000001" in send(a, privacy=0, category=0, area=3, **texts), "the same report")
            require("SUP-00000002" in send(b, title="Too many wolves", description="They hunt in packs", privacy=1), "another report")
            after = folder(save)
            require({key for key in after if after[key] != before.get(key)} == {FILE}, "one file")
            first, second = desk(save).reports
            require((first["actor"], second["actor"], first["state"], first["at"]) == (1, 2, 0, NOW), "who and when")
            require(first["texts"][:6] == [texts["title"], texts["description"], "", "Nothing", "1. Open\n2. Look", "/inventory"], "the texts")
            with guard(save):
                for values in (dict(title="Four", description="long enough"), dict(title="Fifth", description="short"), dict(texts, privacy=3),
                               dict(texts, title="a"*121), dict(texts, description="a"*4001), dict(texts, area=12)):
                    send(a, 400, **values)
                html = expect(b.request("/reports"), 200).decode()
                require("Lost my" not in html and "SUP-00000001" not in html, "nothing about others")
                expect(b.request("/report/1"), 404)
                page = host.page("/reports")
                require(DESK+"/report/1" in page.links and DESK+"/report/2" in page.links, "the list")
                require("Mail me at hazel@example.com" in host.page("/report/1").html, "the whole text for the host")
                for limit in (1, 2, 3):
                    reply = host.request(f"/export/all?limit={limit}")
                    selected = expect(reply, 200).decode().splitlines()
                    require(len(selected) == min(2, limit) and reply[1].get("X-Truncated") == ("true" if limit == 1 else None),
                            "download size and truncation header")
                lines = expect(host.request("/export/all"), 200).decode().splitlines()
                rows = [json.loads(line) for line in lines]
                require([row["id"] for row in rows] == ["SUP-00000001", "SUP-00000002"] and "hazel" not in lines[0], "without an address")
                require("packs" not in lines[1] and not any(name in line for line in lines for name in NAMES), "nothing private outside")
                require(rows[1]["title"] == "Too many wolves" and rows[1]["body"].startswith("Private report body withheld."), "only the summary")
            host.decide("/report/1", "report", "Your decision is saved", state=1, note="Which <one>?", flags="account, exploit")
            require("Needs information" in expect(a.request("/reports"), 200).decode() and
                    "Which" not in expect(a.request("/reports"), 200).decode(), "only the state")
            for client, said in ((a, True), (b, False)):
                html = expect(client.request("/notices"), 200).decode()
                require(("SUP-00000001 is now: Needs information" in html) == said and "Which" not in html, "a notice for the member")
            many = [json.dumps(dict(id="SUP-00000001", reference=rows[0]["reference"], status="accepted")), json.dumps(dict(id="SUP-2", reference=rows[1]["reference"], duplicateTicketIds=["SUP-00000001"], status="duplicate"))]
            with guard(save):
                for bad in ("{}", "x", json.dumps(dict(id="SUP-3", status="new")), json.dumps(dict(id="SUP-1", status="open"))):
                    page = host.page(reply=host.send("/decisions", "decisions", list="\n".join([many[0], bad])), status=400)
                    require("Decision 2:" in page.html and page.form(DESK+"/do/decisions")["list"].strip() == "\n".join([many[0], bad]), "which one")
            host.decide("/decisions", "decisions", "Applied 2 decisions", list="\n".join(many))
            state = desk(save)
            first, second = state.reports
            require((first["state"], first["flags"], first["texts"][7]) == (3, 0b10100, "Which <one>?"), "a decision keeps the rest")
            require((second["state"], second["duplicates"], second["closed"]) == (2, [1], NOW), "closed")
            require([entry[2:4] for entry in state.log] == [(18, (1, 0, 1)), (18, (1, 1, 3)), (18, (2, 0, 2))], "three entries")
            for i in range(20):
                send(b, title=f"Number {i}", description="One of many reports")
            with guard(save):
                send(b, 422, title="Number 20", description="One of many reports")
                send(a, 413, **big, more="a"*8000)
            send(a, **big)
            before = folder(save)
        with party.server(app, save, RESUME) as live:
            require(folder(save) == before and len(desk(save).reports) == 23, "the same reports after a restart")


def tokens(app):
    """Quest tokens from the host have a place of their own in the save and buy the same things as earned ones."""
    here = address(A)

    def shown(client, count):
        require(f"Quest tokens \u00b7 {count} available" in expect(client.request("/quests"), 200).decode(), "seen by the member")
    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            host, a = Host(live), live.login(A, 100)
            with guard(save):
                require(DESK+"/do/tokens" not in [path for path, _ in host.page(here).forms], "no form before the quests")
                page = host.page(reply=host.request("/do/tokens", host.fields(here, "turns", amount=5)), status=400)
                require("has not opened the quests" in page.html, "why")
            expect(a.request("/play/quest-open", a.fields(100)), 200)
            old = Save(folder(save)[member(A)])
            host.decide(here, "tokens", "1,000 quest tokens given", amount=1000)
            old.parts["PR39"] = [1000]
            old.base[0] += 1
            require(folder(save)[member(A)] == old.encode() and desk(save).seats[0][1] == 1000, "exact save")
            host.decide(here, "tokens", "5 quest tokens given", amount=5)
            shown(a, "1,005")
            host.decide(here, "undo", "Entry 2 taken back")
            old.base[0] += 2
            require(folder(save)[member(A)] == old.encode() and desk(save).seats[0][1] == 1000, "one gift is left")
            expect(a.request("/play/buy-scroll", a.fields(old.base[0], item=1)), 200)
            shown(a, "960")
        with party.server(app, save, RESUME) as live:
            shown(live.login(A, old.base[0] + 1), "960")
        good = folder(save)
    # Only the desk gives them, so both files have to agree.
    raw = good[member(A)]
    require(raw.count(b"PR39 1000 ") == 1, "the mark of the host")
    for mark in (b"", b"PR39 1001 ", b"PR39 0 ", b"PR39 01000 ", b"PR39 4294967295 "):
        bad = raw.replace(b"PR39 1000 ", mark)
        with root(good | {member(A): bad}) as save:
            party.refused(app, save, RESUME)


def figures(held, hand):
    """Every answer of ten groups is counted once and written once a minute, without a name or an address."""
    first = NOW//MINUTE*MINUTE

    def counted(save):
        return {(row[0]*MINUTE, GROUPS[row[1]]): (sum(row[6:]), *row[2:5]) for row in desk(save).rows}

    def table(page):
        rows = re.findall(r'<tr><th scope="row">([a-z.]+)</th><td>(\d+)</td>.*?<td>([\d.]+)%</td></tr>', page.html)
        return {name: (int(count), share) for name, count, share in rows}
    with root(camp(**{EVENTS: events_file(BUSY)})) as save, replaced.object(party, "NOW", "live"):
        hand.clock(NOW)
        with party.server(held, save, RESUME) as live:
            host, a, b = Host(live), live.login(A, 100), live.login(B, 100)
            with guard(save):
                require("Nothing was measured in this period." in host.page("/times").html, "nothing yet")
                for client, path in [(a, "/explore"), (b, "/explore"), (a, "/explore"), (a, "/inventory"), (b, "/workshop"), (a, "/"), (b, "/map"), (a, "/quests")]:
                    expect(client.request(path), 200)
                expect(a.request("/play/travel", a.fields(99, destination=2)), 409)
                expect(b.request("/play/explore", b.fields(100)), 400)
                # Another session's form, a page that does not exist and a stranger are not counted.
                expect(b.request("/play/explore", b.fields(100) | dict(csrf=a.csrf)), 403)
                expect(b.request("/inventory/nothing"), 404)
                expect(frame(live.port, a.base+"/explore"), 403)
                hand.clock(first + MINUTE - 1)
                seen = table(host.page("/times"))
                require(seen == {"exploration.estimate": (3, "0.00"), "inventory.action": (1, "0.00"), "crafting.action": (1, "0.00"),
                                 "zones.travel": (1, "100.00"), "exploration.start": (1, "100.00")}, "each answer once")
                require(table(host.page("/times/7d/average/zones.travel")) == {"zones.travel": (1, "100.00")}, "one group")
            hand.clock(first + MINUTE)
            host.page()
            want = {(first, "exploration.estimate"): (3, 2, 0, 0), (first, "exploration.start"): (1, 2, 1, 0), (first, "inventory.action"): (1, 2, 0, 0),
                    (first, "crafting.action"): (1, 2, 0, 0), (first, "zones.travel"): (1, 2, 1, 0)}
            state = desk(save)
            require(counted(save) == want and (state.written, state.updated, state.log) == (0, NOW, []), "one write after the minute")
            page = host.page("/figures").html
            require(all(f"{len(raw):,} of " in page for _, _, raw in party.snapshot(save).values()), "the size of each file")
            require(all(name in page for name in NAMES) and "Mining" in page, "everybody")
            with guard(save):
                hand.clock(first + 2*MINUTE)
                host.page()
            expect(a.request("/sites"), 200)
            hand.clock(first + 3*MINUTE)
            hand.stop(0)
            require(killed(live, hand, host.request), "killed before the next write")
        hand.stop()
        require([path.read_bytes()[:4] for path in save.parent.glob(".*.tmp.*")] == [b"PRO2"], "in the middle of its own file")
        require(counted(save) == want and remains(save, 1), "one minute lost")
        hand.clock(NOW + 2*HOUR)
        with party.server(held, save, RESUME) as live:
            host, a = Host(live), live.login(A, 100)
            require(table(host.page("/times/6h")) == seen and not table(host.page("/times/1h")), "the same after a restart")
            host.decide("", "pause", "Game paused")
            with guard(save):
                expect(a.request("/play/travel", a.fields(100, destination=2)), 423)
                hand.clock(NOW + 2*HOUR + 2*MINUTE)
                host.page()
            host.decide("", "continue", "Game continued")
            # Rows of the first hours are five minutes wide now.
            wide = {(first//(5*MINUTE)*5*MINUTE, name): row for (_, name), row in want.items()}
            now = (first + 2*HOUR, "zones.travel")
            require(counted(save) == wide | {now: (1, 1, 1, 0)}, "wider rows")
            require(table(host.page("/times/30d"))["zones.travel"] == (2, "100.00"), "both")
            for path in ("/times/2h", "/times/1h/p90", "/times/1h/p95/nothing", "/times/", "/figures/1"):
                host.page(path, status=404)


def copies(app):
    """The first moment of a day copies the whole folder, and a game starts from that copy."""
    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            a = live.login(A, 100)
            date = "2023-11-14"
            made = save.with_name("copies") / date
            old = {path.name: path.read_bytes() for path in made.iterdir()}
            require(old == folder(save) | {"accounts.save": save.with_name("accounts.save").read_bytes()}, "every file")
            require(all(path.stat().st_mode & 0o777 == 0o600 for path in made.iterdir()), "private files")
            expect(a.request("/play/allocate", a.fields(100, attribute=1, points=1)), 200)
            require(date in Host(live).page().html, "shown to the host")
        with party.server(app, save, RESUME):
            pass
        require({path.name: path.read_bytes() for path in made.iterdir()} == old, "one copy each day")
        with party.fixture() as other:
            for name, raw in old.items():
                other.with_name(name).write_bytes(raw)
            with party.server(app, other, RESUME) as live:
                live.login(A, 100)


def damaged(app):
    """A file that no game wrote stops the start. Nothing is repaired or replaced."""
    with root(camp()) as save, party.server(app, save, RESUME) as live:
        host = Host(live)
        host.decide(address(A), "champion", "30 days of Champion time given", days=30)
        host.decide(address(B), "ban", "Banned", reason="Why")
        good = folder(save)
    raw, seats = good[FILE], 4 + 8 + 1 + sum(1 + len(name) for name in NAMES) + 24
    cases = [raw[:at] for at in (0, 4, 13, seats, seats+20, len(raw)//2, len(raw)-1)] + [raw+b"\0", b"PRO9"+raw[4:]]
    for at, new in [(4, pack("<Q", NOW-1)), (12, b"\2"), (seats-24, pack("<Q", NOW+1)), (seats-16, pack("<Q", 0)), (seats-16, pack("<Q", 3)),
                    (seats-8, pack("<Q", NOW+1)), (seats, pack("<Q", 0)), (seats, pack("<Q", NOW+31*DAY)), (seats+8, pack("<I", 1)),
                    (seats+12, pack("<Q", NOW-1)), (seats+12, pack("<Q", NOW+1))]:
        cases.append(raw[:at] + new + raw[at+len(new):])
    states = [good | {FILE: case} for case in cases]
    states.append({name: value for name, value in good.items() if name != FILE})
    states.append(good | {member(A): camp()[member(A)]})
    for state in states:
        with root(state) as save:
            party.refused(app, save, RESUME)
    with root(good) as save, party.server(app, save, RESUME):
        pass
    return len(states)


def run(app):
    results = dict(outsiders=outsiders(app), decisions=grants(app))
    rounds(app)
    bans(app)
    lands(app)
    notices(app)
    reports(app)
    tokens(app)
    copies(app)
    results["damaged"] = damaged(app)
    with controlled(app[0]) as (command, hand):
        held = command, app[1]
        results["stops"] = interruptions(app, held, hand)
        waiting(held, hand)
        rewound(held, hand)
        figures(held, hand)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("assets", type=Path)
    args = parser.parse_args()
    try:
        print(canonical(run((args.binary.resolve(), args.assets.resolve()))))
    except Exception as exc:
        # Helper exceptions can contain private bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("operations_restart failed at lines " + ", ".join(lines))
