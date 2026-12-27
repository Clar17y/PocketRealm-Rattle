"""Trade with Vex in private Linux parties. Run with python3 -B.

Use BINARY ASSETS [--game PATH]. All games are synthetic, in private
directories and on fixed clocks. Every price, effect, refusal and fight comes
from the pinned original, through vex-world.mjs. The last two stories earn
their trophies, each from its own boss. The others are supplied with victories,
trophies, gold and crafted pieces. Never print responses, sessions or save bytes.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, replace
from hashlib import sha256
from html import unescape
from itertools import count
import json
from pathlib import Path
from random import Random
import re
from struct import pack, unpack_from
import subprocess
import sys
from threading import Barrier
from time import monotonic, sleep

from artisan_restart import PIN, ledger
from compare import ROOT, canonical, check, request
from controlled import controlled
import arrival_restart as named
from boss_restart import clock, root, start
from boss_saves import EXPLORED, LAST_LEG, MINUTE, TROPHIES, WALKS, threshold
from boss_stress import Aim, attempt, dying
import friend_restart as party
from friend_restart import NOW, expect, guard, require
from mail_restart import verify
from outfit_restart import key, rack, tracked
from styles_restart import starter
from upgrade import resume
from world_compare import BASE, prefix

TRADE, EQUIP, REMOVE = "/play/trade", "/play/equip", "/play/unequip"
SELL, DISCARD = "/play/sell-gear", "/play/discard"
GROUP, SHARED = "realm.save", "encounters.save"
NAMES = ("Alder", "Briar", "Cedar")
SHIELDS = BUCKLER, WAYFARER, SPIRITBOUND = 136, 137, 138
BLADE, ROBES, GAUNTLETS = 33, 36, 16
# The toughest monster at Forest Edge.
BOAR = 10
# Enough practice in the two crafts for every boss recipe.
CRAFTS = [(4, 202500, 0, NOW, 44), (7, 202500, 0, NOW, 44)]
TABS = {"": "", "/gear": "item", "/upgrades": "upgrade", "/tempering": "service", "/stones": "boss_stone"}
STONE = {4: "Fangstone · +2 attack · +2 accuracy · +1 armor · +3 health",
         5: "Spiritstone · +3 magic power · +2 accuracy · +2 magic defense · +4 health"}
# Where the oldest save version keeps what these stories supply or follow, by word.
WORDS = dict(rev=0, turns=1, hp=5, stamina=7, mana=9, seed=20, gold=21, xp=22, points=23)
MELEE, MAGIC = slice(63, 67), slice(4, 8)


class Original:
    """The pinned original, answering one question at a time."""
    def __init__(self, game):
        script = Path(__file__).with_name("vex-world.mjs")
        self.proc = subprocess.Popen(["node", script, "--game", game], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True)
        about = self.ask("about")
        check("original revision", about["revision"], PIN)
        self.source = about["source_sha256"]

    def ask(self, what, **question):
        self.proc.stdin.write(json.dumps(dict(ask=what, **question)) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())


@dataclass
class Piece:
    """One weapon or armor piece. A counted drop has the number of its stack."""
    id: int
    kind: int
    maximum: int
    current: int
    rarity: int = 1
    bonus: dict | None = None
    code: int = 0
    worn: bool = False
    stored: bool = False
    copies: int = 0
    tempered: bool = False
    # A working stone, or one that a reroll has wiped.
    stone: int = 0

    def row(self):
        head = self.id, self.current, self.maximum
        return (*head, 2 + self.worn, self.code) if self.code else (*head, int(self.worn))


class Member:
    """One character as this script expects it. Words that no trade touches stay as they are."""
    def __init__(self, name, *, zone=1, level=1, melee=1, magic=1, stats=(0,)*6, gold=0, seed=1, turns=1000, wins=(0, 0),
                 recipes=(), stock=((0, 0, 0),)*2, pieces=(), skills=()):
        self.parts = split(party.campaign(name))
        self.name = name
        self.base = self.parts["PR5"]
        for word, value in dict(rev=100, xp=threshold(level), points=4 + level - sum(stats), gold=gold, seed=seed,
                                turns=turns, hp=100 + 5*stats[0]).items():
            self.base[WORDS[word]] = value
        if any(stats):
            self.parts["PR11"] = [*stats, 0]
        if melee > 1:
            self.base[MELEE] = [threshold(melee), 0, NOW, melee-1]
        if magic > 1:
            self.parts["PR13"][MAGIC] = [threshold(magic), 0, NOW, magic-1]
        self.levels = [melee, 1, magic]
        # The first save version knows only a town and the wild.
        self.base[17:19] = (1, 0) if zone else (0, 2)
        self.base[249:251] = EXPLORED, 3
        self.base[-1:] = LAST_LEG
        self.parts["PR9"] = words(prefix(*WALKS[zone]))
        if skills:
            self.parts["PR18"] = words(ledger(skills))
        self.stock = [list(row) for row in stock]
        self.pieces = [Piece(tracked(1, BUCKLER), BUCKLER, 40, 4000, worn=True), *pieces]
        self.next = 2 + sum(not p.copies for p in pieces)
        self.first = next((serial(p.id) for p in self.pieces if p.code), 0)
        self.bought = [0]*6
        self.shields = []
        if any(wins):
            joined = sum(wins)
            self.parts["PR28"] = [2*joined + 1, joined, 0, *wins, sum(1 << code-1 for code in recipes), 0]
        self.project()

    @property
    def rev(self):
        return self.base[0]

    @property
    def mark(self):
        return self.parts.get("PR28", [0])[0]

    @property
    def wins(self):
        return self.parts.get("PR28", [0]*7)[3:5]

    @property
    def gold(self):
        return self.base[WORDS["gold"]]

    def piece(self, number):
        return next(p for p in self.pieces if p.id == number)

    def project(self):
        """Write the sections that a trade can change."""
        numbered = sorted((p for p in self.pieces if not p.copies), key=lambda p: p.id)
        stacks = sorted((p.id-BASE, p.copies, 0) for p in self.pieces if p.copies)
        self.parts["PR12"] = words(rack(self.next, [p.row() for p in numbered], self.history()))
        # Forest goods that are no gear stay where they are.
        old = self.parts["PR9"]
        end = 15 + 3*old[14]
        stacks += [tuple(old[i:i+3]) for i in range(15, end, 3) if not 88 <= old[i] < 248]
        self.parts["PR9"] = old[:14] + [len(stacks), *sum(map(list, sorted(stacks)), [])] + old[end:]
        before, rows, orders = self.workshop()
        rows = {name: row for name, row in (rows | dict(zip(TROPHIES, self.stock))).items() if any(row)}
        # A character without trades, goods and orders has no such section.
        if rows or before != [0] or orders != [0]:
            self.parts["PR18"] = [*before, len(rows), *sum(([name, *rows[name]] for name in sorted(rows)), []), *orders]
        else:
            self.parts.pop("PR18", None)
        if self.first:
            self.parts["PR19"] = [self.first]
        marks = [(p.id, p.tempered + 2*p.stone) for p in numbered if p.tempered or p.stone]
        if any(self.bought):
            self.parts["PR30"] = [*self.bought, *sum(self.shields, []), len(marks), *sum(map(list, marks), [])]

    def workshop(self):
        """The words before the workshop's stock, its rows by name and the words after them."""
        old = self.parts.get("PR18", [0, 0, 0])
        at = 1 + 4*old[0].bit_count()
        end = at + 1 + 4*old[at]
        return old[:at], {old[i]: old[i+1:i+4] for i in range(at+1, end, 4)}, old[end:]

    def history(self):
        """What earlier fights were fought with, as the rack section keeps it behind its rows."""
        old = self.parts["PR12"]
        at = 2
        for _ in range(old[1]):
            at += 5 if old[at+3] >= 2 else 4
        flags, rest = old[at], old[at+1:]
        bits = [1 << i for i in range(8) if flags >> i & 1]
        return {bit: rest[12*i:12*i+12] for i, bit in enumerate(bits)}

    def encode(self):
        last = [tag for tag in self.parts if self.parts[tag] is self.base]
        tags = sorted(self.parts.keys() - last, key=lambda tag: -int(tag[2:])) + last
        return (" ".join(str(w) for tag in tags for w in (tag, *self.parts[tag])) + "\n").encode("ascii")

    def world(self, **more):
        rows = [dict(vars(p), stone=p.stone > 0) for p in self.pieces]
        return dict(gold=self.gold, stock=self.stock, pieces=rows, **more)

    def trade(self, answer, offer, item, now):
        """The purchase as the original made it. Numbers and revisions belong to the port."""
        self.base[0] += 1
        self.base[WORDS["gold"]] = answer["gold"]
        self.stock = answer["stock"]
        self.bought[offer] += 1
        after = {row.pop("id"): row for row in answer["pieces"]}
        if offer == 0:
            new = after[0]
            self.pieces.append(Piece(tracked(self.next, new["kind"], new["rarity"]), new["kind"], new["maximum"], new["current"],
                                     new["rarity"]))
            self.shields.append([self.next, self.rev, now, 0, 0, 0, 0])
            self.next += 1
            return self.pieces[-1]
        p, new = self.piece(item), after[item]
        if p.copies:
            p.copies -= 1
            single = replace(p, id=tracked(self.next, p.kind, p.rarity), copies=0)
            self.next += 1
            self.pieces = [q for q in self.pieces if q.copies or q is not p]
            self.pieces.append(single)
            p = single
        if new["kind"] != p.kind:
            shield = next(row for row in self.shields if row[0] == serial(p.id))
            shield[3:5] = self.rev, now
            p.id = tracked(serial(p.id), new["kind"], p.rarity)
            require(not new["bonus"], "an upgraded shield has no bonuses")
        elif new["stone"] and not p.stone:
            p.stone = 1
        for name in ("kind", "rarity", "current", "maximum", "bonus", "tempered"):
            setattr(p, name, new[name])
        require(p.stored == new["stored"], "nothing moves")
        return p


def split(raw):
    """A character file as words under its PR tags."""
    parts = {}
    for part in re.split(r"(?<= )(?=PR\d+ )", raw.decode("ascii")):
        tag, *rest = part.split()
        require(tag not in parts, "one section per tag")
        parts[tag] = [int(w) if w.isdigit() else w for w in rest]
    return parts


def words(section):
    return [int(w) for w in section.split()[1:]]


def serial(number):
    return (number - tracked(1, 1)) // 1000 + 1


def shared(members, damage):
    """The party's record of one boss that nobody has fought yet, after older fights that it no longer shows."""
    out = [pack("<4sQB", b"PRB1", NOW, len(members))]
    out += [pack("<B", len(m.name)) + m.name.encode("ascii") for m in members]
    out.append(pack("<BIIQ", 0, 1 + max(m.mark for m in members), 1, NOW))
    out += [pack("<IIIQ", m.mark, 0, 0, dealt or 0) for m, dealt in zip(members, damage)]
    return b"".join(out) + pack("<B", 1) + pack("<IIBBBQ", 1, 0, 14, 2, 0, NOW) + pack("<BB", 0, 0)


class Table:
    """A party at one moment after another, in the game and in the forecast."""
    def __init__(self, app, source, members, other, report):
        self.app, self.source, self.members, self.other, self.report = app, source, members, other, report
        self.names = [m.name for m in members]
        self.now = self.live = self.save = None

    def files(self):
        return self.other | {f"member-P{i:02}.save": m.encode() for i, m in enumerate(self.members, 1)}

    @contextmanager
    def at(self, now):
        """Start the game at this moment. Neither the start nor the stop may write anything."""
        self.now, self.clients = now, {}
        with clock(now), party.server(self.app, self.save, ("party",), self.names) as self.live:
            verify(self.save, self.files())
            yield
            verify(self.save, self.files())
        self.report["starts"] += 1

    def client(self, i):
        if i not in self.clients:
            self.clients[i] = self.live.login(self.names[i], self.members[i].rev)
        self.clients[i].rev = self.members[i].rev
        return self.clients[i]

    def path(self, i):
        return self.save.with_name(f"member-P{i+1:02}.save")

    def read(self, i, path=None, reply=None):
        client = self.client(i)
        html = client.page(reply or client.request(path), saved=reply is not None).html
        self.report["pages"] += 1
        return unescape(html)

    def board(self, i, path):
        """A page that belongs to no revision."""
        client = self.client(i)
        self.report["pages"] += 1
        return unescape(expect(client.request(path), 200).decode())

    def send(self, i, path, change, **fields):
        """An action whose result is known. Only this character's file may change, in one replacement."""
        client = self.client(i)
        form = client.fields(client.rev, **fields)
        change()
        self.members[i].project()
        with guard(self.save, self.path(i), self.members[i].encode()):
            html = self.read(i, reply=client.request(path, form))
        with guard(self.save):
            expect(client.request(path, form), 409, "STALE_FORM")
        return html

    def refuse(self, i, path, status, code, **fields):
        client = self.client(i)
        with guard(self.save):
            expect(client.request(path, client.fields(client.rev, **fields)), status, code)
        self.report["refused"][code] += 1

    def errand(self, i, path, touched, **fields):
        """An ordinary action of another feature. Everything outside the named sections must be as forecast."""
        client, m = self.client(i), self.members[i]
        m.project()
        reply = client.request(path, client.fields(client.rev, **fields))
        expect(reply, 200)
        after = split(self.path(i).read_bytes())
        old = {tag: value for tag, value in m.parts.items() if tag not in touched}
        require({tag: value for tag, value in after.items() if tag not in touched} == old, "sections of other features")
        require(after["PR5"][0] == m.rev + 1, "one revision")
        for tag in touched:
            m.parts.pop(tag, None)
        m.parts.update({tag: value for tag, value in after.items() if tag in touched})
        m.base = m.parts["PR5"]
        verify(self.save, self.files())
        # Some of them answer with a page of their own instead of a notice.
        return unescape(self.client(i).page(reply).html)

    def trade(self, i, offer, item=0, refused=None, **more):
        """Send the form of one offer. The original decides what happens."""
        m = self.members[i]
        answer = self.source.ask("buy", offer=offer, item=item, **m.world(**more))
        check(f"offer {offer}", answer.get("error"), refused)
        if refused:
            self.refuse(i, TRADE, 404 if refused == "NOT_FOUND" else 400, refused, offer=offer, item=item)
            return None
        done = []
        html = self.send(i, TRADE, lambda: done.append(m.trade(answer, offer, item, self.now)), offer=offer, item=item)
        self.report["trades"] += 1
        price = self.source.ask("offers", **m.world())[offer]
        require(f"Spent {price['gold']:,} gold and {price['needed']} × {price['trophy']}" in html, "receipt")
        self.look(i)
        return done[0]

    def wear(self, i, piece, on=True):
        def change():
            for p in self.members[i].pieces:
                if on and p.kind in SHIELDS and piece.kind in SHIELDS:
                    p.worn = False
            piece.worn = on
            self.members[i].base[0] += 1
        slot = 102 if piece.kind in SHIELDS else 101
        self.send(i, EQUIP if on else REMOVE, change, **(dict(item=piece.id) if on else dict(slot=slot)))

    def look(self, i, full=False):
        """Compare each tab with the original's own list."""
        m = self.members[i]
        offers = self.source.ask("offers", **m.world())
        for tab, category in TABS.items():
            with guard(self.save):
                html = self.read(i, "/vex" + tab)
            cards = dict((int(n), body) for n, body in
                         re.findall(r'<article class="piece" id="offer-(\d)">(.*?)</article>', html, re.S))
            require(list(cards) == [n for n, o in enumerate(offers) if category in ("", o["category"])], "offers on this tab")
            require(f"Gold: {m.gold:,}" in html, "gold")
            for n, body in cards.items():
                self.card(m, n, offers[n], body, full)

    def card(self, m, n, o, body, full):
        text = " ".join(re.sub(r"<[^>]*>", " ", body).split())
        for part in (o["name"], o["description"], o["summary"], *o["details"], f"{o['gold']:,} gold",
                     f"{o['trophy']}: {o['owned']:,} / {o['needed']}"):
            require(part in text, "text of an offer")
        reasons = re.findall(r'<p class="wear-alert">(.*?)</p>', body)
        crowded = full and n == 0 and not o["reason"]
        require(reasons == ([o["reason"]] if o["reason"] else []) or crowded and "Your backpack is full" in reasons[0], "reason")
        require(("disabled>Review trade</button>" in body) == bool(o["reason"]), "button")
        shown = re.findall(r'<option value="(\d+)"( disabled)?>(.*?)</option>', body)
        listed = {t["id"]: t["done"] for t in o["targets"]}
        require({int(number): bool(done) for number, done, _ in shown} == listed, "targets")
        for number, done, label in shown:
            p = m.piece(int(number))
            require(f"{p.current/100:.2f}/{p.maximum} durability" in label and ("Equipped" in label) == p.worn
                    and ("already applied" in label) == bool(done), "target label")
        controls = re.findall(r'name="(\w+)"', body)
        require(controls == ["csrf", "player", "rev", "terms", "offer", "item"], "fields of the form")


def crafted(source, number, recipe, skill, rarity=1):
    """A craft of the original with this rarity."""
    for seed in count(1):
        roll = source.ask("craft", recipe=recipe, skill=skill, seed=seed)
        if roll["rarity"] == rarity:
            return Piece(tracked(number, roll["kind"], rarity), roll["kind"], roll["maximum"], 100*roll["maximum"], rarity,
                         roll["bonusStats"], roll["code"])


def hunt(source, m, mob, seed, pools, pieces):
    """The original's hunt with these pieces and this character's levels."""
    pieces = [vars(p) for p in pieces]
    health = min(pools[0], 100 + source.ask("stats", pieces=pieces)["health"])
    return source.ask("hunt", pieces=pieces, profile=[0]*6, levels=m.levels, mob=mob, seed=seed, pools=[health, *pools[1:]])


def decided(source, m, mob, seed, pools):
    """The fight, if this character wins it and each of Vex's goods in it changes some blow."""
    def blows(fight):
        return [row[:2] for row in fight["rounds"]]

    worn = [p for p in m.pieces if p.worn]
    fight = hunt(source, m, mob, seed, pools, worn)
    without = [[replace(q, bonus=None) if q is p else q for q in worn] for p in worn if p.stone == 1]
    without += [[q for q in worn if q is not p] for p in worn if p.kind in (WAYFARER, SPIRITBOUND)]
    if fight["outcome"] == 1 and len(fight["rounds"]) > 3 and all(
            blows(hunt(source, m, mob, seed, pools, pieces)) != blows(fight) for pieces in without):
        return fight
    return None


def fighting(source, m, mob, pools):
    """The first seed of such a fight against an ordinary monster."""
    return next(seed for seed in range(1, 10_000)
                if (seed * 1664525 + 1013904223) % 2**32 / 2**32 < 100/156 and decided(source, m, mob, seed, pools))


def counter(app, source, report):
    """Three members visit Vex. One of them takes every offer."""
    blade, robes, spare = crafted(source, 2, 187, 45), crafted(source, 3, 190, 45, 2), crafted(source, 4, 190, 45, 2)
    drops = Piece(key(GAUNTLETS, 3), GAUNTLETS, 100, 10_000, 3, copies=2)
    members = [
        Member("Alder", level=12, melee=12, gold=20_000, wins=(4, 3), recipes=(33, 34, 35, 36), skills=CRAFTS,
               stock=((9, 4, 3), (1, 11, 0)), pieces=(blade, robes, spare, drops)),
        Member("Briar", gold=5000, wins=(1, 0), stock=((4, 0, 0), (0, 0, 0)), pieces=(replace(drops, copies=23),)),
        Member("Cedar", gold=749, wins=(5, 0), stock=((0, 20, 0), (0, 0, 0))),
    ]
    damage = (4321, 0, 9876)
    other = {GROUP: party.world(names=NAMES), SHARED: shared(members, damage)}
    t = Table(app, source, members, other, report)
    alder = members[0]
    with root(t.files()) as t.save:
        with t.at(NOW):
            for i in range(3):
                t.look(i, full=i == 1)
            forms(t)
            t.trade(0, 6, refused="INVALID_EXCHANGE")
            t.trade(0, 1, refused="TARGET_REQUIRED")
            t.trade(0, 1, 77, refused="NOT_FOUND")
            t.trade(0, 1, blade.id, refused="INVALID_TARGET")
            crowded(t, 1)
            t.trade(2, 0, refused="INSUFFICIENT_GOLD")
            shield = t.trade(0, 0)
            t.wear(0, shield)
            t.trade(0, 2, shield.id)
            t.trade(0, 2, shield.id, refused="AUGMENT_ALREADY_APPLIED")
        with t.at(NOW + MINUTE):
            old = shield.id
            lost(t, 0, 1, old)
            require(shield.kind == SPIRITBOUND and shield.worn, "it stays on the arm below its level")
            t.trade(0, 1, old, refused="NOT_FOUND")
            t.trade(0, 3, shield.id, refused="AUGMENT_ALREADY_APPLIED")
            t.trade(0, 4, blade.id)
            t.wear(0, blade)
            t.trade(0, 5, robes.id)
            t.trade(0, 3, robes.id)
        with t.at(NOW + 2*MINUTE):
            gloves = raced(t, 0, 2, drops.id)
            t.wear(0, gloves)
            t.trade(0, 0, refused="INSUFFICIENT_ITEMS")
            pages(t, damage)
            pools = energy(t, 0)
        rich = alder.encode()
        # The game has written everything but this seed.
        alder.base[WORDS["seed"]] = fighting(source, alder, BOAR, pools)
        t.path(0).write_bytes(alder.encode())
        with t.at(NOW + 2*MINUTE):
            battle(t, 0, BOAR)
        with t.at(NOW + 3*MINUTE):
            home(t, robes, spare, shield, (gloves, blade))
        # The older file is sound beside the later ones, so only its changes are refused.
        t.path(0).write_bytes(rich)
        start(app, t.save, NOW + 3*MINUTE)
        for raw in damaged(rich, shield.id):
            t.path(0).write_bytes(raw)
            with clock(NOW + 3*MINUTE):
                party.refused(app, t.save, ("party",))
            report["damaged"] += 1
        return t.files()


def spirits(app, source, report):
    """A mage has a Spiritstone set in a staff and another one in robes, and hunts with both."""
    staff, robes = crafted(source, 2, 189, 45), crafted(source, 3, 190, 45)
    mage = Member("Alder", level=16, magic=16, gold=7000, wins=(0, 2), recipes=(35, 36), skills=CRAFTS,
                  stock=((0, 0, 0), (3, 4, 1)), pieces=(staff, robes))
    members = [mage, *map(Member, NAMES[1:])]
    t = Table(app, source, members, {GROUP: party.world(names=NAMES), SHARED: shared(members, (800, 0, 0))}, report)
    with root(t.files()) as t.save:
        with t.at(NOW):
            for piece in (staff, robes):
                t.trade(0, 5, piece.id)
                t.wear(0, piece)
            t.trade(0, 5, staff.id, refused="AUGMENT_ALREADY_APPLIED")
            pools = energy(t, 0)
        mage.base[WORDS["seed"]] = fighting(source, mage, BOAR, pools)
        t.path(0).write_bytes(mage.encode())
        with t.at(NOW):
            battle(t, 0, BOAR)
        return t.files()


def gambled(app, source, report):
    """Two shields go into one upgrade, and the draw loses both. The next purchase is like the first."""
    members = [Member(NAMES[0], zone=0, gold=2250, wins=(3, 0), stock=((12, 0, 0), (0, 0, 0))), *map(Member, NAMES[1:])]
    smith = members[0]
    t = Table(app, source, members, {GROUP: party.world(names=NAMES), SHARED: shared(members, (800, 0, 0))}, report)
    with root(t.files()) as t.save:
        with t.at(NOW):
            pair = [t.trade(0, 0) for _ in range(2)]
        draws = (source.ask("upgrade", kind=WAYFARER, rarity=1, seed=seed) | dict(seed=seed) for seed in count(1))
        draw = next(d for d in draws if d["status"] == 3)
        # The game has written everything but this seed.
        smith.base[WORDS["seed"]] = draw["seed"]
        t.path(0).write_bytes(smith.encode())
        with t.at(NOW + MINUTE):
            smith.pieces = [p for p in smith.pieces if p not in pair]
            for row in smith.shields:
                row[5:] = smith.rev + 1, t.now
            t.errand(0, "/play/forge-upgrade", ("PR5",), item=pair[0].id, sacrifice=pair[1].id)
            require(smith.base[WORDS["seed"]] == draw["next"], "the draw of the original")
            report["lost_pairs"] += 1
            t.look(0)
            t.trade(0, 0)
        return t.files()


def crowded(t, i):
    """A new shield needs room, which the list does not say in the original. Then it needs training."""
    m = t.members[i]
    drops = next(p for p in m.pieces if p.copies)
    t.trade(i, 0, full=True, refused="BACKPACK_FULL")
    drops.copies -= 1
    t.errand(i, DISCARD, ("PR5",), item=drops.id, quantity=1, stash=0)
    shield = t.trade(i, 0)
    t.refuse(i, EQUIP, 400, "INSUFFICIENT_LEVEL", item=shield.id)


def forms(t):
    """A form that is not exactly the page's own changes nothing."""
    a, b = t.client(0), t.client(1)
    good = a.fields(a.rev, offer=0, item=0)
    with guard(t.save):
        for bad in (dict(good, offer="00"), dict(good, item=""), dict(good, extra=1), dict(good, item=-1),
                    {k: v for k, v in good.items() if k != "item"}):
            expect(a.request(TRADE, bad), 400, "INVALID_FORM")
        expect(a.request(TRADE, dict(good, player=NAMES[1])), 400, "WRONG_CHARACTER")
        expect(a.request(TRADE, dict(good, csrf=b.csrf)), 403)
        expect(party.frame(a.port, a.base + TRADE, good, cookie=b.cookie), 403)
        expect(a.request("/vex/other"), 404)


def lost(t, i, offer, item):
    """The browser goes away before the answer. The trade still happens, and only once."""
    m, client = t.members[i], t.client(i)
    answer = t.source.ask("buy", offer=offer, item=item, **m.world())
    form = client.fields(client.rev, offer=offer, item=item)
    before = m.encode()
    m.trade(answer, offer, item, t.now)
    m.project()
    with guard(t.save, t.path(i), m.encode()):
        client.request(TRADE, form, abandon=True)
        end = monotonic() + 5
        while t.path(i).read_bytes() == before and monotonic() < end:
            sleep(.01)
    with guard(t.save):
        expect(client.request(TRADE, form), 409, "STALE_FORM")
    t.report["trades"] += 1
    t.look(i)


def raced(t, i, offer, item):
    """Two browsers send the same form at once. One of them pays."""
    m, client = t.members[i], t.client(i)
    answer = t.source.ask("buy", offer=offer, item=item, **m.world())
    form = client.fields(client.rev, offer=offer, item=item)
    piece = m.trade(answer, offer, item, t.now)
    m.project()
    start = Barrier(2, timeout=5)

    def submit(_):
        start.wait()
        return client.request(TRADE, form)[0]

    with guard(t.save, t.path(i), m.encode()), ThreadPoolExecutor(2) as clients:
        require(sorted(clients.map(submit, range(2))) == [200, 409], "one winner")
    t.report["trades"] += 1
    t.look(i)
    return piece


def pages(t, damage):
    """What these members have learned about the bosses, and how they stand."""
    for i, m in enumerate(t.members):
        with guard(t.save):
            html = t.board(i, "/bestiary/bosses")
            for b in t.source.ask("bosses", wins=m.wins):
                title = html.split(f"<h3>{b['name']}</h3>", 1)[1].split("</article>", 1)[0]
                progress, stats, rotation = b["counters"]
                hints = [text for text in (f"Defeat {stats} more to reveal stats.", f"Defeat {rotation} more to reveal rotation.")
                         if text in title]
                require((f"x{b['wins']} defeated" in title and f"{progress}/5" in title) == bool(b["wins"]), "progress")
                require((f"{b['health']} HP / participant" in title) == (b["health"] is not None), "health")
                if b["stats"]:
                    require(f"ACC {b['stats']['accuracy']} · DEF {b['stats']['defence']}" in title, "stats")
                require(title.count("<br>R") == b["rotation"], "rotation")
                require(len(hints) == int(0 < b["wins"] < 5), "one hint")
            board = t.source.ask("board", damage=[n if m.mark else None for n, m in zip(damage, t.members)], actor=i+1)
            html = t.board(i, "/leaderboard/boss_damage/party/top")
            shown = re.findall(r'<article[^>]*data-place="(\d+)"[^>]*data-value="(\d+)"[^>]*>(.*?)</article>', html, re.S)
            require([(int(place), int(value)) for place, value, _ in shown] == [(place, value) for place, _, value in board["rows"]],
                    "ranking")
            require(all(t.names[actor-1] in body for (_, actor, _), (_, _, body) in zip(board["rows"], shown)), "ranked names")


def energy(t, i):
    """Health, stamina and mana of a character at this moment."""
    client = t.client(i)
    return [client.api("hp")["currentHp"], *(client.api("resources")[k]["current"] for k in ("stamina", "mana"))]


def battle(t, i, mob):
    """Hunt with everything that is on. The original fights the same fight."""
    m, client = t.members[i], t.client(i)
    worn = [p for p in m.pieces if p.worn]
    fight = decided(t.source, m, mob, m.base[WORDS["seed"]], energy(t, i))
    require(fight, "Vex's goods matter")
    worth = t.source.ask("stats", pieces=[vars(p) for p in worn])
    check("largest health", client.api("hp")["maxHp"], 100 + worth["health"])
    for p, current in zip(worn, fight["wear"]):
        p.current = current
    rows = {tuple(p.row()) for p in m.pieces if not p.copies}
    reply = client.request("/play/fight", client.fields(client.rev, mob=mob))
    expect(reply, 200)
    after = split(t.path(i).read_bytes())
    at, found = 2, set()
    for _ in range(after["PR12"][1]):
        size = 5 if after["PR12"][at+3] >= 2 else 4
        found.add(tuple(after["PR12"][at:at+size]))
        at += size
    require(found == rows, "wear of every piece")
    require(after["PR30"] == m.parts["PR30"], "the fight leaves Vex's record alone")
    require(after["PR5"][WORDS["hp"]] == fight["rounds"][-1][2], "health after the fight")
    m.parts = after
    m.base = after["PR5"]
    verify(t.save, t.files())
    # The encounter page itself is the receipt.
    log = unescape(t.client(i).page(reply).html)
    shown = re.findall(r"<summary>Round \d+.*?(\d+) HP · (\d+) HP", log, re.S)
    require([(int(a), int(b)) for a, b in shown] == [(row[2], row[3]) for row in fight["rounds"]], "every round")
    t.report["fights"] += 1


def home(t, robes, spare, shield, worn):
    """Back in town. Repairs, the stash, the Forge and the bin treat the pieces as the original does."""
    m = t.members[0]
    t.errand(0, "/play/travel", ("PR5", "PR9", "PR12"), destination=0)
    shelf = t.read(0, "/equipment")
    require(STONE[4] in shelf and STONE[5] in shelf and "Soulbound · Cannot be sold or salvaged." in shelf, "Vex's work on the equipment page")
    for piece in worn:
        require(piece.current < 100*piece.maximum, "wear")
        fixed = t.source.ask("repair", piece=vars(piece), seed=m.base[WORDS["seed"]])
        turns = t.client(0).api("turns")["currentTurns"]
        piece.current, piece.maximum = fixed["current"], fixed["maximum"]
        t.errand(0, "/play/repair", ("PR5",), item=piece.id)
        require(turns - t.client(0).api("turns")["currentTurns"] == fixed["cost"], "price of a repair")
        t.report["repairs"] += 1
    robes.stored = True
    t.errand(0, "/play/deposit", ("PR5", "PR8"), item=robes.id+18, quantity=1)
    t.trade(0, 5, robes.id, refused="ITEM_STASHED")
    robes.stored = False
    t.errand(0, "/play/withdraw", ("PR5", "PR8"), item=robes.id+18, quantity=1)
    # A reroll replaces all bonuses, but the piece has had its one stone.
    roll = t.source.ask("reroll", kind=ROBES, rarity=robes.rarity, seed=m.base[WORDS["seed"]])
    m.pieces.remove(spare)
    robes.bonus, robes.stone = roll["bonusStats"], 2
    t.errand(0, "/play/forge-reroll", ("PR5", "PR21"), item=robes.id, sacrifice=spare.id)
    require(m.parts["PR21"] == [1, 1, robes.id, roll["code"]], "bonuses of the original")
    require(STONE[5] not in t.read(0, "/equipment"), "the stone's own bonuses are gone")
    t.trade(0, 5, robes.id, refused="AUGMENT_ALREADY_APPLIED")
    t.refuse(0, SELL, 400, "ITEM_EQUIPPED", item=shield.id)
    t.wear(0, shield, False)
    t.refuse(0, SELL, 400, "ITEM_SOULBOUND", item=shield.id)
    t.refuse(0, EQUIP, 400, "INSUFFICIENT_LEVEL", item=shield.id)
    m.pieces.remove(shield)
    m.shields[0][5:] = m.rev + 1, t.now
    t.errand(0, DISCARD, ("PR5",), item=shield.id+18, quantity=1, stash=0)
    t.look(0)


def damaged(rich, shield):
    """Records that no play can leave behind. Each one differs from a sound file in one claim."""
    sound = split(rich)
    trades, stock, pieces = sound["PR30"], sound["PR18"], sound["PR12"]
    at = 6 + 7*trades[0]
    base = [tag for tag in sound][-1]

    def file(**parts):
        tags = sorted((tag for tag in sound if tag != base), key=lambda tag: -int(tag[2:]))
        merged = {tag: parts.get(tag, sound[tag]) for tag in (*tags, base)}
        return (" ".join(str(w) for tag in merged if merged[tag] is not None for w in (tag, *merged[tag])) + "\n").encode("ascii")

    def edit(tag, index, value):
        changed = list(sound[tag])
        require(changed[index] != value, "a different claim")
        changed[index] = value
        return file(**{tag: changed})

    require(file() == rich, "the sound file")
    for index, value in ((0, 0), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (2, 50), (2, 2**32), (3, 0), (4, 0), (5, 0), (5, 50),
                         (6, 1), (6, 2), (6, 99), (7, 0), (7, trades[9]), (7, 2**32), (8, NOW-1), (8, trades[10]+1), (8, NOW+2*MINUTE+1),
                         (9, 0), (9, trades[7]-1), (10, 0), (10, NOW-1), (11, trades[9]+1), (12, NOW+MINUTE),
                         (at, 0), (at, trades[at]+1), (at+1, trades[at+1]+1), (at+2, 0), (at+2, 1), (at+2, 4), (at+2, 6)):
        yield edit("PR30", index, value)
    yield file(PR30=[*trades, 0])
    yield file(PR30=trades[:-1])
    yield file(PR30=None)
    yield file(PR28=None)
    log = list(sound["PR28"])
    log[3] = 1
    yield file(PR28=log)
    yield edit("PR18", stock.index(TROPHIES[0]) + 1, 60)
    yield edit("PR18", stock.index(TROPHIES[1]) + 2, 60)
    # Its cheaper tempering came before the upgrade, so it has no more than a new shield. Nothing gives more than 168.
    for maximum in (141, 168, 169):
        yield edit("PR12", pieces.index(shield) + 2, maximum)


def killed(app, source, report):
    """Kill the game at any moment of one trade. It happened or it did not, and an answer is a promise."""
    drops = Piece(key(GAUNTLETS, 3), GAUNTLETS, 100, 10_000, 3, copies=2)
    members = [Member(NAMES[0], gold=1000, wins=(1, 0), stock=((2, 0, 0), (0, 0, 0)), pieces=(drops,)), *map(Member, NAMES[1:])]
    t = Table(app, source, members, {GROUP: party.world(names=NAMES), SHARED: shared(members, (800, 0, 0))}, report)
    trader, before = members[0], t.files()
    form = dict(offer=2, item=drops.id)
    trader.trade(source.ask("buy", **form, **trader.world()), 2, drops.id, NOW)
    trader.project()
    after, aim = t.files(), Aim(Random(1))
    form["rev"] = trader.rev - 1

    def trial(binary, hand=None):
        with root(before) as t.save, clock(NOW):
            with party.server((binary, app[1]), t.save, ("party",), t.names) as live:
                client = live.login(trader.name, form["rev"])
                with hand.replacing(live.proc, 0) if hand else dying(live.proc, aim.delay()):
                    reply = attempt(client, form, path=TRADE)
            unfinished = list(t.save.parent.glob(".realm.save.tmp.*"))
            raw = t.path(0).read_bytes()
            done = raw == trader.encode()
            require(done or raw == before[t.path(0).name], "old character or finished trade")
            require(done or not reply, "an answer is a promise")
            require(len(unfinished) <= (not done), "at most one new file beside the old one")
            if hand:
                require(unfinished and unfinished[0].read_bytes() == trader.encode(), "trade ready to replace the save")
            aim.saw("after" if done else "between" if unfinished else "before")
            # The same form pays now, unless it has paid already.
            with party.server(app, t.save, ("party",), t.names) as live:
                client = live.login(trader.name, form["rev"] + done)
                expect(client.request(TRADE, client.fields(**form)), *((409, "STALE_FORM") if done else (200,)))
            # This start has also removed the unfinished file.
            verify(t.save, after)

    # Race real requests on both sides. A fast rename can evade every timer in the middle.
    with controlled(app[0]) as (command, hand):
        hand.clock(NOW)
        while aim.missing():
            if aim.seen["before"] and aim.seen["after"]:
                trial(command, hand)
            else:
                trial(app[0])
    report["kills"] = aim.hits
    return after


def evening(app, source, report):
    """Vex takes the first fangs of three hunters."""
    def hunter(name):
        sword, full, top, _ = starter(0, 2, 1)
        return Member(name, zone=2, level=45, melee=45, stats=(15, 15, 15, 0, 0, 4), gold=3000, turns=9000,
                      pieces=(Piece(sword, 41, top, full, worn=True),))

    with hunted(app, source, report, 0, hunter) as t:
        # One hunter found enough for a shield. Another makes the first shield stronger.
        with t.at(t.now + MINUTE):
            t.wear(0, t.trade(0, 0))
            buckler = t.members[1].pieces[0]
            t.trade(1, 2, buckler.id)
            require((buckler.current, buckler.maximum, buckler.worn) == (4800, 48, True), "a stronger buckler")
        with t.at(t.now + MINUTE):
            for i in range(3):
                t.look(i)
        return t.files()


def grove(app, source, report):
    """Vex takes the first essences of three hunters. This boss heals, so they need more strength and forged swords."""
    sword = replace(crafted(source, 2, 119, 45), worn=True)

    def hunter(name):
        return Member(name, zone=4, level=99, melee=99, stats=(20, 60, 20, 0, 0, 3), gold=3000, turns=9000, skills=CRAFTS,
                      pieces=(replace(sword),))

    with hunted(app, source, report, 1, hunter) as t:
        with t.at(t.now + MINUTE):
            blade = t.members[0].pieces[1]
            require((blade.current, blade.maximum) == (15_400, 154), "the sword of that fight")
            t.trade(0, 3, blade.id)
            require((blade.current, blade.maximum, blade.worn) == (16_800, 168, True), "a stronger sword")
        with t.at(t.now + MINUTE):
            for i in range(3):
                t.look(i)
        return t.files()


def follow(t):
    """Take over what the boss fights did. The checks of that feature forecast it."""
    files = {path.name: raw for path, (_, _, raw) in party.saves(t.save).items()}
    for i, m in enumerate(t.members):
        m.parts = split(files[f"member-P{i+1:02}.save"])
        m.base = m.parts["PR5"]
        row = m.parts.get("PR18", [0, 0, 0])
        m.stock = [next((row[j+1:j+4] for j in range(2, len(row)-2, 4) if row[j] == name), [0, 0, 0]) for name in TROPHIES]
        for p in m.pieces:
            where = m.parts["PR12"].index(p.id)
            p.current, p.maximum = m.parts["PR12"][where+1:where+3]
    t.other = {name: raw for name, raw in files.items() if not name.startswith("member-")}


@contextmanager
def later(t, now):
    t.now, t.clients = now, {}
    with clock(now), party.server(t.app, t.save, ("party",), t.names) as t.live:
        follow(t)
        yield
    t.report["starts"] += 1


def arrives(t, now):
    with later(t, now):
        return SHARED in t.other and "/play/boss-join" in t.board(0, "/bosses")


@contextmanager
def hunted(app, source, report, boss, hunter):
    """A boss comes by itself, and three hunters bring it down. Their party can then go to Vex."""
    for minute in count(1):
        t = Table(app, source, [*map(hunter, NAMES)], {GROUP: party.world(names=NAMES)}, report)
        with root(t.files()) as t.save:
            if arrives(t, NOW + minute*MINUTE):
                fought(t, boss)
                yield t
                return


def fought(t, boss):
    with later(t, t.now):
        for i in range(3):
            client = t.client(i)
            form = t.board(i, "/bosses").split("/play/boss-join", 1)[1].split("</form>", 1)[0]
            fields = dict(re.findall(r'name="(rev|fight|row)" value="(\d+)"', form))
            expect(client.request("/play/boss-join", dict(client.fields(), **fields, auto=1)), 200)
            follow(t)
    rounds, now = 0, t.now + 15*MINUTE
    while not any(m.wins[boss] for m in t.members):
        require(rounds < 60, "a boss that three hunters can beat")
        with later(t, now):
            rounds += 1
        now += 5*MINUTE
    with later(t, now):
        won = [m.stock[boss][0] for m in t.members]
        require(all(2 <= n <= 4 for n in won), "trophies of one victory")
        t.report["bosses"].append(dict(rounds=rounds, trophies=won))
        size = 13 + sum(1 + len(name) for name in NAMES) + 17
        damage = [unpack_from("<Q", t.other[SHARED], size + 20*i + 12)[0] for i in range(3)]
        pages(t, damage)
        for i in range(3):
            t.look(i)


def alone(app, source, report):
    """A single campaign can look at the offers, but it has no way to pay for one."""
    name = NAMES[0]
    files = {GROUP: named.ROOT, f"character-{name}.save": party.campaign(name)}
    with root(files) as save, guard(save):
        with resume(*app, save, NOW) as port:
            html = named.scoped(request(port, f"/c/{name}/vex"), name, 1).html
            require(html.count("Not enough gold") == html.count("disabled>Review trade</button>") == 6, "six offers out of reach")
            status, body = request(port, f"/c/{name}{TRADE}", dict(player=name, rev=1, offer=0, item=0))
            require(status == 400 and b"INSUFFICIENT_GOLD" in body, "no trade")
            status, body = request(port, f"/c/{name}/bestiary/bosses")
            require(status == 200 and body.count(b"<strong>???</strong>") == 2, "two unknown bosses")
    report["starts"] += 1
    return files


def run(app, game):
    source = Original(game)
    report = Counter()
    report["refused"], report["bosses"] = Counter(), []
    digest = sha256()
    for story in (alone, counter, spirits, gambled, killed, evening, grove):
        for name, raw in sorted(story(app, source, report).items()):
            digest.update(name.encode() + pack("<I", len(raw)) + raw)
    return dict(report, revision=PIN, source_sha256=source.source, saves_sha256=digest.hexdigest(), http=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("binary")
    args.add_argument("assets")
    args.add_argument("--game", default=ROOT / "game")
    values = args.parse_args()
    if not sys.platform.startswith("linux"):
        args.error("The game runs on Linux only.")
    print(canonical(run((Path(values.binary).resolve(), Path(values.assets).resolve()), str(values.game))))
