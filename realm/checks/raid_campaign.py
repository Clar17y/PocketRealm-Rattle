"""Whole expeditions over HTTP beside the original's own services.

Run with python3 -B raid_campaign.py BINARY ASSETS. raid-world.mjs carries out
the same orders with the pinned services and, after each one, holds the game's
files against its tables, field by field. Two guilds share the party. Their
members leave, join and change ranks through the pages, and the guilds' own
pages must show what the original's launches, rooms and ends left behind.
Every choice comes from a numbered generator, so a run repeats exactly. Never
print responses, sessions or save bytes.
"""
from base64 import b64encode
from collections import Counter
from html import unescape
import json
from pathlib import Path
from random import Random
import re
import subprocess
from unittest.mock import patch

import friend_restart as party
from friend_restart import NOW, expect, named, require, world
from mail_restart import GROUP, root
from boss_saves import BASE, Save, hunter, member_file, threshold
from guild_restart import HALL, decode_hall, encode_hall, fields as button, hall
import raid_restart
from raid_restart import FIRST, RAIDS, RESUMED
from rotations_restart import library, record, slot

PEOPLE = ("Hazel", "Briar", "Cedar", "Rowan", "Aspen", "Linden", "Maple", "Olive")
EVERYONE = range(1, len(PEOPLE)+1)
# The guild and the rank of everybody at the start. Linden is in no guild.
SEATS = ((1, 3), (1, 2), (1, 1), (1, 1), (1, 1), (0, 0), (2, 3), (2, 1))
LEADERS = (1, 7)
ROLES = (None, "member", "officer", "leader")
LEVEL, VAULT, PRICE = 40, 800_000, 50_000
MEANS = 2*PRICE
MINUTE, WEEK, PAUSE = 60_000, 604_800_000, 64_800_000
RECRUITING, RUNNING = 1, 2
NOBODY = 2**32 - 1
VERBS = ("launch", "join", "start", "round", "sweep", "abandon")
# What a form carries beside the expedition and its place. All others carry a ticked box.
MORE = dict(join={}, round={}, target={"choice": 1}, ally={"choice": 1})
PLAIN = [[0, 0, 0, 0, 50, "-"]]
# The original answers an empty tier with a server error. Both areas of the native
# game share their refusals, so two of them differ from the original's expeditions.
STATUS = {"NO_THEMES": ("NO_THEMES", 400), "WRONG_GUILD": ("WRONG_GUILD", 403)}


# Potions in the order of raid-world.mjs, by their cargo key.
POTIONS = (9, 10, *(BASE + 57 + i for i in range(7)), *(BASE + 276 + i for i in range(5)))


def fill(save, stock):
    """Give a character these potions. Nobody keeps an empty stack."""
    for key, n in zip(POTIONS, stock):
        if n == save.rows().get(key, [0, 0])[0]:
            continue
        if key < 19:
            save.hold(key, n)
        elif key < BASE + 276:
            words = save.parts["PR9"]
            end = 15 + 3*words[14]
            goods = {words[i]: words[i+1:i+3] for i in range(15, end, 3)}
            goods[key-BASE] = [n, goods.get(key-BASE, [0, 0])[1]]
            kept = {k: v for k, v in goods.items() if any(v)}
            words[14:end] = [len(kept), *(w for k in sorted(kept) for w in (k, *kept[k]))]
        else:
            before, rows, orders = save.ledger()
            goods = {row[0]: row[1:] for row in rows}
            goods[key] = [n, *goods.get(key, [0, 0, 0])[1:]]
            kept = {k: v for k, v in goods.items() if any(v)}
            save.parts["PR18"] = [*before, len(kept), *(w for k in sorted(kept) for w in (k, *kept[k])), *orders]
            # A workshop in which nothing ever happened has no section.
            if not any(save.parts["PR18"]):
                del save.parts["PR18"]


def level(xp):
    return next(n for n in range(100, 0, -1) if n == 1 or threshold(n) <= xp)


def told(save):
    """A character as raid-world.mjs takes it."""
    v, rows = save.view(), save.rows()
    rotation = [[n, k, p, t, then, e or "-"] if k else [n, 0, 0, 0, 50, "-"] for n, k, p, t, then, e in v["rotation"]]
    return dict(level=level(save.base[22]), stats=v["stats"], skills=[level(s[0]) for s in v["skills"]], worn=v["worn"],
                broken=v["broken"], rotation=rotation or PLAIN, stock=[rows.get(key, [0])[0] for key in POTIONS],
                turns=save.base[1:4])


def crowd(rng, strength):
    """Members who fight in different ways: strikers, an archer, healers and one who protects the others."""
    aid = library(3, 1, record(1, "Aid", slot(36, 2, 0, 90, then=42), slot(5)), record(2, "Rest", slot(0)))
    wall = library(3, 1, record(1, "Wall", slot(47), slot(3), slot(4), slot(48, 1, 1, 60, then=0)),
                   record(2, "Drink", slot(6), slot(8), slot(9)))
    lead = library(3, 1, record(1, "Lead", slot(49), slot(14), slot(16), slot(2, 8, then=1)),
                   record(2, "Care", slot(1, 7, then=11), slot(10, 1, 1, 50, then=7)))
    kinds = [dict(level=45, stats=(10, 10, 5, 0, 5, 5), style=0), dict(level=30, stats=(5, 0, 20, 0, 5, 9), style=1),
             dict(level=40, stats=(5, 0, 0, 25, 0, 5), style=2, nodes=(38, 42, 46), rotation=aid),
             dict(level=60, stats=(30, 0, 0, 0, 0, 0), style=0, nodes=(56, 57, 54, 59, 60), rotation=wall),
             dict(level=99, stats=(5, 30, 0, 0, 0, 5), style=0, rotation=lead, nodes=(0, 4, 2, 6, 55, 58, 61, 64)),
             dict(level=20, stats=(10, 5, 0, 0, 0, 0)), dict(level=20, stats=(20, 0, 0, 0, 0, 0), style=0, broken=True),
             dict(level=60, stats=(0, 0, 0, 40, 5, 0), style=2)]
    if strength == "new":
        # Maple is one level too low, and Olive cannot pay at first.
        kinds = [dict(level=20, stats=(5, 2, 2, 2, 2, 1 - (i == 6)), style=i % 3) for i in range(8)]
        kinds[7]["turns"] = 250
    if strength == "old":
        grown = ((20, 60, 0, 0, 10, 9), (30, 0, 60, 0, 0, 9), (30, 0, 0, 60, 0, 9), (80, 10, 0, 0, 0, 9),
                 (20, 70, 0, 0, 0, 9), (40, 40, 0, 0, 10, 9), (20, 60, 0, 0, 10, 9), (20, 0, 0, 70, 0, 9))
        kinds = [dict(kind, level=100, stats=stats, broken=False) for kind, stats in zip(kinds, grown)]
    people = [hunter(name, 2, **dict(dict(turns=20_000), **kind)) for name, kind in zip(PEOPLE, kinds)]
    for save in people:
        fill(save, [rng.choice((0, 0, 1, 3)) for _ in POTIONS])
    return people


def halls(means):
    """Two guilds of the same size of treasury, as their file has them."""
    state = hall(level=LEVEL, treasury=means, names=PEOPLE)
    iron = state["guilds"][0]
    sizes = Counter(guild for guild, _ in SEATS)
    state["guilds"].append(dict(iron, id=2, name="Dawn Watch", tag="DW", leader=LEADERS[1], log=[[NOW, 1, LEADERS[1], 0, 0, 0, 0]]))
    state["last"] = 2
    state["seats"] = [[guild, rank, NOW, NOW, 0, LEVEL, 0, 0, sizes[guild]] if guild else [0]*9 for guild, rank in SEATS]
    return encode_hall(state)


class Original:
    """The pinned services, one order at a time."""
    def __init__(self):
        script = Path(__file__).with_name("raid-world.mjs")
        self.proc = subprocess.Popen(["node", "--no-warnings", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def ask(self, order, **what):
        self.proc.stdin.write(json.dumps(dict(order=order, **what)) + "\n")
        self.proc.stdin.flush()
        self.answer = json.loads(self.proc.stdout.readline())
        self.views = self.answer["views"]
        return self.answer


class Story:
    """One party in a private directory and the same party in the original."""
    def __init__(self, app, original, save, people, rng, counts):
        self.app, self.original, self.save, self.rng, self.counts = app, original, save, rng, counts
        self.now, self.clients, self.serving = NOW, {}, None
        self.seats = [dict(guild=guild, role=ROLES[rank], active=NOW if guild else 0) for guild, rank in SEATS]
        self.guilds = [dict(level=LEVEL, treasury=MEANS, upgrades=[[0, 0] for _ in range(5)]) for _ in LEADERS]
        original.ask("open", people=[told(s) for s in people], seats=self.seats, guilds=self.guilds, seed=FIRST, now=NOW)

    def chance(self, p):
        return self.rng.random() < p

    def view(self, guild):
        """What the original says about the last expedition of this guild."""
        return self.original.views[guild-1]

    def members(self, *guilds):
        return [actor for actor in EVERYONE if self.seats[actor-1]["guild"] in guilds]

    def bosses(self, guild):
        return [actor for actor in self.members(guild) if self.seats[actor-1]["role"] != "member"]

    # The game at one moment. Starting it takes the steps that are due.
    def open(self):
        with patch.object(party, "NOW", self.now):
            self.serving = party.server(self.app, self.save, RESUMED, PEOPLE)
            self.live = self.serving.__enter__()

    def close(self):
        if self.serving:
            self.serving.__exit__(None, None, None)
        self.serving, self.clients = None, {}

    def client(self, actor):
        if actor not in self.clients:
            self.clients[actor] = self.live.login(PEOPLE[actor-1], self.character(actor).base[0])
        return self.clients[actor]

    def path(self, name):
        return self.save.with_name(name)

    def files(self):
        names = [RAIDS, HALL, *map(member_file, EVERYONE)]
        return {name: self.path(name).read_bytes() for name in names if self.path(name).exists()}

    def character(self, actor):
        return Save(self.path(member_file(actor)).read_bytes())

    def chronicle(self, leader):
        """Treasury, experience and expeditions as the pages of a guild tell them."""
        client = self.client(leader)
        front, log = (expect(client.request(path), 200).decode() for path in ("/guild", "/guild/log"))
        treasury, xp = (int(re.search(pattern, front)[1].replace(",", "")) for pattern in (
            r"<dt>Treasury</dt><dd>([0-9,]+)/", r"<span>Guild XP</span><span>([0-9,]+) /"))
        lines = re.findall(r'<div class="friend-row"><p>([^<]*)</p><small><time datetime="[^"]*">([^<]*) UTC</time>', log)
        lines = [(unescape(text), at) for text, at in reversed(lines) if "xpedition" in text]
        return dict(treasury=treasury, xp=xp, lines=lines, whole="/guild/log/2" not in log)

    def people(self):
        """What an expedition changes in each character."""
        return [dict(log=s.parts.get("PR34") or [0]*7, stock=told(s)["stock"], turns=s.base[1:4])
                for s in map(self.character, EVERYONE)]

    def same(self, record, characters, guilds=()):
        """Whether every field is what the original has in its tables."""
        return self.original.ask("agree", record=b64encode(record).decode(), created=NOW, names=PEOPLE,
                                 characters=characters, guilds=guilds)["code"] == "OK"

    def agree(self):
        if not self.path(RAIDS).exists():
            require(not any(v["id"] for v in self.original.views), "no record before the first launch")
            return
        guilds = [self.chronicle(LEADERS[i]) for i in range(len(self.guilds))]
        require(self.same(self.path(RAIDS).read_bytes(), self.people(), guilds), "files as the original's tables")
        if not self.counts["kit controls"] and "kit" in self.original.answer:
            wrong = bytearray(self.path(RAIDS).read_bytes())
            wrong[self.original.answer["kit"]] ^= 2
            require(not self.same(wrong, self.people(), guilds), "a kit flag of three is refused")
            self.counts["kit controls"] += 1
        self.counts["compared"] += 1

    def forms(self, actor, verb):
        """The forms with this purpose, exactly as this member's page draws them."""
        client = self.client(actor)
        page = named.Page(expect(client.request("/expeditions"), 200).decode())
        return [(path[len(client.base):], [(c["name"], c["value"]) for c in controls]) for path, controls in page.forms
                if path == client.base + "/play/expedition-" + verb]

    def press(self, actor, verb, form=None):
        """Send one form and give the original the same order. Both must answer alike. Tells whether they accept."""
        path, fields = form
        values = {key: int(value) for key, value in fields if key not in ("csrf", "player", "terms")}
        what = {key: values[key] for key in ("run", "tier", "choice") if key in values}
        if verb == "target":
            what["choice"] = what["choice"] - 1 if what["choice"] else NOBODY
        before, was = self.files(), self.view(self.guild_of(what.get("run", 0)) or self.seats[actor-1]["guild"] or 1)
        status, _, body = self.client(actor).request(path, fields)
        answer = self.original.ask(verb, actor=actor, now=self.now, **what)
        code = answer["code"]
        if code != "OK":
            wanted = STATUS.get(code, (code, answer["status"]))
            if code == "NOT_IN_GUILD" and verb != "launch":
                wanted = "NOT_IN_THIS_GUILD", 403
            require((re.findall(rb"<small>([A-Z_]+)</small>", body), status) == ([wanted[0].encode()], wanted[1]), "refused alike")
            require(self.files() == before, "a refusal writes nothing")
            self.counts["refused " + code] += 1
            return False
        require(status == 200, "accepted like the original")
        self.counts["accepted " + verb] += 1
        self.agree()
        if verb in VERBS and self.rng.random() < .15:
            run, tier = what.get("run", 0), what.get("tier", 0)
            guild = self.seats[actor-1]["guild"]
            command = dict(launch=(0, actor, tier, guild), join=(1, actor, run, guild), start=(2, run, 1, 0),
                           round=(3, run, 0, 0), sweep=(4, run, 0, 0), abandon=(5, run, 0, 0))[verb]
            self.interrupt(before, was, command)
        return True

    def guild_of(self, run):
        """The guild whose last expedition this is, or zero."""
        return next((i for i, v in enumerate(self.original.views, 1) if run and v["id"] == run), 0)

    def forge(self, actor, verb, guild=0, **changes):
        """The same form from somebody to whom the page may not offer it, about the expedition of this or the own guild."""
        own = self.seats[actor-1]["guild"]
        v = self.view(guild or own or 1)
        if verb == "launch":
            fields = dict(rev=self.view(own)["id"] if own else 0, guild=own, tier=1, confirm=1)
        else:
            begun = v["status"] == RUNNING
            place = begun << 31 | v["wipes"] << 29 | v["room"] << 26 | (v["round"] if begun else 0) if v["id"] else 0
            fields = dict(rev=place, run=v["id"]) | MORE.get(verb, {"confirm": 1})
        return self.press(actor, verb, ("/play/expedition-" + verb,
                                        list(self.client(actor).fields(**(fields | changes)).items())))

    def offer(self, actor, verb):
        """Press the button if the page has one, or send its form anyway. It is there for those who may."""
        offers = self.forms(actor, verb)
        accepted = self.press(actor, verb, self.rng.choice(offers)) if offers else self.forge(actor, verb)
        require(bool(offers) == accepted, "offered to those who may")

    def wait(self, ms):
        """Stop the game and start it later. It takes the steps that became due."""
        self.close()
        before, was = self.files(), list(self.original.views)
        self.now += ms
        steps = self.original.ask("tick", now=self.now)["steps"]
        self.open()
        self.agree()
        self.counts["starts"] += 1
        self.counts["steps of the clock"] += len(steps)
        if len(steps) == 1 and self.chance(.15):
            view = was[steps[0]-1]
            self.interrupt(before, view, (1 + view["status"], view["id"], 0, 0))

    def interrupt(self, before, was, command):
        """Stop at different points of the decision that just ended. Every start must end with the same files."""
        after = self.files()
        self.close()
        kind, first = command[:2]
        signed = [actor for actor, _ in was["party"]] if kind > 1 else []
        involved = {0: [first], 1: [first], 2: []}.get(kind, signed)
        # The first of them who is still in the guild speaks for it, or else its first member.
        guild = self.guild_of(first) if kind > 1 else 0
        carrier = (first, 0)[kind] if kind < 2 else next(a for a in (*signed, *EVERYONE) if self.seats[a-1]["guild"] == guild)
        involved = [*involved, *[carrier] * (carrier not in (0, *involved))]
        old = before.get(RAIDS) or raid_restart.record(marks=[0]*len(PEOPLE), names=PEOPLE)
        reads = [before[member_file(actor)] for actor in involved]
        pending = raid_restart.reopened(old, raid_restart.decided(command, *reads, at=self.now, carrier=carrier), PEOPLE)
        # Room in the guild file is made before anything is decided.
        before = before | {HALL: after[HALL]}
        changed = [name for name in map(member_file, EVERYONE) if after[name] != before[name]]
        for written in sorted({0, self.rng.randint(0, len(changed)), len(changed)}):
            for name, raw in (before | {name: after[name] for name in changed[:written]} | {RAIDS: pending}).items():
                self.path(name).write_bytes(raw)
            self.open()
            self.close()
            require(self.files() == after, "one result after an interruption")
            self.counts["interruptions"] += 1
        self.open()

    def decree(self, actor, path, verb, **chosen):
        """Press a button of the guild's pages, and tell the original who is where now."""
        client = self.client(actor)
        page = named.Page(expect(client.request(path), 200).decode())
        expect(client.request("/play/guild-" + verb, button(client, page, verb, confirm=1, **chosen)), 200)
        self.counts["guild " + verb] += 1

    def move(self):
        """Somebody who leads no guild leaves one, joins one or gets another rank."""
        actor = self.rng.choice([a for a in EVERYONE if a not in LEADERS])
        seat = self.seats[actor-1]
        guild, role, joined = seat["guild"], seat["role"], 0
        if not guild:
            guild = joined = self.rng.randint(1, len(self.guilds))
            self.decree(actor, "/guild", "join", guild=guild)
            seat.update(guild=guild, role="member", active=self.now)
        elif self.chance(.4):
            self.decree(actor, "/guild/members", "leave", guild=guild)
            seat.update(guild=0, role=None)
        else:
            self.decree(LEADERS[guild-1], "/guild/members", "promote" if role == "member" else "demote", target=actor)
            seat["role"] = "officer" if role == "member" else "member"
        self.seat(joined=joined)

    def seat(self, order="seat", **more):
        for g, view in zip(self.guilds, self.original.views):
            g["treasury"] = view["treasury"]
        self.original.ask(order, seats=self.seats, guilds=self.guilds, **more)
        self.agree()

    def supply(self):
        """While the game is off, the guilds get other means: turns, upgrades and members who were active lately."""
        self.close()
        state = decode_hall(self.path(HALL).read_bytes())
        for i, g in enumerate(self.guilds):
            row = state["guilds"][i]
            has = self.view(i+1)["treasury"]
            # Launches since the last guild file are still in the campaigns.
            means = min(self.rng.choice((PRICE-1, PRICE, 3*PRICE, VAULT)), VAULT-row["treasury"]+has)
            row["treasury"] += means-has
            tiers = [self.rng.choice((0, 1, 10, 25)) for _ in range(2)]
            row["upgrades"] = [[0, 0]]*3 + [[tier, self.now + self.rng.choice((1, 10, 120))*MINUTE if tier else 0] for tier in tiers]
            g.update(treasury=means, upgrades=row["upgrades"])
        for seat, row in zip(self.seats, state["seats"]):
            if seat["guild"] and self.chance(.7):
                seat["active"] = row[3] = self.now
        self.path(HALL).write_bytes(encode_hall(state))
        self.original.ask("seat", seats=self.seats, guilds=self.guilds)
        self.open()
        self.agree()
        self.counts["supplies"] += 1

    def disband(self, guild):
        """The guild takes its expedition with it, running or not."""
        leader = LEADERS[guild-1]
        self.decree(leader, "/guild/settings", "disband", guild=guild)
        for actor in self.members(guild):
            self.seats[actor-1].update(guild=0, role=None)
        self.guilds.pop()
        require(not self.forms(leader, "abandon"), "nothing left to call back")
        self.seat("disband", guild=guild, now=self.now)

    def change(self):
        """While the game is off, somebody changes equipment, template or potions."""
        actor, what = self.rng.choice(EVERYONE), self.rng.choice(("template", "break", "stock", "strip"))
        self.close()
        save = self.character(actor)
        gear = save.parts["PR12"]
        worn = [i for i in range(2, 2 + 4*gear[1], 4) if gear[i+3]]
        if what == "template" and "PR16" in save.parts:
            save.parts["PR16"][1] = 3 - save.parts["PR16"][1]
        elif what == "break":
            for i in worn:
                gear[i+1] = 0 if gear[i+1] else gear[i+2]
        elif what == "strip":
            for i in worn:
                gear[i+3] = 0
        else:
            fill(save, [self.rng.choice((0, 1, 2, 3)) for _ in POTIONS])
        self.path(member_file(actor)).write_bytes(save.encode())
        now = told(save)
        self.original.ask("change", actor=actor, **{key: now[key] for key in ("worn", "broken", "rotation", "stock")})
        self.open()
        self.agree()
        self.counts["changes"] += 1

    def control(self, tries):
        """Change single bits of the record. The comparison must notice every one."""
        raw, people = self.path(RAIDS).read_bytes(), self.people()
        # Keep the same sample of the original fields. This generator also
        # chooses the orders after the test, including a wrong-guild sign-up.
        count = raid_restart.head(PEOPLE) + 17 + 4*len(PEOPLE)
        runs = int.from_bytes(raw[count:count+2], "little")
        end = len(raw) - 8*runs
        for at in self.rng.sample(range(end), min(tries, end)):
            wrong = bytearray(raw)
            wrong[at] ^= 1 << self.rng.randrange(8)
            require(not self.same(wrong, people), "a changed bit is noticed")
            self.counts["changed bits"] += 1
        # Check each launch roster separately, without consuming a draw.
        for at in range(end, len(raw), 8):
            wrong = bytearray(raw)
            wrong[at] ^= 1
            require(not self.same(wrong, people), "a changed invitation is noticed")
        self.agree()


def launch(s, guild):
    """Everyone tries to launch. While those who may still wait for their lockout, time passes."""
    while True:
        for actor in s.rng.sample(tried := s.members(0, guild), len(tried)):
            if s.forge(actor, "launch", tier=s.rng.choice((1, 1, 1, 2, 3))):
                return
        if s.view(guild)["treasury"] < PRICE or s.chance(.2):
            s.supply()
        else:
            s.wait(s.rng.choice((MINUTE, PAUSE, WEEK)))
        yield


def expedition(s, guild, wild):
    """One expedition, one order at a time. Between them the other guild has its turn."""
    rng, chance = s.rng, s.chance
    anybody, boss, recalled = lambda: rng.choice(EVERYONE), lambda: rng.choice(s.bosses(guild)), False
    yield from launch(s, guild)
    while True:
        yield
        v = s.view(guild)
        if v["status"] not in (RECRUITING, RUNNING):
            break
        if chance(.06):
            s.move()
        if chance(.05):
            s.supply()
        # An officer asks for what cannot be done now.
        early = ("round", "sweep", "target") if v["status"] == RECRUITING else ("join", "start", *["sweep"]*(v["round"] > 0))
        if chance(.2):
            s.forge(boss(), rng.choice(("launch", *early)), guild)
        if v["status"] == RECRUITING:
            if not v["party"] and chance(.3):
                s.forge(boss(), "start", guild)
            late = [a for a in s.members(guild) if a not in dict(v["party"])]
            for actor in rng.sample(late, min(2, len(late)) if chance(.1) else len(late)):
                s.offer(actor, "join")
                if chance(.1):
                    s.forge(actor, "join")
            if chance(.3):
                s.forge(anybody(), rng.choice(("join", "start", "abandon", "round")) if chance(.8) else "sweep", guild)
            v = s.view(guild)
            if v["status"] != RECRUITING:
                continue
            if wild and chance(.1):
                s.offer(boss(), "abandon")
                recalled = True
            elif not v["party"] or chance(.5 if len(v["party"]) > 4 else .1):
                # The clock starts nothing for fewer than five.
                s.wait(max(0, v["next"] - s.now) + rng.choice((0, 0, 5000)))
            else:
                s.offer(boss(), "start")
            continue
        if chance(.3):
            actor, verb = rng.choice([a for a, hp in v["party"] if hp]), rng.choice(("target", "ally"))
            offers = s.forms(actor, verb) if s.seats[actor-1]["guild"] == guild else []
            if offers:
                s.press(actor, verb, rng.choice(offers))
            if chance(.3):
                s.forge(anybody(), "target", guild, choice=rng.choice((0, 1, 7, 64, 9999)))
            if chance(.3):
                s.forge(actor, "ally", guild, choice=rng.choice((1, 6, 7)))
        if chance(.1):
            s.forge(anybody(), rng.choice(("start", "join")), guild)
        if chance(.1):
            s.forge(rng.choice([a for a in EVERYONE if a not in s.bosses(guild)]), rng.choice(("sweep", "round", "abandon")), guild)
        if chance(.15):
            s.change()
        dice, v = rng.random(), s.view(guild)
        if dice < .02 and wild:
            s.offer(boss(), "abandon")
            recalled = True
        elif dice < .35:
            s.wait(max(0, v["next"] - s.now) + rng.choice((0, 0, 1, 90_000)))
        elif dice < .55 and v["round"] == 0:
            s.offer(boss(), "sweep")
        else:
            s.offer(boss(), "round")
    s.forge(boss(), rng.choice(VERBS[1:]), guild)
    s.counts["ended by " + ("victory" if v["status"] == 3 else "recall" if recalled else "third wipe" if v["wipes"] == 3
                            else "too few members")] += 1


def campaign(app, original, number, strength, expeditions):
    rng, counts = Random(number), Counter()
    people = crowd(rng, strength)
    group = world(0, names=PEOPLE)
    files = {GROUP: group, "accounts.save": party.enrolled(group), HALL: halls(MEANS)} | {
        member_file(i): save.encode() for i, save in enumerate(people, 1)}
    with root(files) as save:
        s = Story(app, original, save, people, rng, counts)
        try:
            s.open()
            s.supply()
            for i in range(expeditions):
                # Both guilds are on their way at the same time.
                stories = [expedition(s, guild, wild=(i + guild) % 2) for guild in (1, 2)]
                while stories:
                    story = rng.choice(stories)
                    if next(story, "over") == "over":
                        stories.remove(story)
                s.control(150)
            # Somewhere on its next way the second guild is disbanded.
            story = expedition(s, 2, wild=False)
            for _ in range(rng.randint(2, 9)):
                next(story, None)
            s.disband(2)
            # There is no such tier and no such expedition.
            s.forge(LEADERS[0], "launch", tier=4)
            s.forge(LEADERS[0], "join", run=9_999)
        finally:
            s.close()
    return counts


# Parties of three strengths, and how many expeditions each of their guilds plays.
CAMPAIGNS = ((4, "old", 1), (52, "old", 1), (6, "new", 1), (2, "new", 1), (2, "mixed", 1))


def run(app, campaigns=CAMPAIGNS):
    counts, original = Counter(), Original()
    with original.proc:
        try:
            for number, strength, expeditions in campaigns:
                counts += campaign(app, original, number, strength, expeditions)
        finally:
            original.proc.kill()
    seen = original.answer["counted"]
    return dict(sorted(counts.items()), campaigns=len(campaigns), rounds=seen["rounds"], bonuses=seen["bonuses"], keys=seen["keys"])


if __name__ == "__main__":
    raid_restart.main(run)
