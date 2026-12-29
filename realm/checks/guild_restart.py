"""Guilds of a private group on a Linux loopback server. Run with python3 -B.

Use BINARY ASSETS. Every fixture is synthetic. The checks press the buttons that
the pages offer, as a browser would. Never print responses, sessions or saves.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
from struct import calcsize, pack, unpack_from
import sys
from threading import Barrier
from time import monotonic, sleep
from unittest.mock import patch as replaced

import friend_restart as party
import pvp_restart as pvp
from friend_restart import A, B, C, NAMES, NOW, canonical, expect, fixture, guard, require, world
from boss_saves import hunter
from build_restart import player
from hunt_restart import patch
from lifecycle import HERO, encode, instance, request
from mail_restart import REPLY, interrupted

HALL = "guilds.save"
GROUP = "realm.save"
CROWD = (*NAMES, "Dogwood", "Elder", "Fern", "Gorse", "Hazel")
FILES = [f"member-P{i+1:02}.save" for i in range(len(CROWD))]
ALDER, BRIAR, CEDAR, DOGWOOD, *_ = FILES
MONDAY = 1_699_833_600_000  # Of the week with this clock.
ENTRIES = 32
HOUR = 3_600_000
FORBIDDEN = ("NOT_LEADER", "INSUFFICIENT_ROLE", "CANNOT_KICK_LEADER", "OFFICER_CANNOT_KICK", "WRONG_GUILD", "NOT_IN_THIS_GUILD")
ABSENT = ("NOT_FOUND", "GUILD_NOT_FOUND", "REQUEST_NOT_FOUND", "TARGET_NOT_IN_GUILD", "PROJECT_NOT_ACTIVE")


# ------------------------------------------------------------- the file

class Bytes:
    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def take(self, n):
        self.at += n
        require(self.at <= len(self.raw), "short file")
        return self.raw[self.at-n:self.at]

    def one(self, kind):
        return unpack_from("<"+kind, self.take(calcsize("<"+kind)))[0]

    def many(self, kinds):
        return [self.one(k) for k in kinds]

    def text(self):
        return self.take(self.one("H")).decode()


GUILD = (("leader", "B"), ("mode", "B"), ("minimum", "B"), ("tax", "B"), ("path", "B"), ("level", "I"),
         ("founded", "Q"), ("xp", "Q"), ("renown", "Q"), ("treasury", "Q"), ("finished", "Q"), ("week", "Q"))


def decode_hall(raw):
    r = Bytes(raw)
    require(r.take(4) == b"PRG1", "file kind")
    h = dict(created=r.one("Q"), names=[r.take(r.one("B")).decode() for _ in range(r.one("B"))])
    h.update(zip(("revision", "through"), r.many("II")))
    h["marks"] = [r.one("I") for _ in h["names"]]
    h.update(zip(("last", "seed"), r.many("II")))
    h["seats"] = [r.many("IBQQQQQQQ") for _ in h["names"]]
    h["guilds"] = []
    for _ in range(r.one("B")):
        g = dict(id=r.one("I"), name=r.text(), tag=r.text(), text=r.text())
        for name, kind in GUILD:
            g[name] = r.one(kind)
        g["upgrades"] = [r.many("BQ") for _ in range(5)]
        g["contracts"] = [r.many("IIIIIII") for _ in range(r.one("B"))]
        g["project"] = None
        if r.one("B"):
            p = dict(key=r.one("I"), started=r.one("Q"), turns=r.one("I"), goods=r.many("I"*7))
            p["shares"] = [r.many("I"*9) for _ in range(r.one("B"))]
            g["project"] = p
        g["built"] = [r.many("IQQ") for _ in range(r.one("B"))]
        g["log"] = [r.many("QBBIIII") for _ in range(r.one("H"))]
        h["guilds"].append(g)
    h["requests"] = [r.many("IBBQ") for _ in range(r.one("H"))]
    require(r.at == len(raw), "whole file")
    return h


def encode_hall(h):
    short = lambda text: pack("<H", len(text.encode())) + text.encode()
    rows = lambda kinds, list_: b"".join(pack("<"+kinds, *row) for row in list_)
    out = b"PRG1" + pack("<QB", h["created"], len(h["names"]))
    for name in h["names"]:
        out += bytes([len(name)]) + name.encode()
    out += pack("<II", h["revision"], h["through"]) + rows("I", [[m] for m in h["marks"]])
    out += pack("<II", h["last"], h["seed"]) + rows("IBQQQQQQQ", h["seats"]) + bytes([len(h["guilds"])])
    for g in h["guilds"]:
        out += pack("<I", g["id"]) + short(g["name"]) + short(g["tag"]) + short(g["text"])
        out += b"".join(pack("<"+kind, g[name]) for name, kind in GUILD)
        out += rows("BQ", g["upgrades"]) + bytes([len(g["contracts"])]) + rows("IIIIIII", g["contracts"])
        p = g["project"]
        out += bytes([p is not None])
        if p:
            out += pack("<IQI", p["key"], p["started"], p["turns"]) + pack("<7I", *p["goods"])
            out += bytes([len(p["shares"])]) + rows("I"*9, p["shares"])
        out += bytes([len(g["built"])]) + rows("IQQ", g["built"])
        out += pack("<H", len(g["log"])) + rows("QBBIIII", g["log"])
    return out + pack("<H", len(h["requests"])) + rows("IBBQ", h["requests"])


def hall(level=1, treasury=0, path=0, tax=10, names=NAMES, **more):
    """The first leads the others in one guild that members may simply join."""
    g = dict(id=1, name="Iron Oath", tag="IO", text="", leader=1, mode=0, minimum=0, tax=tax, path=path, level=level,
             founded=NOW, xp=0, renown=0, treasury=treasury, finished=0, week=0, upgrades=[[0, 0]]*5, contracts=[],
             project=None, built=[], log=[[NOW, 1, 1, 0, 0, 0, 0]])
    g.update(more)
    seats = [[1, 1 if i else 3, NOW, NOW, 0, level, 0, 0, len(names)] for i in range(len(names))]
    return dict(created=NOW, names=list(names), revision=1, through=0, marks=[0]*len(names), last=1, seed=7,
                seats=seats, guilds=[g], requests=[])


# -------------------------------------------------------------- fixtures

def hero(name, level=20, turns=64_800):
    """The experience and the turns are supplied. A first save would be a birth."""
    outer, base = player(party.campaign(name))
    return outer + patch(base, {0: 2, 1: turns, 22: min(100, 10*level)*level*level, 23: level+4})


def group(state=None, levels=None, names=NAMES):
    records = {GROUP: world(names=names)}
    records.update((f"member-P{i+1:02}.save", hero(name, levels[i] if levels else 20)) for i, name in enumerate(names))
    if state:
        records[HALL] = encode_hall(state)
        require(decode_hall(records[HALL]) == state, "own fixture")
    return records


@contextmanager
def root(records):
    """A private folder with these files. Everybody has an account already, so that signing in is quick."""
    with fixture() as save:
        for name, raw in ({"accounts.save": party.enrolled(records[GROUP])} | records).items():
            save.with_name(name).write_bytes(raw)
        yield save


def contents(save, *, polling=False):
    return {path.name: info[2] for path, info in party.saves(save, polling=polling).items()}


@contextmanager
def writes(save, *names):
    """Exactly these files are replaced, and no other is even touched."""
    before = party.snapshot(save)
    yield
    after = party.snapshot(save)
    changed = {p.name for p in {*before, *after} if before.get(p) != after.get(p)}
    require(changed == set(names), "written files")
    if HALL in names:
        raw = after[save.with_name(HALL)][2]
        require(encode_hall(decode_hall(raw)) == raw, "one form of the guild file")


# ------------------------------------------------------------ a browser

denied = set()  # The codes of all refused forms.


def look(client, path="/guild", reply=None, notice=None):
    html = expect(reply or client.request(path), 200).decode()
    view = party.named.Page(html)
    require(all(link.startswith((client.base+"/", "#")) for link in view.links), "private links")
    require(client.base+"/guild" in view.links and "<oath>" not in html, "own bar and escaped names")
    require((notice is None) == ('role="status"' not in html) and (notice or "") in unescape(html), "notice")
    for action, controls in view.forms:
        require(action.startswith(client.base+"/play/") or action == client.base+"/logout", "scoped action")
        require([c["value"] for c in controls[:2]] == [client.csrf, client.name], "form scope")
    return view


def fields(client, view, action, /, **chosen):
    """The only form with this button and these fixed values, filled in."""
    found = []
    for path, controls in view.forms:
        fixed = {c["name"]: c["value"] for c in controls if c.get("type") == "hidden"}
        if path == client.base+"/play/guild-"+action and all(fixed.get(k, str(v)) == str(v) for k, v in chosen.items()):
            found.append([(c["name"], fixed.get(c["name"], chosen.get(c["name"]))) for c in controls])
    require(len(found) == 1 and all(value is not None for _, value in found[0]), "one form for "+action)
    return found[0]


def offered(client, view, action):
    return any(path == client.base+"/play/guild-"+action for path, _ in view.forms)


def used_reroll(client, form):
    """No new offer, even if the previous request is resubmitted at the new revision."""
    board = look(client, "/guild/contracts")
    require(not offered(client, board, "reroll") and board.html.count("Next reroll Monday at 00:00 UTC") == 1,
            "one weekly reroll per officer")
    return [(key, client.rev if key == "rev" else value) for key, value in form]


def submit(client, action, form, notice):
    reply = client.request("/play/guild-"+action, form)
    if action in ("create", "turns", "materials", "reroll"):
        client.rev += 1
    view = look(client, reply=reply, notice=notice)
    deny(client, action, form, 409, "STALE_FORM")
    return view


def press(client, path, action, notice, /, **chosen):
    return submit(client, action, fields(client, look(client, path), action, **chosen), notice)


def reduced(client, save, action, limit, **chosen):
    path = "/play/guild-" + action
    with guard(save):
        form = fields(client, look(client, "/guild/projects"), action, **chosen)
        view = look(client, reply=client.request(path, form), notice=f"You can contribute {limit:,} ")
        return fields(client, view, action, amount=limit)


def confirm_gift(client, save, action, limit, notice, **chosen):
    form = reduced(client, save, action, limit, **chosen)
    return submit(client, action, form, notice)


def deny(client, action, form, status, code):
    expect(client.request("/play/guild-"+action, form), status, code)
    if code:
        denied.add(code)


def after_leaving(client, action, form, status, code):
    """Losing the guild rate invalidates the page. Older forms still check the action."""
    deny(client, action, form, 409, "STALE_FORM")
    deny(client, action, [(k, v) for k, v in form if k != "terms"], status, code)


def facts(client):
    view = look(client)
    found = dict(re.findall(r"<dt>([^<]+)</dt><dd>([^<]+)</dd>", view.html))
    treasury, vault = (int(n.replace(",", "")) for n in found["Treasury"].split("/"))
    return dict(level=int(found["Level"]), treasury=treasury, vault=vault, members=found["Members"], tax=found["Tax Rate"])


def turns(client):
    return client.api("turns")["currentTurns"]


def ranked(client):
    """The rankings by guild level, renown and members, each row as name, score and level."""
    boards = []
    for slug in ("guild_level", "guild_renown", "guild_members"):
        html = expect(client.request(f"/leaderboard/{slug}/party/top"), 200).decode()
        rows = re.findall(r'<article data-place="(\d+)" data-value="(\d+)">.*?<bdi>([^<]*)</bdi></h3>Level (\d+)</div>'
                          r'.*?<strong>([\d,]+)</strong></div></article>', html, re.S)
        require([int(row[0]) for row in rows] == list(range(1, len(rows)+1)) and
                all(row[4].replace(",", "") == row[1] for row in rows), "places and scores")
        plural = "" if len(rows) == 1 else "s"
        require(f'<section data-total="{len(rows)}"' in html and f"{len(rows)} guild{plural} ranked" in html, "number of guilds")
        require(("No rankings available yet." in html) == (not rows) and "<oath>" not in html, "empty list, escaped names")
        boards.append([(unescape(name), int(score), int(level)) for _, score, name, level, _ in rows])
    return boards


def play(client, path, **values):
    """An ordinary action. It costs these turns."""
    before = turns(client)
    reply = client.request("/play/"+path, client.fields(client.rev, **values))
    client.rev += 1
    client.page(reply)
    return before-turns(client)


# ------------------------------------------------------------- campaigns

def founding(app):
    with root(group(levels=(20, 20, 9))) as save, party.server(app, save) as live:
        a, b, c = (live.login(name, 2) for name in NAMES)
        with guard(save):
            for client in (a, b):
                view = look(client)
                require("No guilds found" in view.html and offered(client, view, "create"), "founding offered")
            view = look(c)
            require("you are level 9" in view.html and not offered(c, view, "create"), "level for a founder")
            require(ranked(c) == [[], [], []], "no guild to rank")
            for path in ("friends/top", "party/me", "guild/top"):
                expect(c.request("/leaderboard/guild_level/"+path), 404, "NOT_FOUND")
            for path, status, code in (("/guild/members", 400, "NOT_IN_GUILD"), ("/guild/find/2", 404, "NOT_FOUND"),
                                       ("/guild/find/0", 404, "NOT_FOUND"), ("/guild/nothing", 404, "NOT_FOUND")):
                expect(a.request(path), status, code)
            good = dict(fields(a, look(a), "create", name="  Iron <oath>  ", tag="io", text="For & all"))
            for change, code in ((dict(name="ab"), "INVALID_GUILD_NAME"), (dict(name="x"*33), "INVALID_GUILD_NAME"),
                                 (dict(tag="x"), "INVALID_TAG"), (dict(tag="ß"), "INVALID_TAG"),
                                 (dict(text="x"*201), "INVALID_DESCRIPTION"),
                                 # The first wrong field names the refusal.
                                 (dict(name="ab", tag="x", text="x"*201), "INVALID_GUILD_NAME"),
                                 (dict(tag=" x", text="x"*201), "INVALID_TAG")):
                deny(a, "create", {**good, **change}, 400, code)
            deny(a, "create", {**good, "rev": 1}, 409, "STALE_FORM")
            deny(a, "create", {**good, "player": B}, 400, "WRONG_CHARACTER")
            deny(a, "create", {**good, "csrf": b.csrf}, 403, None)
            deny(a, "create", [*good.items(), ("guild", 1)], 400, "INVALID_FORM")
            for cookie in (None, b.cookie):
                expect(party.frame(live.port, a.base+"/play/guild-create", good, cookie=cookie), 403)
            deny(c, "create", {**good, "csrf": c.csrf, "player": C}, 400, "GUILD_FOUNDER_LEVEL")
        # Founding belongs to the founder's own campaign.
        with writes(save, ALDER):
            view = press(a, "/guild", "create", "Guild created · Spent 50,000 turns", **{k: good[k] for k in ("name", "tag", "text")})
        require("[IO] Iron <oath>" in unescape(view.html) and "For & all" in unescape(view.html), "own guild")
        require(turns(a) == 14_800 and facts(a) == dict(level=1, treasury=0, vault=215_000, members="1/10", tax="5%"), "new guild")
        with guard(save):
            require(all(ranked(client) == [[("[IO] Iron <oath>", n, 1)] for n in (1, 0, 1)] for client in (a, b, c)), "ranked at once")
        with guard(save):
            taken = dict(fields(b, look(b), "create", name="IRON <OATH>", tag="XY", text=""))
            deny(b, "create", taken, 400, "GUILD_NAME_TAKEN")
            deny(b, "create", {**taken, "name": "Another", "tag": "iO"}, 400, "GUILD_NAME_TAKEN")
            require("reach level 10" in look(c).html, "level for a member")
            for query, found in (("", True), ("iron <", True), ("O", True), ("Iron %", False), ("steel", False)):
                reply = b.request("/play/guild-search", fields(b, look(b), "search", query=query))
                require(("[IO]" in look(b, reply=reply).html) == found, "search")
            deny(b, "join", fields(b, look(b), "request", guild=1), 400, "RECRUITMENT_CLOSED")
        with writes(save, HALL):
            press(b, "/guild", "request", "Request Sent", guild=1)
        with guard(save):
            require("Request Sent" in look(b).html and not offered(b, look(b), "request"), "pending request")
        with writes(save, HALL):
            press(a, "/guild/settings", "reject", "Briar rejected", target=2)
        with writes(save, HALL):
            press(b, "/guild", "request", "Request Sent", guild=1)
        with writes(save, HALL):
            press(a, "/guild/settings", "accept", "Briar accepted", target=2)
        with guard(save):
            require(facts(b)["members"] == "2/10" and not offered(b, look(b, "/guild/members"), "promote"), "member")
            expect(b.request("/guild/settings"), 403, "INSUFFICIENT_ROLE")
            expect(b.request("/guild/find/1"), 400, "ALREADY_IN_GUILD")
            form = fields(b, look(b, "/guild/members"), "leave", guild=1)
            deny(b, "kick", [*form[:3], ("target", 1)], 403, "INSUFFICIENT_ROLE")
            deny(b, "disband", form, 403, "NOT_LEADER")
        with writes(save, HALL):
            press(a, "/guild/settings", "settings", "Settings saved", mode=0, tax=20, minimum=10, text=" New & bold ")
        with writes(save, HALL):
            press(a, "/guild/members", "promote", "Briar promoted to officer", target=2)
        with writes(save, HALL):
            press(b, "/guild/settings", "settings", "Settings saved", mode=2, tax=0, minimum=0, text="")
        with guard(save):
            require("Closed" in look(c).html, "closed guild")
        with writes(save, HALL):
            press(a, "/guild/members", "transfer", "Leadership transferred to Briar", target=2)
        with guard(save):
            deny(b, "leave", order(b, guild=1), 400, "LEADER_CANNOT_LEAVE")
        with writes(save, HALL):
            press(a, "/guild/members", "leave", "You left the guild", guild=1)
        with writes(save, HALL):
            press(b, "/guild/settings", "disband", "Guild disbanded", guild=1)
        with guard(save):
            require(all("No guilds found" in look(client).html for client in (a, b)), "no guild left")
            require(turns(a) == 14_800 and turns(b) == 64_800, "turns kept")
        last = contents(save)
    with root(last) as save, guard(save), party.server(app, save, ("party",)) as live:
        a = live.login(A, a.rev)
        require("No guilds found" in look(a).html and ranked(a) == [[], [], []], "after a restart")


def ranking(app):
    """Three guilds change places, and the one founded later stands first of two equal ones."""
    with root(group()) as save:
        with party.server(app, save) as live:
            a, b, c = clients = [live.login(name, 2) for name in NAMES]
            one, two, three = "[AA] First", "[BB] Second", "[CC] Third"
            for client, name in zip(clients, (one, two, three)):
                press(client, "/guild", "create", "Guild created · Spent 50,000 turns", name=name[5:], tag=name[1:3], text="")
            same = lambda score: [(three, score, 1), (two, score, 1), (one, score, 1)]
            require(all(ranked(client) == [same(1), same(0), same(1)] for client in clients), "later guilds first")
            press(a, "/guild/settings", "settings", "Settings saved", mode=0, tax=5, minimum=0, text="")
            press(b, "/guild/settings", "disband", "Guild disbanded", guild=2)
            press(b, "/guild", "join", "Joined the guild", guild=1)
            require(ranked(c) == [[(three, 1, 1), (one, 1, 1)], [(three, 0, 1), (one, 0, 1)], [(one, 2, 1), (three, 1, 1)]], "members")
            press(c, "/guild/settings", "disband", "Guild disbanded", guild=3)
            press(c, "/guild", "join", "Joined the guild", guild=1)
            # Its second new member brings the second level.
            last = [[(one, n, 2)] for n in (2, 0, 3)]
            require(ranked(b) == last, "level")
        with guard(save), party.server(app, save, ("party",)) as live:
            require(ranked(live.login(C, c.rev)) == last, "after a restart")


def destinations(app):
    """Keep both contribution forms while moving between two Guild Forges."""
    project = dict(key=0, started=NOW, turns=49_500, goods=[190]+[0]*6,
                   shares=[[2, 49_500, 190, 0, 0, 0, 0, 0, 0]])
    state = hall(project=project)
    state["last"] = 2
    state["guilds"].append(state["guilds"][0] | dict(id=2, name="Red Oak", tag="RO", leader=3))
    state["seats"][2][:2] = [2, 3]
    records = group(state)
    outer, base = player(records[BRIAR])
    records[BRIAR] = outer + patch(base, {42: 50, 48: 35})
    with root(records) as save:
        with party.server(app, save) as live:
            b = live.login(B, 2)
            play(b, "gather", node=0, turns=150)
            page = look(b, "/guild/projects")
            gifts = [("turns", fields(b, page, "turns", amount=50_000)),
                     ("materials", fields(b, page, "materials", item=1, amount=1))]
            press(b, "/guild/members", "leave", "You left the guild", guild=1)
            with guard(save):
                for action, form in gifts:
                    after_leaving(b, action, form, 400, "NOT_IN_GUILD")
            press(b, "/guild", "join", "Joined the guild", guild=2)
            with guard(save):
                for action, form in gifts:
                    deny(b, action, form, 409, "STALE_FORM")
            bank = turns(b)
            ore = reduced(b, save, "materials", 10, item=1, amount=25)
            with writes(save, BRIAR):
                confirm_gift(b, save, "turns", 500, "Contributed 500 turns", amount=1000)
            require(turns(b) == bank-500, "only the remaining turns")
            with guard(save):
                deny(b, "materials", ore, 409, "STALE_FORM")
            with writes(save, BRIAR):
                view = confirm_gift(b, save, "materials", 10, "Contributed 10 ore", item=1, amount=25)
            require("You: 200 / 200 ore" in view.html and "Copper Ore" not in view.html, "category limit")
            with writes(save, BRIAR):
                confirm_gift(b, save, "materials", 35, "Contributed 35 ingot", item=7, amount=40)
            # Ore is left. Change the price of smelting it twice in the new guild.
            play(b, "travel", destination=0)
            leader = live.login(C, 2)
            with writes(save, HALL):
                press(leader, "/guild/settings", "settings", "Settings saved", mode=0, tax=0, minimum=0, text="")
            paid = open_prices(save, leader, b)
        with guard(save), party.server(app, save, ("party",)) as live:
            require(turns(live.login(B, b.rev)) == paid, "one charge after restart")


def open_prices(save, leader, b):
    """Changing only the guild file must not change a buyer's accepted price."""
    def copper(page):
        view = b.page(b.request(page))
        form = next({c["name"]: c["value"] for c in controls} for path, controls in view.forms
                    if path == b.base+"/play/craft" and any(c["name"] == "recipe" and c["value"] == "0" for c in controls))
        require(list(form) == ["csrf", "player", "rev", "terms", "recipe", "quantity"], "priced batch")
        return form

    old = [copper(page) for page in ("/workshop", "/recipes/0")]
    before = turns(b)
    with writes(save, HALL):
        press(leader, "/guild/settings", "settings", "Settings saved", mode=0, tax=20, minimum=0, text="")
    with guard(save):
        for order in old:
            expect(b.request("/play/craft", order), 409, "STALE_FORM")
        fresh = copper("/workshop")
        require(fresh["terms"] != old[0]["terms"] and turns(b) == before, "new terms before payment")
    with writes(save, BRIAR):
        expect(b.request("/play/craft", fresh), 200)
        b.rev += 1
    with guard(save):
        expect(b.request("/play/craft", fresh), 409, "STALE_FORM")
        require(turns(b) == before-7, "one batch at the new price")
    return before-7


def money(app):
    """Everybody pays with ordinary actions, and one press fills every page."""
    with root(group(hall(tax=10))) as save:
        with party.server(app, save) as live:
            a, b = live.login(A, 2), live.login(B, 2)
            total = 0
            for path, values in (("gather", dict(node=0, turns=150)), ("travel", dict(destination=0)),
                                 ("travel", dict(destination=1)), ("gather", dict(node=1, turns=90))):
                with writes(save, BRIAR):
                    total += play(b, path, **values)//10
                require(facts(a)["treasury"] == total == facts(b)["treasury"], "tax in the treasury")
            require(f"Contributed {total:,} turns" in look(a, "/guild/members").html, "own part")
            # The board counts from the moment it is opened.
            with writes(save, HALL):
                view = press(b, "/guild/contracts", "contracts", "This week’s contracts are on the board", guild=1)
            require(view.html.count('aria-label="Progress"') == 3 and not offered(b, view, "reroll"), "three contracts")
            with guard(save):
                deny(b, "contracts", order(b, guild=1), 409, "CONTRACTS_ALREADY_DRAWN")
                deny(b, "start", order(b, project=0), 403, "INSUFFICIENT_ROLE")
                deny(a, "upgrade", order(a, kind=0, tier=1), 400, "INSUFFICIENT_TREASURY")
            with writes(save, HALL):
                press(a, "/guild/projects", "start", "Guild Forge project started", project=0)
            with writes(save, BRIAR):
                view = press(b, "/guild/projects", "turns", "Contributed 1,500 turns", amount=1500)
            require("You: 1,500 / 50,000 turns" in view.html, "own turns")
            with guard(save):
                require("1,500 / 150,000" in look(a, "/guild/projects").html, "project of everybody")
                form = dict(fields(b, look(b, "/guild/projects"), "turns", amount=0))
                form.pop("edit")  # Raw orders still go through the server's cap checks.
                for amount, code in (("0", "INVALID_AMOUNT"), ("-1", "INVALID_AMOUNT"), ("x", "INVALID_AMOUNT"), ("49000", "TURN_CAP_EXCEEDED")):
                    deny(b, "turns", {**form, "amount": amount}, 400, code)
                deny(a, "bank", order(a, project=0, amount=1), 400, "INVALID_TURN_SOURCE")
            # The ore from the first node.
            view = look(b, "/guild/projects")
            owned = re.search(r'Copper Ore \(ore\) — (\d+) owned</p><label>Amount \(max (\d+)\)', view.html)
            require(owned and owned[1] == owned[2], "own materials")
            with writes(save, BRIAR):
                view = press(b, "/guild/projects", "materials", f"Contributed {owned[1]} ore", item=1, amount=owned[1])
            require(f"{owned[1]} / 1,000" in view.html and "Copper Ore" not in view.html, "materials given")
            last = [facts(client) for client in (a, b)]
        with guard(save), party.server(app, save, ("party",)) as live:
            again = [live.login(A, a.rev), live.login(B, b.rev)]
            require([facts(client) for client in again] == last, "the same guild after a restart")


def order(client, /, **values):
    """A form about guild property that the page does not offer. It carries the
    number of the guild file, as the button to leave or remove somebody does."""
    view = look(client, "/guild/members")
    rev = next(c["value"] for path, controls in view.forms for c in controls
               if "/play/guild-" in path and c["name"] == "rev")
    return [("csrf", client.csrf), ("player", client.name), ("rev", rev), *values.items()]


def spending(app):
    """A guild that is old enough for every upgrade and for another path."""
    rich = hall(level=25, treasury=575_000, tax=5)
    with root(group(rich)) as save, party.server(app, save) as live:
        a, b = live.login(A, 2), live.login(B, 2)
        with writes(save, HALL):
            view = press(a, "/guild/upgrades", "upgrade", "XP Boost (Tier 25) activated for 2h", kind=0, tier=25)
        require("Active · 2h" in view.html and facts(a)["treasury"] == 555_000, "upgrade")
        with guard(save):
            require(not any(path.endswith("upgrade") for path, _ in look(b, "/guild/upgrades").forms), "for officers")
            deny(a, "upgrade", order(a, kind=0, tier=1), 400, "UPGRADE_ALREADY_ACTIVE")
            deny(a, "upgrade", order(a, kind=1, tier=2), 400, "INVALID_UPGRADE_TIER")
        with writes(save, HALL):
            press(a, "/guild/specialization", "choose", "Warfare specialization selected", path=1)
        with guard(save):
            require(not any("respec" in path for path, _ in look(b, "/guild/specialization").forms), "for the leader")
        with writes(save, HALL):
            press(a, "/guild/specialization", "respec", "Specialization changed to Industry", path=2)
        require(facts(a)["treasury"] == 55_000, "respec price")
        with guard(save):
            form = fields(a, look(a, "/guild/specialization"), "respec", path=3)
            deny(a, "respec", form, 400, "INSUFFICIENT_TREASURY")
            html = look(b, "/guild/log").html
            require(all(text in html for text in ("XP Boost (Tier 25) activated for 2h", "Warfare specialization selected",
                    "Specialization changed from warfare to Industry (cost: 500,000 turns)")), "history")
        # Any member may spend the treasury, but only on the War Room.
        c = live.login(NAMES[2], 2)
        with writes(save, HALL):
            press(a, "/guild/projects", "start", "War Room project started", project=1)
        with writes(save, HALL):
            press(c, "/guild/projects", "bank", "The guild bank contributed to the project", project=1, amount=30_000)
        with guard(save):
            require(facts(a)["treasury"] == 25_000 and "30,000 / 150,000" in look(b, "/guild/projects").html, "paid by the guild")
            deny(c, "bank", order(c, project=1, amount=25_001), 400, "INSUFFICIENT_GUILD_TURNS")
        # Up, down, out and in again, because this guild is open to everybody.
        for action, notice in (("promote", "promoted to officer"), ("demote", "demoted to member"), ("kick", "was kicked")):
            with writes(save, HALL):
                press(a, "/guild/members", action, "Cedar "+notice, target=3)
        with guard(save):
            require("You are not in a guild" in look(c).html, "removed")
            for tab in ("log", "upgrades", "contracts", "projects", "specialization"):
                expect(c.request("/guild/"+tab), 403, "NOT_IN_GUILD")
        with writes(save, HALL):
            press(c, "/guild", "join", "Joined the guild", guild=1)
        require(facts(c)["members"] == "3/22", "a member again")


def replacements(app):
    """Two replacements can bring the old kind back. So can a new board."""
    sunday = MONDAY + 14*86_400_000 - 1
    state = hall(level=10)
    state["seed"] = 19
    for seat in state["seats"][1:]:
        seat[1] = 2
    with root(group(state)) as save:
        with party.server(app, save) as live:
            for name in NAMES:
                play(live.login(name, 2), "quest-open")
        with replaced.object(party, "NOW", sunday):
            with party.server(app, save, ("party",)) as live:
                for name in NAMES:
                    play(live.login(name, 3), "travel", destination=0)
            for member in (ALDER, BRIAR, CEDAR):
                fund_tokens(save.with_name(member))
            funded = contents(save)
            with party.server(app, save, ("party",)) as live:
                a, b, c = (live.login(name, 11) for name in NAMES)
                board = press(a, "/guild/contracts", "contracts", "This week’s contracts are on the board", guild=1)
                saved = fields(a, board, "reroll", contract=2)
                for officer in (b, c):
                    press(officer, "/guild/contracts", "reroll", "Spent 20 tokens", contract=2)
                with guard(save):
                    fresh = fields(a, look(a, "/guild/contracts"), "reroll", contract=2)
                    require(dict(saved)["kind"] == dict(fresh)["kind"] == "2", "same kind again")
                    deny(a, "reroll", saved, 400, "INVALID_CONTRACT")
                used = used_reroll(c, [("csrf", c.csrf), ("player", C), *fresh[2:]])
                press(a, "/guild/members", "transfer", "Leadership transferred to Briar", target=2)
                press(b, "/guild/members", "kick", "Alder was kicked", target=1)
                press(b, "/guild/members", "kick", "Cedar was kicked", target=3)
                with guard(save):
                    after_leaving(a, "reroll", saved, 403, "INSUFFICIENT_GUILD_ROLE")
                    after_leaving(c, "reroll", used, 400, "WEEKLY_LIMIT_REACHED")
    # Fork the same group before the first draw, with the Sunday seed.
    state["seed"] = 11
    with root(funded | {HALL: encode_hall(state)}) as save:
        with replaced.object(party, "NOW", sunday), party.server(app, save, ("party",)) as live:
            a = live.login(A, 11)
            board = press(a, "/guild/contracts", "contracts", "This week’s contracts are on the board", guild=1)
            old = fields(a, board, "reroll", contract=0)
        with replaced.object(party, "NOW", sunday+1), party.server(app, save, ("party",)) as live:
            a, b = live.login(A, 11), live.login(B, 11)
            press(b, "/guild/contracts", "contracts", "This week’s contracts are on the board", guild=1)
            with guard(save):
                fresh = fields(a, look(a, "/guild/contracts"), "reroll", contract=0)
                require(dict(old)["kind"] == dict(fresh)["kind"] == "6", "same kind next week")
                deny(a, "reroll", [*fresh[:2], *old[2:]], 400, "INVALID_CONTRACT")


def fund_tokens(path):
    outer, base = player(path.read_bytes())
    words = outer.split(b" ")
    at = words.index(b"PR22")
    for place, new in ((2, int(words[at+2])+7), (5, 45), (6, 45)):  # Paid actions, tokens, their sum.
        words[at+place] = str(new).encode()
    path.write_bytes(b" ".join(words) + patch(base, {0: 11}))


def rerolls(app):
    """A week on the quest board. Its rewards are supplied, everything else is played."""
    later = NOW+7*86_400_000
    with root(group(hall())) as save:
        with party.server(app, save) as live, writes(save, ALDER):
            play(live.login(A, 2), "quest-open")
        with replaced.object(party, "NOW", later):
            with party.server(app, save, ("party",)) as live, writes(save, ALDER):
                play(live.login(A, 3), "travel", destination=0)
            fund_tokens(save.with_name(ALDER))
            with party.server(app, save, ("party",)) as live:
                a, b = live.login(A, 11), live.login(B, 2)
                with writes(save, HALL):
                    press(b, "/guild/contracts", "contracts", "This week’s contracts are on the board", guild=1)
                before = look(a, "/guild/contracts")
                form = fields(a, before, "reroll", contract=0)
                with guard(save):
                    require(not offered(b, look(b, "/guild/contracts"), "reroll"), "for officers")
                    empty = [("csrf", b.csrf), ("player", B), ("rev", b.rev), *form[3:]]
                    deny(b, "reroll", empty, 400, "INSUFFICIENT_TOKENS")
                    for field in ("guild", "week", "kind", "target", "xp", "treasury", "renown"):
                        other = [(k, int(v)+1 if k == field else v) for k, v in form]
                        deny(a, "reroll", other, 400, "INVALID_CONTRACT")
                press(a, "/guild/members", "promote", "Briar promoted to officer", target=2)
                short = look(b, "/guild/contracts")
                require(not offered(b, short, "reroll") and short.html.count("20 quest tokens") == 1,
                        "an officer without tokens sees the price once")
                press(a, "/guild/members", "kick", "Briar was kicked", target=2)
                with guard(save):
                    after_leaving(b, "reroll", empty, 400, "INSUFFICIENT_TOKENS")
                press(b, "/guild", "join", "Joined the guild", guild=1)
                with writes(save, ALDER):
                    after = press(a, "/guild/contracts", "reroll", "Spent 20 tokens", contract=0)
                require(before.html.count("Renown</p>") == after.html.count("Renown</p>") == 3
                        and after.html.count("+0 Renown") == 1, "one other contract")
                require(look(b, "/guild/contracts").html.count("+0 Renown") == 1, "the same for everybody")
                with guard(save):
                    rest = used_reroll(a, form)
                    deny(a, "reroll", rest, 400, "WEEKLY_LIMIT_REACHED")
                    require("Quest tokens · 25" in a.request("/quest-shop")[2].decode(), "tokens left")
                last = a.rev
            with guard(save), party.server(app, save, ("party",)) as live:
                require(look(live.login(A, last), "/guild/contracts").html.count("+0 Renown") == 1, "after a restart")
                log = look(live.login(B, 2), "/guild/log").html
                require(re.search(r"Contract rerolled from [^<]+ to [^<]+ by " + re.escape(A) + r"</p>", log),
                        "another member can identify the buyer and both contracts")


def edges(app):
    """What is exactly enough, and what one action completes."""
    with root(group() | {ALDER: hero(A, turns=49_999), BRIAR: hero(B, turns=50_000)}) as save, party.server(app, save) as live:
        a, b = live.login(A, 2), live.login(B, 2)
        new = dict(name="Exact", tag="EX", text="")
        with guard(save):
            deny(a, "create", fields(a, look(a), "create", **new), 400, "INSUFFICIENT_TURNS")
        with writes(save, BRIAR):
            press(b, "/guild", "create", "Guild created · Spent 50,000 turns", **new)
        require(turns(b) == 0 and facts(b)["level"] == 1, "the whole bank")
    # The treasury has room for one turn, and a contract needs one more victory.
    goals = [[0, 2000, 500, 5000, 50, 1999, 0], [5, 10_000, 500, 5000, 50, 0, 0], [6, 500_000, 500, 5000, 50, 0, 0]]
    with root(group(hall(treasury=214_999, week=MONDAY, contracts=goals))) as save:
        with party.server(app, save) as live:
            a, b, c = (live.login(name, 2) for name in NAMES)
            for _ in range(2):
                with writes(save, BRIAR):
                    require(play(b, "gather", node=0, turns=60) == 34, "the whole tax")
                require(facts(a)["treasury"] == 215_000 and "Contributed 1 turn in tax" in look(a, "/guild/members").html, "one turn fits")
            with writes(save, CEDAR):
                require(play(c, "fight", mob=1) == 50, "a fight without tax")
            require(look(a, "/guild/contracts").html.count("<span>Complete</span>") == 1, "a contract by one victory")
            last = facts(a), ranked(a)
            require(last[0]["treasury"] == 220_000 and last[1] == [[("[IO] Iron Oath", n, 3)] for n in (3, 50, 3)],
                    "rewards above the limit of the treasury")
        with guard(save), party.server(app, save, ("party",)) as live:
            a = live.login(A, 2)
            require((facts(a), ranked(a)) == last, "after a restart")


def bonuses(app):
    """What a guild buys and builds helps its active members, and not a moment longer."""
    given = ((50_000, 200, 200), (50_000, 200, 200), (40_000, 200, 97), (0, 150, 0))
    project = dict(key=2, started=NOW, turns=140_000, goods=[0, 0, 0, 750, 497, 0, 0],
                   shares=[[i+1, spent, 0, 0, 0, planks, herbs, 0, 0] for i, (spent, planks, herbs) in enumerate(given)])
    first = group(hall(level=25, treasury=575_000, tax=0, names=CROWD, project=project), names=CROWD)
    outer, base = player(first[DOGWOOD])
    first[DOGWOOD] = outer + patch(base, {44: 3})
    # Somebody in town who has to pay for the way out, with ore for sixty ingots.
    traveller = hunter(B, 0, turns=64_800, character_xp=40_000, points=24)
    traveller.base[42] = 120
    first[BRIAR] = traveller.encode()
    with root(first) as save, party.server(app, save, ("party",), CROWD) as live:
        a, d = live.login(A, 2), live.login("Dogwood", 2)
        with writes(save, HALL):
            press(a, "/guild/upgrades", "upgrade", "XP Boost (Tier 25) activated for 2h", kind=0, tier=25)
        # Another member gives turns while Dogwood is reading the reduced offer.
        pending = reduced(d, save, "turns", 10_000, amount=60_000)
        c = live.login(C, 2)
        with writes(save, CEDAR):
            press(c, "/guild/projects", "turns", "Contributed 1,000 turns", amount=1_000)
        with guard(save):
            view = look(d, reply=d.request("/play/guild-turns", pending), notice="You can contribute 9,000 turns")
            updated = fields(d, view, "turns", amount=9_000)
        with writes(save, DOGWOOD):
            submit(d, "turns", updated, "Contributed 9,000 turns")
            view = confirm_gift(d, save, "materials", 3, "Contributed 3 herb", item=3, amount=201)
        require("Completed Projects" in view.html and "Scout Network · Done" in look(a, "/guild/projects").html, "the last herb")
        last = contents(save)

    def trial(records, late=0):
        """What the traveller learns from these ingots and pays for the way."""
        with (root(records) as save, replaced.object(party, "NOW", NOW+late),
              party.server(app, save, ("party",), CROWD) as live):
            b = live.login(B, 100)
            play(b, "craft", recipe=0, quantity=60)
            learned = int(player(contents(save)[BRIAR])[1].split()[23]) - 40_000
            return learned, play(b, "travel", destination=1)

    # Eight active members learn 12% more, and the scouts shorten a way by a tenth.
    require(trial(first) == (144, 50) and [trial(last, late) for late in (0, 2*HOUR-1, 2*HOUR, 48*HOUR-1, 48*HOUR)] ==
            [(161, 45), (161, 45), (144, 45), (144, 45), (144, 50)], "two hours and two days")


def arena(app):
    """The contract for Arena wins counts a defender's win and nothing else."""
    goals = [[7, 1000, 500, 5000, 50, 998, 0], [5, 10_000, 500, 5000, 50, 0, 0], [6, 500_000, 500, 5000, 50, 0, 0]]
    count, won = 998, Counter()
    # The check of interrupted fights also sends a letter, which needs a friend and 25 gold.
    first = group(hall(week=MONDAY, contracts=goals), levels=(12, 12, 12)) | {GROUP: pvp.FRIENDS}
    outer, base = player(first[ALDER])
    first[ALDER] = outer + patch(base, {21: pvp.GOLD})
    with root(first) as save:
        with party.server(app, save) as live:
            for name in NAMES:
                play(live.login(name, 2), "travel", destination=0)
        for n, (a, b) in enumerate(pair for turn in range(6) for pair in pvp.PAIRS[turn % 2]):
            at = NOW + n//3*6*HOUR
            with pvp.server(app, save, at, ("party",)) as live:
                seat = pvp.Seat(live, save, NAMES[a-1])
                before = pvp.files(save)
                seat.act("fight", b)
                after = pvp.files(save)
                require(pvp.changed(before, after) == {pvp.ARENA, FILES[a-1], FILES[b-1]}, "files of a fight")
                wins = [sum(line[2] for line in pvp.standings(state[pvp.ARENA])[i-1:i]) if pvp.ARENA in state else 0
                        for i in (a, b) for state in (before, after)]
                defended = wins[3]-wins[2]
                won.update(attacker=wins[1]-wins[0], defender=defended)
                # A completed contract counts no further.
                last, count = count+defended == 1000 > count, min(count+defended, 1000)
                view, own = look(seat.client, "/guild/contracts"), facts(seat.client)
                require(f"{count:,} / 1,000" in view.html, "only a won defence counts")
                done = count >= 1000
                require((view.html.count("<span>Complete</span>"), own["treasury"], own["level"]) ==
                        ((1, 5000, 3) if done else (0, 0, 1)), "the reward comes once")
            if last:
                # A stop after any file of the fight that completes the contract.
                record = pvp.pending(before, 0, a, b, at)
                pvp.recovered(app, before, after, record, (FILES[a-1], FILES[b-1]), at)
            if done and won["attacker"]:
                break
        require(done and won["attacker"], "both ends seen")


def rooms(app):
    """A fight in a room keeps the bonuses of its first round, also for
    somebody who leaves the guild before the last."""
    goals = [[0, 2000, 500, 5000, 50, 0, 0], [5, 10_000, 500, 5000, 50, 0, 0], [6, 500_000, 500, 5000, 50, 0, 0]]
    # Its third tier of Warfare gives 15% experience and damage.
    warriors = hall(level=40, path=1, week=MONDAY, contracts=goals)
    # Five opponents in Deep Forest teach enough to show it.
    first = group()
    first[BRIAR] = hunter(B, 2, stats=(50, 50, 0, 0, 0, 0), turns=20_000).encode()
    with root(first) as save:
        with party.server(app, save) as live:
            play(live.login(B, 100), "explore", tier=1, turns=2500)
        found = contents(save)

    def told(client):
        """The report without the links and the token of this login."""
        return look(client, "/room-log").html.replace(client.base, "").replace(client.csrf, "")

    def fight(state, way):
        """What the room teaches, and how many it held."""
        with root(group(state) | found) as save:
            with party.server(app, save) as live:
                b = live.login(B, 101)
                if way == "template":
                    play(b, "template-new", name="Heavy", normal=1, condition=0, resource=1, threshold=50, effect="", then=50)
                    spent = play(b, "world-room", site=5)
                else:
                    spent = play(b, "site-start", map=1, site=5)
                    if way == "leave" and state:
                        with writes(save, HALL):
                            press(b, "/guild/members", "leave", "You left the guild", guild=1)
            with party.server(app, save, ("party",)) as live:
                b = live.login(B, b.rev)
                while "No fight in progress" not in look(b, "/site-fight").html:
                    with writes(save, BRIAR):
                        spent += play(b, "site-round", target=0)
                report = told(b)
                require("Room 1 cleared" in report and ("Fought by hand" in report) == (way != "template"), "a whole room")
                if state:
                    a = live.login(A, 2)
                    require(f"{0 if way == 'leave' else spent//50} / 2,000" in look(a, "/guild/contracts").html, "victories for the contract")
                    require("<span>Guild XP</span><span>0 / " in look(a).html, "no guild experience")
            with guard(save), party.server(app, save, ("party",)) as live:
                require(told(live.login(B, b.rev)) == report, "report after a restart")
            return int(re.search(r"\+(\d+) Melee XP", report)[1]), spent//50

    for way in ("stay", "leave", "template"):
        (alone, foes), helped = fight(None, way), fight(warriors, way)
        require(foes > 0 and helped == (alone*115//100, foes) and helped[0] > alone, "a room with "+way)


REFUSED = """
Alder create name=Another tag=AN text= ALREADY_IN_GUILD
Fern join guild=9 GUILD_NOT_FOUND
Fern join guild=4 GUILD_FULL
Fern request guild=1 NOT_INVITE_ONLY
Fern request guild=2 LEVEL_TOO_LOW
Fern request guild=3 REQUEST_ALREADY_SENT
Fern leave guild=0 NOT_IN_GUILD
Fern turns guild=1 project=0 amount=1 NOT_IN_GUILD
Fern bank project=1 amount=1 NOT_IN_THIS_GUILD
Gorse join guild=1 GUILD_MEMBER_LEVEL
Alder accept target=6 REQUEST_NOT_FOUND
Alder kick target=1 SELF_KICK
Alder kick target=5 TARGET_NOT_IN_GUILD
Briar kick target=1 CANNOT_KICK_LEADER
Briar kick target=3 OFFICER_CANNOT_KICK
Alder promote target=2 ALREADY_OFFICER
Briar promote target=4 NOT_LEADER
Alder demote target=4 NOT_OFFICER
Alder transfer target=5 TARGET_NOT_IN_GUILD
Dogwood reject target=6 INSUFFICIENT_ROLE
Alder settings guild=2 mode=0 tax=5 minimum=0 text= WRONG_GUILD
Alder settings guild=1 mode=0 tax=21 minimum=0 text= INVALID_TAX_RATE
Alder disband guild=2 WRONG_GUILD
Alder upgrade kind=5 tier=1 INVALID_UPGRADE
Alder upgrade kind=0 tier=25 GUILD_LEVEL_TOO_LOW
Alder start project=10 INVALID_PROJECT
Alder start project=1 PROJECT_ALREADY_ACTIVE
Elder start project=3 PREREQUISITES_NOT_MET
Hazel start project=0 PROJECT_ALREADY_COMPLETED
Alder turns guild=1 project=1 amount=1 PROJECT_NOT_ACTIVE
Alder turns guild=1 project=0 amount=1 TURN_GOAL_COMPLETE
Alder materials guild=1 project=0 item=1 amount=1 CATEGORY_COMPLETE
Alder materials guild=1 project=0 item=2 amount=1 INVALID_MATERIAL
Alder materials guild=1 project=0 item=4294967295 amount=1 NOT_FOUND
Alder materials guild=1 project=1 item=4294967295 amount=1 PROJECT_NOT_ACTIVE
Alder materials guild=1 project=0 item=7 amount=1 MATERIAL_CAP_EXCEEDED
Alder choose path=4 INVALID_SPECIALIZATION
Alder respec path=1 NO_SPECIALIZATION
Elder choose path=1 SPECIALIZATION_LOCKED
Hazel choose path=2 SPECIALIZATION_EXISTS
Hazel respec path=1 SAME_SPECIALIZATION
"""


def refusals(app):
    """Forms that no page offers, for four guilds and two players without one."""
    names = (*CROWD, *(f"Rowan{letter}" for letter in "abcdefghij"))
    project = dict(key=0, started=NOW, turns=150_000, goods=[1000, 399, 0, 0, 0, 0, 0],
                   shares=[[i+1, 30_000, 200, ingots, 0, 0, 0, 0, 0] for i, ingots in enumerate((200, 199, 0, 0, 0))])
    state = hall(level=10, names=names, project=project)
    one = state["guilds"][0]
    state["guilds"] += [one | dict(id=2, name="Second", tag="SE", leader=5, mode=1, minimum=50, level=1, project=None),
                        one | dict(id=3, name="Third", tag="TH", leader=8, mode=1, path=1, project=None, built=[[0, NOW, NOW]]),
                        one | dict(id=4, name="Fourth", tag="FO", leader=9, level=1, project=None)]
    roles = [(1, 3), (1, 2), (1, 2), (1, 1), (2, 3), (0, 0), (0, 0), (3, 3), (4, 3), *[(4, 1)]*9]
    state["seats"] = [[guild, role, *([NOW, NOW] if guild else [0, 0]), 0, 0, 0, 0, 0] for guild, role in roles]
    # Fern still waits for an answer, and Dogwood has joined another guild since.
    state.update(last=4, requests=[[3, 6, 0, NOW], [3, 4, 0, NOW]])
    levels = [9 if name == "Gorse" else 20 for name in names]
    with root(group(state, levels, names)) as save, party.server(app, save, ("party",), names) as live:
        clients = {name: live.login(name, 2) for name in (*CROWD[:2], *CROWD[3:])}

        def refuse(name, action, code, /, rev=1, **values):
            client = clients[name]
            paid = action in ("create", "turns", "materials")
            form = [("csrf", client.csrf), ("player", name), ("rev", client.rev if paid else rev), *values.items()]
            deny(client, action, form, 403 if code in FORBIDDEN else 404 if code in ABSENT else 400, code)

        with guard(save):
            for line in REFUSED.strip().splitlines():
                name, action, *values, code = line.split()
                refuse(name, action, code, **dict(value.split("=") for value in values))
        # The only refusal with an effect. It closes the request.
        with writes(save, HALL):
            refuse("Hazel", "accept", "APPLICANT_IN_GUILD", target=4)
        with guard(save):
            refuse("Hazel", "reject", "REQUEST_NOT_FOUND", rev=2, target=4)


def full_campaign(app):
    """A campaign that can hold no more acts first writes the guild file. A stop
    between both writes changes nothing that anybody sees."""
    project = dict(key=0, started=NOW, turns=0, goods=[0]*7, shares=[])
    with root(group(hall(tax=10, project=project))) as save:
        with party.server(app, save) as live:
            b = live.login(B, 2)
            halves = []

            def act(ordinary):
                """One more act of Briar, and whether the guild file was written."""
                before, raw, rev = party.snapshot(save), contents(save), b.rev
                if ordinary:
                    require(play(b, "gather", node=0, turns=60) == 34, "one taxed action")
                else:
                    press(b, "/guild/projects", "turns", "Contributed 1 turn", amount=1)
                after = party.snapshot(save)
                changed = {p.name for p in after if before.get(p) != after.get(p)}
                require(changed in ({BRIAR}, {BRIAR, HALL}), "written files")
                if HALL in changed:
                    halves.append((rev, raw, {**raw, HALL: contents(save)[HALL]}))
                return HALL in changed

            # First an ordinary action finds no room, then a contribution.
            require([act(False) for _ in range(ENTRIES)] == [False]*ENTRIES and act(True), "room for these acts")
            require([act(False) for _ in range(ENTRIES-1)] == [False]*(ENTRIES-1) and act(False), "and for these")
        for (rev, raw, between), through in zip(halves, (ENTRIES, 2*ENTRIES)):
            old, new = (decode_hall(records[HALL]) for records in (raw, between))
            require((new["revision"], new["through"], new["marks"]) == (old["revision"]+1, through, [0, through, 0]), "stored acts")
            seen = []
            for records in (raw, between):
                with root(records) as copy, guard(copy), party.server(app, copy, ("party",)) as live:
                    client = live.login(B, rev)
                    pages = (look(client, path).html for path in ("/guild", "/guild/members", "/guild/projects", "/guild/log"))
                    # Without tokens and revisions, which only forms carry.
                    seen.append([re.sub(r'"/w/[0-9a-f]{32}|value="[0-9a-f]{64}"|name="rev" value="\d+"', "", html) for html in pages])
            require(seen[0] == seen[1] and "You: " in seen[0][2], "nothing visible between both writes")


def races(app):
    for lost in (False, True):
        with root(group(hall())) as save:
            with party.server(app, save) as live:
                a, b = live.login(A, 2), live.login(B, 2)
                up = fields(a, look(a, "/guild/members"), "promote", target=3)
                away = fields(b, look(b, "/guild/members"), "leave", guild=1)
                won = "promote"
                with writes(save, HALL):
                    if lost:
                        a.request("/play/guild-promote", up, abandon=True)
                        deadline = monotonic()+5
                        while decode_hall(contents(save, polling=True)[HALL])["revision"] == 1:
                            require(monotonic() < deadline, "lost reply")
                            sleep(.01)
                    else:
                        start = Barrier(2, timeout=5)

                        def send(job):
                            client, action, form = job
                            start.wait()
                            return client.request("/play/guild-"+action, form)[0]

                        with ThreadPoolExecutor(2) as pool:
                            codes = list(pool.map(send, ((a, "promote", up), (b, "leave", away))))
                        require(sorted(codes) == [200, 409], "one decision at a time")
                        won = ("promote", "leave")[codes.index(200)]
                with guard(save):
                    deny(a, "promote", up, 409, "STALE_FORM")
                    deny(b, "leave", away, 409, "STALE_FORM")
            # What was answered is stored: Cedar is an officer, or Briar is gone.
            _, briar, cedar = decode_hall(contents(save)[HALL])["seats"]
            require((briar[0], cedar[1]) == ((1, 2) if won == "promote" else (0, 1)), "the answered decision")
            with guard(save), party.server(app, save, ("party",)) as live:
                require(facts(live.login(A, 2))["members"] == ("3/10" if won == "promote" else "2/10"), "the winner stays")


def conflicts(app):
    # Somebody else replaces a file. The next change of any kind stops the game, and so do the rankings.
    other = encode_hall(hall(treasury=1))
    for act in ("guild", "ordinary", "ranking"):
        with root(group(hall())) as save, party.server(app, save) as live:
            a = live.login(A, 2)
            form = fields(a, look(a, "/guild/members"), "promote", target=2)
            new = save.with_name("replacement")
            new.write_bytes(other)
            new.replace(save.with_name(HALL))
            with guard(save):
                reply = a.request("/play/guild-promote", form) if act == "guild" else \
                    a.request("/play/gather", a.fields(2, node=0, turns=30)) if act == "ordinary" else \
                    a.request("/leaderboard/guild_level/party/top")
                expect(reply, 503, "SAVE_CONFLICT")
                require(live.proc.wait(timeout=5) == 1, "conflict fail-stop")


def damaged():
    """One undamaged group, and then the same with each kind of damage."""
    good = hall(level=25, treasury=1000)
    raw = encode_hall(good)
    base = group(good)
    yield base
    for bad in (b"", raw[:4], raw[:-1], raw+b"\0", b"X"+raw[1:], raw.replace(b"Briar", b"Brian", 1)):
        yield base | {HALL: bad}

    def altered(**change):
        g = {**good["guilds"][0], **change}
        return base | {HALL: encode_hall({**good, "guilds": [g]})}

    yield altered(level=0)
    yield altered(level=26, xp=10**9)
    yield altered(treasury=575_001)
    yield altered(tax=21)
    yield altered(mode=3)
    yield altered(name="ab")
    yield altered(tag="io")
    yield altered(leader=2)
    yield altered(id=2)
    yield altered(founded=NOW+1)
    yield altered(path=4)
    yield altered(upgrades=[[2, NOW+1]]+[[0, 0]]*4)
    yield altered(upgrades=[[1, NOW+7_200_001]]+[[0, 0]]*4)
    yield altered(week=MONDAY)
    yield altered(built=[[3, NOW, NOW]])
    yield altered(renown=1)
    for index, seat in ((1, [2, 1, NOW, NOW, 0, 0, 0, 0, 0]), (1, [1, 3, NOW, NOW, 0, 25, 0, 0, 3]),
                        (2, [0, 1, 0, 0, 0, 0, 0, 0, 0]), (2, [1, 1, NOW+1, NOW, 0, 25, 0, 0, 3])):
        seats = list(good["seats"])
        seats[index] = seat
        yield base | {HALL: encode_hall({**good, "seats": seats})}
    for request_ in ([2, 1, 0, NOW], [1, 4, 0, NOW], [1, 2, 3, NOW], [1, 2, 0, NOW+1]):
        yield base | {HALL: encode_hall({**good, "requests": [request_]})}
    yield base | {HALL: encode_hall({**good, "revision": 0})}
    yield base | {HALL: encode_hall({**good, "marks": [1, 0, 0]})}
    yield base | {HALL: encode_hall({**good, "created": NOW-1})}


def parted(app):
    """A campaign and a guild file that do not belong together are refused."""
    state = hall()
    state.update(through=1, marks=[1, 0, 0])
    for paid in (False, True):
        with root(interrupted(REPLY, paid) | {HALL: encode_hall(state)}) as save:
            pvp.refused(app, save, NOW, "INVALID_SAVE")
    with root(group(hall(tax=10))) as save:
        with party.server(app, save) as live:
            a, b = live.login(A, 2), live.login(B, 2)
            old = contents(save)
            play(b, "gather", node=0, turns=100)
            paid = contents(save)
            press(a, "/guild/members", "promote", "Cedar promoted to officer", target=3)
            stored = contents(save)
            play(b, "travel", destination=0)
            last = contents(save)
        pairs = ({**last, BRIAR: old[BRIAR]}, {**last, HALL: old[HALL]}, {**stored, BRIAR: old[BRIAR]},
                 {k: v for k, v in last.items() if k != HALL}, {**last, CEDAR: paid[BRIAR]})
        # The last one gives a member the campaign of somebody else.
        for records, reason in zip(pairs, ["INVALID_SAVE"]*4 + ["CHARACTER_UNAVAILABLE"], strict=True):
            with root(records) as copy:
                pvp.refused(app, copy, NOW, reason)
        # Alone, each of these moments is a valid group.
        for records in (old, paid, stored, last):
            with root(records) as copy, guard(copy), party.server(app, copy, ("party",)):
                pass
        return len(pairs) + 2


def compatibility(app):
    with fixture(encode(1, HERO)) as save, guard(save), instance(*app, save.parent, NOW) as (port, _):
        status, body = request(port, "/")
        require(status == 200 and b'href="/guild' not in body and request(port, "/guild")[0] != 200, "no guilds alone")
    # Nobody without a guild gets another save than before.
    with root(group()) as save, party.server(app, save) as live:
        b = live.login(B, 2)
        with guard(save):
            look(b)
        with writes(save, BRIAR):
            play(b, "gather", node=0, turns=30)
        require(b"PR33" not in contents(save)[BRIAR] and HALL not in contents(save), "old form")


def run(app):
    compatibility(app)
    founding(app)
    ranking(app)
    destinations(app)
    money(app)
    spending(app)
    rerolls(app)
    replacements(app)
    edges(app)
    bonuses(app)
    arena(app)
    rooms(app)
    refusals(app)
    full_campaign(app)
    races(app)
    conflicts(app)
    pairs = parted(app)
    texts = (Path(__file__).parents[1] / "app/src/guild_page.rt").read_text(encoding="utf-8")
    require(set(re.findall(r'^    \("([A-Z_]+)", \d{3}, "', texts, re.M)) <= denied, "every refusal of a guild")
    good, *bad = damaged()
    with root(good) as save, guard(save), party.server(app, save, ("party",)):
        pass
    digest = sha256()
    for index, records in enumerate(bad):
        for name in sorted(records):
            digest.update(name.encode() + records[name])
        try:
            with root(records) as save:
                pvp.refused(app, save, NOW, "INVALID_SAVE" if index else "save file is empty")
        except Exception:
            raise SystemExit(f"guild_restart damaged root {index+1}") from None
    return dict(campaigns=15, refusals=len(denied), damaged=len(bad), parted=pairs, conflicts=3, races=1, lostReplies=1,
                damaged_sha256=digest.hexdigest(), http=True)


def main(run, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("binary", type=Path)
    parser.add_argument("assets", type=Path)
    args = parser.parse_args()
    try:
        print(canonical(run((args.binary.resolve(), args.assets.resolve()))))
    except Exception as exc:
        # Even parser and helper exception messages may contain private bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            file = Path(tb.tb_frame.f_code.co_filename).stem
            if file.startswith("guild_"):
                lines.append(f"{file}:{tb.tb_lineno}")
            tb = tb.tb_next
        sys.exit("failed at " + ", ".join(lines))


if __name__ == "__main__":
    main(run, __doc__)
