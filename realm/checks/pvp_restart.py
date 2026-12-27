"""Play the Arena in a private Linux party. Run with python3 -B pvp_restart.py BINARY ASSETS.

Three members scout, challenge, take revenge and spar over loopback HTTP with a
fixed clock. Only the experience of their first levels and the gold for one
letter are supplied. Ratings, records and prices are also computed here, apart
from the game. Every decision is interrupted after each file. A room by hand
goes on after an attack and after a world boss. Never print responses,
sessions, letters or save bytes.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from math import floor
import os
from pathlib import Path
import re
from struct import calcsize, pack, unpack_from
import sys
from tempfile import TemporaryFile
from threading import Barrier
from time import monotonic, sleep, time
from traceback import extract_tb
from unittest.mock import patch as replaced

from boss_restart import RESUME, clock, root, start
from boss_saves import scheduled
from chat_records import CHAT, announcements
import friend_restart as party
from friend_restart import A, B, C, NAMES, NOW, canonical, expect, fixture, frame, require, world
from build_restart import player, split_outer
from casino_restart import tabled
from event_restart import events_file
from hunt_restart import patch
from lifecycle import HERO, encode, instance, request, stopped
from mail_restart import mailbox, text_bytes
from world_compare import prefix

GROUP, MAIL, ARENA, BOSSES, EVENTS = "realm.save", "mail.save", "arena.save", "encounters.save", "events.save"
CASINO, ACCOUNTS = "casino.save", "accounts.save"
MEMBERS = tuple(f"member-P{i:02}.save" for i in (1, 2, 3))
HOUR = 3_600_000
DAY = 24 * HOUR
WEEK = 7 * DAY
# A letter costs so much gold. Nothing in the Arena takes or gives any.
LEVEL, XP, GOLD = 12, 14_400, 25
# Words of a campaign that a fight may change. The attacker pays turns and keeps
# health, stamina and mana as they are after the fight, each with its clock.
REVISION, HEALTH, CONDITION = 1, 6, 19
PURSE = 22
PAID = {REVISION, 2, 3, 4, *range(HEALTH, 12)}
# Three challenges every six hours. Then every pair is free again.
ROUNDS = 6
PAIRS = (((1, 2), (2, 3), (3, 1)), ((2, 1), (3, 2), (1, 3)))
# Birth and names. Then the flag of an unfinished decision, the revision, the last random word, the newest
# fight forgotten for want of room, the time of the last change and one line for each member.
HEAD = 4 + 8 + 1 + sum(1 + len(name) for name in NAMES)
LINES = HEAD + 1 + calcsize("<IIIQ")
STANDING = "<8I"
FRIENDS = world(2, (1, 1, 2, 2))
PLAY = "/play/arena-"


def trained(name):
    """An exact birth after its first saved action, with the experience of level twelve and the price of one letter."""
    outer, base = player(party.campaign(name))
    return outer + patch(base, {0: 2, 21: GOLD, 22: XP, 23: LEVEL + 4})


START = {GROUP: FRIENDS, **{key: trained(name) for key, name in zip(MEMBERS, NAMES)}}


def everything(save):
    return {path.name: entry[2] for path, entry in party.saves(save).items()}


def snapshot(save):
    """Every file but the accounts, the world bosses and the events of the land, which the clock can change at any time."""
    return {path.name: entry for path, entry in party.saves(save).items() if path.name not in (BOSSES, EVENTS)}


def files(save, awards=(), *, resuming=False):
    """Check chat separately from the Arena's decision and its interrupted copies."""
    saved = {name: entry[2] for name, entry in snapshot(save).items()}
    # On startup a pending decision finishes before jobs. In ordinary play
    # the scheduler acts first, even at the same millisecond as a challenge.
    rows = [*awards, *scheduled(save)] if resuming else [*scheduled(save), *awards]
    rows.sort(key=lambda row: row[0])
    require(saved.pop(CHAT, None) == announcements(rows).get(CHAT), "Arena and scheduled announcements")
    return saved


@contextmanager
def guard(save):
    before = snapshot(save)
    yield
    require(snapshot(save) == before, "unrelated or refused write")


@contextmanager
def server(app, save, at, args=party.PARTY):
    with clock(at), party.server(app, save, args) as live:
        yield live


def refused(app, save, at, reason, slow=False):
    """The game does not start, writes nothing and says why."""
    with TemporaryFile() as log, replaced.object(party, "ERRORS", log), clock(at):
        party.refused(app, save, RESUME)
        log.seek(0)
        require(log.read() == stopped(reason, slow).encode(), "reason of a refused start")


class Seat:
    """One signed-in member. The forms name the revision of the campaign on disk."""

    def __init__(self, live, save, name):
        self.name, self.actor = name, NAMES.index(name) + 1
        self.file = save.with_name(MEMBERS[self.actor-1])
        self.client = live.login(name, self.rev)

    @property
    def rev(self):
        return int(player(self.file.read_bytes())[1].split()[REVISION])

    def get(self, path="/arena", status=200, code=None):
        return expect(self.client.request(path), status, code).decode()

    def form(self, target):
        return self.client.fields(self.rev, target=target)

    def shown(self, page, action):
        """What a browser sends without a choice: the hidden fields of one form on a page."""
        form = re.search(rf'<form method="post" action="[^"]*/play/{action}(?:#\w+)?">.*?</form>', page, re.S)
        require(form, "form on the page")
        return dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', form[0]))

    def press(self, page, action, **choice):
        """Send a form that the page shows."""
        return expect(self.client.request("/play/" + action, self.shown(page, action) | choice), 200).decode()

    def post(self, op, form, status=200, code=None):
        return expect(self.client.request(PLAY + op, form), status, code).decode()

    def act(self, op, target, status=200, code=None):
        form = self.shown(self.get(f"/arena/spar/{target}"), "arena-spar") if op == "spar" and status == 200 else self.form(target)
        return self.post(op, form, status, code)


def turns(page):
    found = re.search(r"You have ([\d,]+) turns", page)
    require(found, "turns on the page")
    return int(found[1].replace(",", ""))


def standings(raw):
    """Mark, rating, wins, losses, draws, streak, best streak and best rating of each member."""
    require(raw[:4] in (b"PRV1", b"PRV2") and unpack_from("<Q", raw, 4)[0] == NOW, "arena record")
    return [unpack_from(STANDING, raw, LINES + i * calcsize(STANDING)) for i in range(len(NAMES))]


def changed(before, after):
    return {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}


def rated(own, other, score):
    """The rating formula of the original, for the attacker's result."""
    change = floor(32 * (score - 1 / (1 + 10 ** ((other - own) / 400))) + .5)
    return max(0, own + change), max(0, other - change)


def entered(standing, mark, rating, score):
    """One member's line of the shared record after another fight."""
    _, _, wins, losses, draws, streak, best, peak = standing
    streak = {1: streak + 1, 0: 0}.get(score, streak)
    return (mark, rating, wins + (score == 1), losses + (score == 0), draws + (score == .5), streak,
            max(best, streak), max(peak, rating))


def words(raw):
    """Compare every record except the Arena. Keep the gear offsets fixed."""
    newer, inner = split_outer(raw, 31)
    outer, base = player(inner)
    words = outer.split()
    if words and words[0] == b"PR31":
        words = words[5:]
    return words + newer.split(), base.split()


def differences(before, after, part):
    pair = words(before)[part], words(after)[part]
    return {i for i, (x, y) in enumerate(zip(*pair, strict=True)) if x != y}


def fought(before, after, a, b, table):
    """What a fight may change in both campaigns. Gold and experience stay, and so does everything of the defender's but wear."""
    for actor in (a, b):
        key = MEMBERS[actor-1]
        current = split_outer(after[key], 31)[1].split()
        previous = split_outer(before[key], 31)[1].split()
        require(current[0] == b"PR31", "Arena record")
        mark, count, wins, streak = map(int, current[1:5])
        old = int(previous[2]) if previous[0] == b"PR31" else 0
        line = table[actor-1]
        require((mark, count, wins, streak) == (line[0], old + 1, line[2], line[6]), "record in the campaign")
        inner = differences(before[key], after[key], 1)
        require(inner <= PAID if actor == a else inner == {REVISION}, "campaign after a fight")


def worn(before, after, *actors):
    for actor in actors:
        key = MEMBERS[actor-1]
        require(differences(before[key], after[key], 0) == {CONDITION} and
                int(words(after[key])[0][CONDITION]) < int(words(before[key])[0][CONDITION]), "wear")


def interrupted(raw, at, command, files):
    """A shared record with the decision that it was writing. World bosses use the same ending."""
    require(raw[HEAD] == 0, "settled record")
    tail = b"".join(pack("<I", len(file)) + file for file in files)
    return raw[:HEAD] + b"\1" + raw[HEAD+1:] + pack("<Q4I", at, *command) + tail


def pending(before, what, a, b, at, mail=0):
    """The Arena record while one decision is being written."""
    raw = before.get(ARENA)
    if raw is None:
        # A record that nobody has used yet. Its first word follows from the group's birth.
        seed = ((NOW & 0xFFFFFFFF ^ 0x4152454E) * 1664525 + 1013904223) % 2**32
        raw = b"PRV1" + pack("<QB", NOW, len(NAMES))
        raw += b"".join(bytes([len(n)]) + n.encode() for n in NAMES) + b"\0"
        raw += pack("<IIIQ", 0, seed, 0, NOW) + pack(STANDING, 0, 1000, 0, 0, 0, 0, 0, 1000) * len(NAMES) + pack("<4I", 0, 0, 0, 0)
    return interrupted(raw, at, (what, a, b, mail), [before[MEMBERS[actor-1]] for actor in (a, b)])


def settled(save, old):
    """The final record is the last file of a decision."""
    raw = save.with_name(ARENA).read_bytes()
    return raw != old and raw[HEAD] == 0


def stops(before, after, record, order):
    """Every state between the first and the last file of one decision."""
    state = before | {ARENA: record}
    yield state
    for key in order:
        state = state | {key: after[key]}
        yield state


def recovered(app, before, after, record, order, at, award=None):
    count = 0
    for state in stops(before, after, record, order):
        with root(state) as save:
            # An hour passes before the restart. The decision keeps its own time.
            with server(app, save, at + HOUR, RESUME):
                # A new achievement is announced only if the defender's
                # character still has to be written on this restart.
                heard = []
                if award and state[order[1]] == before[order[1]]:
                    heard.append((at + HOUR, 1, award))
                require(files(save, heard, resuming=True) == after, "finished decision")
            with guard(save), server(app, save, at + HOUR):
                pass
        count += 1
    # A letter that is being sent is finished in the same way.
    mail, sender = before.get(MAIL, mailbox(0, (0,)*len(NAMES), ())), before[MEMBERS[0]]
    letter = mail[:4] + b"\1" + mail[5:] + pack("<IBBQ", 2, 1, 2, at) + text_bytes("x") + text_bytes("y") + pack("<I", len(sender)) + sender
    with root(before | {MAIL: letter}) as save:
        start(app, save, at)
        sent = files(save)
        require(changed(before, sent) == {MEMBERS[0], MAIL} and sent[MAIL] != letter and
                differences(sender, sent[MEMBERS[0]], 1) == {REVISION, PURSE}, "an unfinished letter alone")
    # A third version of a file, a missing one or both decisions together stop the start.
    actor = order[0]
    other = next(key for key in MEMBERS if key not in order)
    outer, base = player(before[actor])
    spent = outer + patch(base, {0: int(base.split()[1]) + 1})
    whole = before | {ARENA: record}
    bad = [(whole | {actor: spent}, "SAVE_CONFLICT"), ({k: v for k, v in whole.items() if k != other}, "NOT_FOUND"),
           (whole | {ARENA: record[:-1]}, "INVALID_SAVE"), (whole | {ARENA: record + b"\0"}, "INVALID_SAVE"),
           (whole | {MAIL: letter}, "SAVE_CONFLICT")]
    for state, reason in bad:
        with root(state) as save:
            refused(app, save, at, reason)
    return count, len(bad)


def privacy(live, save, seat, other, form):
    path = seat.client.base + PLAY + "fight"
    with guard(save):
        for cookie in (None, other.client.cookie):
            expect(frame(live.port, path, form, cookie=cookie), 403)
            expect(frame(live.port, seat.client.base + "/arena", cookie=cookie), 403)
        seat.post("fight", dict(form, csrf=other.client.csrf), 403)
        seat.post("fight", list(form.items())[1:], 403)
        seat.post("fight", dict(form, player=other.name), 400, "WRONG_CHARACTER")
        for extra in (("target", 3), ("rev", 0), ("price", 1), ("hp", 100)):
            seat.post("fight", [*form.items(), extra], 400, "INVALID_FORM")
        for op in ("win", "attack", "defend"):
            seat.post(op, form, 404, "NOT_FOUND")
        for path in ("/arena/fight/1", "/arena/history/2", "/arena/0", "/arena/spar/3", "/arena/spar/1", "/arena/x"):
            seat.get(path, 404)
        # Forms never answer a link, and pages never take a form.
        expect(seat.client.request(PLAY + "fight"), 404)
        expect(seat.client.request("/arena", form), 404)


def walk(app):
    """Everybody walks to town. Below, the clock stands still between restarts."""
    with root(START) as save:
        with server(app, save, NOW) as live:
            for name in NAMES:
                seat = Seat(live, save, name)
                with guard(save):
                    seat.act("fight", 1 + seat.actor % 3, 403, "NOT_IN_TOWN")
                    require("Town Only" in seat.get(), "closed ladder")
                expect(seat.client.request("/play/travel", seat.client.fields(seat.rev, destination=0)), 200)
                require("Town Only" not in seat.get(), "open ladder")
        state = files(save)
    require(changed(START, state) == set(MEMBERS), "only the walk")
    return state


def play(app, before):
    done = []

    def step(save, order, what, a, b, at, mail=0):
        nonlocal before
        after = files(save)
        require(changed(before, after) == {ARENA, *order}, "files of one decision")
        done.append((before, after, pending(before, what, a, b, at, mail), order, at))
        before = after

    with root(before) as save:
        with server(app, save, NOW) as live:
            a, b, c = (Seat(live, save, name) for name in NAMES)
            with guard(save):
                ladder = a.get()
                rich = turns(ladder)
                require(all(f"<h3>{name}</h3>" in ladder for name in (B, C)) and f"<h3>{A}</h3>" not in ladder, "two opponents")
                require("Rating: 1000 | Lv.12" in ladder and "Arena Locked" not in ladder, "opponent facts")
                require("No match history yet" in a.get("/arena/history"), "empty history")
                require("No new attack notifications." in a.get("/arena/alerts"), "no alerts")
                privacy(live, save, a, b, a.form(2))
                a.act("fight", 1, 400, "SELF_CHALLENGE")
                for target in (0, 4):
                    a.act("fight", target, 404, "NOT_FOUND")
                a.act("spar", 3, 404, "NOT_FOUND")
            # Scouting costs one hundred turns and tells the other side.
            form = a.form(2)
            require("Style: " in a.post("scout", form), "report")
            step(save, (MEMBERS[0],), 1, 1, 2, NOW)
            with guard(save):
                a.post("scout", form, 409, "STALE_FORM")
                require(turns(a.get()) == rich - 100, "price of scouting")
                require("Style: " not in b.get() + c.get(), "private report")
                require(f"{A} is sizing you up in the arena!" in b.get("/arena/alerts"), "warning")
                require("sizing you up" not in c.get("/arena/alerts"), "somebody else's warning")
            # Two copies of one challenge are paid once. An open form of the defender is out of date afterwards.
            form, open_form = a.form(2), b.form(3)
            start = Barrier(2, timeout=5)

            def submit(_):
                start.wait()
                return a.client.request(PLAY + "fight", form)

            with ThreadPoolExecutor(2) as workers:
                first, second = sorted(workers.map(submit, range(2)), key=lambda r: r[0])
            result = expect(first, 200).decode()
            expect(second, 409, "STALE_FORM")
            require("Arena Replay" in result and "Spent 500 turns" in result, "result")
            old = before
            step(save, MEMBERS[:2], 0, 1, 2, NOW)
            fought(old, before, 1, 2, standings(before[ARENA]))
            worn(old, before, 1, 2)
            with guard(save):
                b.post("scout", open_form, 409, "STALE_FORM")
                a.act("fight", 2, 400, "ON_COOLDOWN")
                require(turns(a.get()) == rich - 600, "price of a challenge")
                require(f"<h3>{B}</h3>" not in a.get(), "cooldown on the ladder")
                one, two, three = standings(before[ARENA])
                require(one[1] + two[1] == 2000 and one[1] != 1000 and three[1:] == (1000, 0, 0, 0, 0, 0, 1000), "ratings")
                require(one[2:4] == two[2:4][::-1] and one[2] + one[3] == 1, "records")
                require("Arena (1)" in b.get("/"), "alert in the menu")
                require(f"Attacked by {A}" in b.get("/arena/alerts"), "alert")
                mine, theirs = a.get("/arena/fight/2"), b.get("/arena/fight/2")
                require(len(re.findall(r"<li><b>R\d+</b>", mine)) > 1 and
                        re.findall(r"<li><b>R\d+</b>", mine) == re.findall(r"<li><b>R\d+</b>", theirs), "one replay")
                for page in (mine, theirs):
                    entries = re.findall(r"<li><b>R\d+</b>(.*?)</li>", page, re.S)
                    require(all(f"<small>{name} · " in entry for entry in entries for name in (A, B)),
                            "both resource snapshots on each entry")
                    require(any(" · Cost " in entry and "% chance · sample " in entry and " raw" in entry
                                and " absorbed · " in entry for entry in entries), "paid hit with defence")
                require({"Victory!", "Defeat!"} == {re.search("Victory!|Defeat!", page)[0] for page in (mine, theirs)}, "two sides")
                c.get("/arena/fight/2", 403, "FORBIDDEN")
                a.get("/arena/fight/1", 404, "NOT_FOUND")
        # The defender finds everything after a restart and strikes back for half the price.
        with server(app, save, NOW + HOUR) as live:
            b, a = Seat(live, save, B), Seat(live, save, A)
            with guard(save):
                again = b.get("/arena/fight/2")
                require(re.sub(r"[0-9a-f]{32,64}", "", again) == re.sub(r"[0-9a-f]{32,64}", "", theirs), "same replay")
                rich = turns(b.get())
                a.act("fight", 2, 400, "ON_COOLDOWN")
            b.act("fight", 1)
            step(save, (MEMBERS[1], MEMBERS[0]), 0, 2, 1, NOW + HOUR)
            require(turns(b.get()) == rich - 250 and "Revenge" in b.get("/arena/history"), "revenge")
            # Reading alerts is free and private.
            page = b.get("/arena/alerts")
            require(int(b.shown(page, "arena-read")["first"]) == 2, "the oldest alert on the page")
            campaigns = [before[key] for key in MEMBERS]
            for _ in range(2):
                b.press(page, "arena-read")
            before = files(save)
            require([before[key] for key in MEMBERS] == campaigns, "free reading")
            with guard(save):
                require("No new attack notifications." in b.get("/arena/alerts") and "Arena (1)" not in b.get("/"), "read")
                require(f"Attacked by {B}" in a.get("/arena/alerts"), "the other side's alert")
        # A friendly fight costs its price, sends a letter and touches nothing else.
        with server(app, save, NOW + 2 * HOUR) as live:
            a, b = Seat(live, save, A), Seat(live, save, B)
            with guard(save):
                require(a.client.base + "/arena/spar/2" in a.get("/friends"), "link from friends")
                rich, ranks = turns(a.get()), standings(before[ARENA])
                offer = a.get("/arena/spar/2")
                require("Spar (200 turns)" in offer, "offer")
            form = a.shown(offer, "arena-spar")
            a.client.request(PLAY + "spar", form, abandon=True)
            deadline = monotonic() + 5
            while not settled(save, before[ARENA]):
                require(monotonic() < deadline, "lost reply publication")
                sleep(.01)
            step(save, (MEMBERS[0], MAIL), 2, 1, 2, NOW + 2 * HOUR)
            with guard(save):
                a.post("spar", form, 409, "STALE_FORM")
                require(turns(a.get()) == rich - 200 and standings(before[ARENA]) == ranks, "only turns")
                require("Friendly Spar" in a.get("/arena/spar/2") and "Mail (1)" in b.get("/"), "result and letter")
                inbox = b.get("/mail")
                require("Friendly Spar Result" in inbox and "System" in inbox, "letter from the game")
                require("Friendly Spar Result" not in a.get("/mail/sent/1"), "no sent copy")
            expect(b.client.request("/play/mail-open", b.client.fields(0, id=1)), 200)
            with guard(save):
                letter = b.get("/mail/read/1")
                require("friendly spar!" in letter and "/mail/reply/1" not in letter, "no reply to the game")
                b.get("/mail/reply/1", 404)
            before = files(save)
        # Six hours after the first challenge the way is free again, now with a record behind it.
        at = NOW + 6 * HOUR
        with server(app, save, at) as live:
            a = Seat(live, save, A)
            a.act("fight", 2)
            step(save, MEMBERS[:2], 0, 1, 2, at)
        with server(app, save, at) as live:
            seats = [Seat(live, save, name) for name in NAMES]
            with guard(save):
                ranks = standings(before[ARENA])
                table = seats[2].get("/arena/rankings")
                shown = [int(n) for n in re.findall(r"</p></div><strong>(\d+)</strong></li>", table)]
                require(shown == sorted((r[1] for r in ranks), reverse=True), "rankings")
                require(sum(r[2] for r in ranks) == sum(r[3] for r in ranks), "wins and losses")
                for seat, rank in zip(seats, ranks):
                    require(f"<dt>Rating</dt><dd>{rank[1]}</dd>" in seat.get(), "own rating")
    return done, before


def boards(seats, table):
    """The four rankings of the original, which Rankings shows. Ratings are compared with the own calculation."""
    for slug, column in (("pvp_rating", 1), ("pvp_wins", 2), ("pvp_best_rating", 7), ("pvp_win_streak", 5)):
        scores = [line[column] for line in table]
        for seat, score in zip(seats, scores):
            page = seat.get(f"/leaderboard/{slug}/party/top")
            shown = [int(n) for n in re.findall(r'<article data-place="\d+" data-value="(\d+)"', page)]
            require(shown == sorted(scores, reverse=True) and f'data-score="{score}"' in page, "board of the Arena")


def earned(seat):
    return int(re.search(r"<b>(\d+) / \d+ unlocked</b>", seat.get("/achievements"))[1])


def season(app, town):
    """Rounds of three challenges. Two of the members track achievements."""
    done, ends = [], Counter()
    table = [(0, 1000, 0, 0, 0, 0, 0, 1000)] * len(NAMES)
    attacks, goals = {}, {2: set(), 3: set()}
    awards = []
    with root(town) as save:
        with server(app, save, NOW) as live:
            for name in (B, C):
                seat = Seat(live, save, name)
                expect(seat.client.request("/play/achievement-start", seat.client.fields(seat.rev)), 200)
        before = files(save)
        for turn in range(ROUNDS):
            at = NOW + (turn + 1) * 6 * HOUR
            with server(app, save, at) as live:
                seats = [Seat(live, save, name) for name in NAMES]
                for a, b in PAIRS[turn % 2]:
                    mine, theirs = seats[a-1], seats[b-1]
                    price = 250 if at <= attacks.get((b, a), -WEEK) + WEEK else 500
                    rich = turns(mine.get())
                    page = mine.act("fight", b)
                    require(f"Spent {price} turns" in page and rich - turns(mine.get()) == price, "price of a fight")
                    end = re.search(r"<h2>(Victory|Defeat|Draw)!</h2>", page)[1]
                    score = dict(Victory=1, Defeat=0, Draw=.5)[end]
                    ratings = rated(table[a-1][1], table[b-1][1], score)
                    mark = len(done) + 1
                    for actor, rating, own in zip((a, b), ratings, (score, 1 - score)):
                        table[actor-1] = entered(table[actor-1], mark, rating, own)
                    # Only a win against somebody else's attack unlocks a goal.
                    award = None
                    if score == 0 and b in goals:
                        new = {goal for goal, reached in ((1, table[b-1][2] >= 1), (5, table[b-1][6] >= 5)) if reached} - goals[b]
                        if new:
                            award = (3, b, 8 if 1 in new else 11, 0)
                            awards.append((at, 1, award))
                            goals[b].update(new)
                    after = files(save, awards)
                    require(changed(before, after) == {ARENA, MEMBERS[a-1], MEMBERS[b-1]}, "files of one fight")
                    require(standings(after[ARENA]) == table, "ratings and records")
                    fought(before, after, a, b, table)
                    left = int(re.search(r"You have (\d+) HP left", page)[1])
                    clean, limp = "escape relatively unscathed" in page, "limp away wounded" in page
                    require(int(words(after[MEMBERS[a-1]])[1][HEALTH]) == left, "health after a fight")
                    # Beaten attackers get away with 15 percent of their health or with one point.
                    require(clean + limp == (score == 0) or score == .5 and not (clean and limp), "one escape after a defeat")
                    require(not clean or left == 15, "health after a clean escape")
                    require(not limp or left == 1, "health after a narrow escape")
                    other = dict(Victory="Defeat!", Defeat="Victory!", Draw="Draw!")[end]
                    require(f"<h2>{other}</h2>" in theirs.get(f"/arena/fight/{mark}"), "the other side")
                    require(all(earned(seats[i-1]) == len(have) for i, have in goals.items()), "goals")
                    ends[end] += 1
                    ends["clean"] += clean
                    done.append((before, after, pending(before, 0, a, b, at), (MEMBERS[a-1], MEMBERS[b-1]), at, award))
                    attacks[a, b] = at
                    before = after
                with guard(save):
                    boards(seats, table)
                    if len(done) > 15:
                        seats[0].get("/arena/history/2")
                        seats[0].get("/arena/history/3", 404, "NOT_FOUND")
    require(ends["Victory"] and ends["clean"] and ends["Defeat"] > ends["clean"], "every ending")
    return done, before, ends, sum(map(len, goals.values()))


def join(live, save, **choice):
    c = Seat(live, save, C)
    c.press(c.get("/bosses"), "boss-join", **choice)


def played(app, state, at, act=lambda live, save: None):
    """All files after one visit."""
    with root(state) as save:
        with server(app, save, at) as live:
            act(live, save)
        return everything(save)


def beside_a_boss(app, at):
    """Cedar has explored Forest Edge with a last quiet journey and walked on to Deep Forest, where a world boss appears."""
    outer, base = player(START[MEMBERS[2]])
    base = patch(base, {17: 1, 18: 0, 249: 30_000, 250: 3})
    leg = [NOW, 2500, 2500, 4, 27_500, 0, 0, 0, 0, 100, 100, *[0]*12, 1, 2500, 5, 3, 1, 0, 0, 0, 0]
    base = base.rstrip().rsplit(b" ", 1)[0] + b" " + " ".join(map(str, leg)).encode() + base[len(base.rstrip()):]
    state = played(app, START | {MEMBERS[2]: outer + prefix(2, 1, 0, 15) + base}, at)
    require(state[BOSSES][HEAD+78:HEAD+89] == bytes.fromhex("01000000000000000e0200"), "a boss in the forest")
    return state


def two_decisions(app, before, at):
    """A paid place at a world boss and a friendly fight. A start finishes either one and refuses both together."""
    joined = played(app, before, at, join)
    sparred = played(app, before, at, lambda live, save: Seat(live, save, A).act("spar", 2))
    place = interrupted(before[BOSSES], at, (0, 3, 0, 0), [before[MEMBERS[2]]])
    spar = pending(before, 2, 1, 2, at)
    for records, after in (({BOSSES: place}, joined), ({ARENA: spar}, sparred)):
        require(played(app, before | records, at) == after, "one unfinished decision")
    with root(before | {BOSSES: place, ARENA: spar}) as save:
        refused(app, save, at, "SAVE_CONFLICT")


def knocked_out(app, wild, at):
    """The boss knocks Cedar out between two rounds by hand. The room waits until Cedar has recovered."""
    # What the page shows of the enemies and of the rounds, without the choice of a target.
    room = lambda page: (re.search(r"<h1>(Round \d+)</h1>", page)[1], re.findall(r"\d+ / \d+ HP", page), page.count("<details"))
    with root(wild) as save:
        with server(app, save, at) as live:
            c = Seat(live, save, C)
            # A short search finds a site beside the boss.
            expect(c.client.request("/play/explore", c.client.fields(c.rev, turns=100, tier=1)), 200)
            c.press(c.get("/sites"), "site-start")
            c.press(c.get("/site-fight"), "site-round", target=0)
            opened = room(c.get("/site-fight"))
            require(opened[0] == "Round 2", "open room")
            join(live, save, auto=1)
        # Cedar signs up again by itself. Every start plays the round that became due.
        for hours in range(1, 25):
            with server(app, save, at + hours * HOUR) as live:
                c = Seat(live, save, C)
                if "You were knocked out" not in c.get("/rest"):
                    c.shown(c.get("/site-fight"), "site-round")
                    continue
                with guard(save):
                    page = c.get("/site-fight")
                    require("A world boss knocked you out." in page and room(page) == opened, "a waiting room")
                    require(re.findall(r'action="[^"]*/play/([\w-]+)"', page) == ["abandon-world"], "only giving up is offered")
                    for op, more in (("site-round", dict(target=0)), ("world-room", dict(site=3))):
                        expect(c.client.request("/play/" + op, c.client.fields(c.rev, **more)), 400, "IS_RECOVERING")
                expect(c.client.request("/play/recover", c.client.fields(c.rev)), 200)
                page = c.get("/site-fight")
                require("A world boss knocked you out." not in page and room(page) == opened, "the same room")
                c.press(page, "site-round", target=0)
                return hours
    raise AssertionError("the boss knocks nobody out")


def replaced_files(app, state, older, at):
    """An older file put back while the game runs stops it. Nothing is written over it."""
    # Events begin after five minutes of a running clock, so this land is supplied. So is a round of the casino
    # that nobody bet on. The boss comes by itself.
    state = state | {EVENTS: events_file([NOW, 7, 0]), CASINO: tabled(1, NOW, 5, [])}
    older = older | {EVENTS: events_file([NOW, 7, 0])}
    fight = lambda a: (PLAY + "fight", a.form(2))
    # A letter does not touch the Arena. Even so it is not written beside a file that somebody replaced.
    letter = lambda a: ("/play/mail-send", a.shown(a.get("/mail/write/2"), "mail-send") | dict(to=2, subject="Hello", body="Hello"))
    cases = [(fight, key) for key in (ARENA, *MEMBERS[:2], MAIL, BOSSES, EVENTS, CASINO, ACCOUNTS)] + [(letter, ARENA)]
    for act, key in cases:
        with root(state) as save, server(app, save, at) as live:
            path, form = act(a := Seat(live, save, A))
            file = save.with_name(key)
            require(file.exists() and file.read_bytes() != older.get(key), "file to replace")
            # The older state had no boss, letter, bet or account yet.
            if key in older:
                file.write_bytes(older[key])
            else:
                file.unlink()
            before = everything(save)
            expect(a.client.request(path, form), 503, "SAVE_CONFLICT")
            require(live.proc.wait(timeout=5) == 1 and everything(save) == before, "stopped game")
    return len(cases)


def in_a_room(app, town):
    """Birch is attacked in the middle of a fight by hand in the forest and goes on with it afterwards."""
    # Without the menu, which counts new alerts, and without the number in the forms.
    room = lambda seat: re.sub(r'name="rev" value="\d+"', "", re.search("<section.*</section>", seat.get("/site-fight"), re.S)[0])
    with root(town | {MEMBERS[1]: START[MEMBERS[1]]}) as save:
        with server(app, save, NOW) as live:
            a, b = Seat(live, save, A), Seat(live, save, B)
            for path, more in (("gather", dict(node=0, turns=30)), ("site-start", dict(map=0, site=3)), ("site-round", dict(target=0))):
                expect(b.client.request("/play/" + path, b.client.fields(b.rev, **more)), 200)
            with guard(save):
                # The lock comes before the way to town.
                for op in ("fight", "scout"):
                    b.act(op, 1, 400, "ENCOUNTER_SITE_LOCKED")
                before, form = room(b), b.client.fields(b.rev, target=0)
                require("<h1>Round 2</h1>" in before, "open room")
            a.act("scout", 2)
            require(room(b) == before, "a scouted member's room")
            a.act("fight", 2)
            with guard(save):
                expect(b.client.request("/play/site-round", form), 409, "STALE_FORM")
                require(room(b) == before, "an attacked member's room")
            b.act("spar", 1)
        # A friendly fight costs turns and leaves the room open too. The room ends as any other.
        with server(app, save, NOW) as live:
            b, rounds = Seat(live, save, B), 1
            while "No fight in progress" not in (page := b.get("/site-fight")):
                require(f"<h1>Round {rounds + 1}</h1>" in page, "next round")
                expect(b.client.request("/play/site-round", b.client.fields(b.rev, target=0)), 200)
                rounds += 1
            with guard(save):
                require(f"Fought by hand · {rounds} round" in b.get("/room-log"), "report of the room")
                b.act("fight", 1, 403, "NOT_IN_TOWN")
    return rounds


def credited(raw, tokens):
    """The same campaign with quest tokens from an earlier day. Such a payment has a revision of its own."""
    outer, base = player(raw)
    outer = outer.split(b" ")
    board = outer.index(b"PR22")
    for place, more in ((2, 1), (5, tokens), (6, tokens)):
        outer[board + place] = b"%d" % (int(outer[board + place]) + more)
    return b" ".join(outer) + patch(base, {0: int(base.split()[REVISION]) + 1})


def across_midnight(app, town):
    """A defense counts on the board of its day. Brook opened one, bought a scroll a week before and has done nothing since."""
    def assignments(seat):
        rows = re.findall(r'<h3 id="quest-\d+">([^<]+)</h3>.*?<span>([\d,]+) / ([\d,]+)</span>', seat.get("/quests"), re.S)
        require(len(rows) == 4, "four assignments")
        return [(name, int(have.replace(",", "")), goal) for name, have, goal in rows]

    with root(town) as save:
        with server(app, save, NOW) as live:
            b = Seat(live, save, B)
            expect(b.client.request("/play/quest-open", b.client.fields(b.rev)), 200)
        with server(app, save, NOW + DAY) as live:
            Seat(live, save, A).act("fight", 2)
        town = files(save)
    # A scroll of luck costs 35 tokens. The first attack after it comes on the next Monday.
    with root(town | {MEMBERS[1]: credited(town[MEMBERS[1]], 35)}) as save:
        with server(app, save, NOW + DAY) as live:
            b = Seat(live, save, B)
            expect(b.client.request("/play/buy-scroll", b.client.fields(b.rev, item=3)), 200)
        for day in range(6, 27):
            # The last moment of a day. The game starts again an hour later, on the next one.
            at, before = NOW - NOW % DAY + (day + 1) * DAY - 1, files(save)
            with server(app, save, at) as live:
                a, b = Seat(live, save, A), Seat(live, save, B)
                shown = assignments(b)
                lost = "<h2>Defeat!</h2>" in a.act("fight", 2)
                now = assignments(b)
            require([row[::2] for row in shown] == [row[::2] for row in now], "the board that the page showed")
            if lost and ("Arena Victor", 0) in (row[:2] for row in shown):
                require("Arena Victor" in (row[0] for row in now if row[1] == 1), "a counted defense")
                recovered(app, before, files(save), pending(before, 0, 1, 2, at), MEMBERS[:2], at)
                return
    require(False, "no assignment for the Arena in three weeks")


def acquainted(app, town):
    """The profile of a friend, the age of a request, a title on the ladder and the picture of the Arena."""
    plain = lambda html: re.sub(r"[0-9a-f]{32,64}", "", html)
    social = lambda seat: int(re.search(r'friend-search">.*?name="rev" value="(\d+)"', seat.get("/friends"), re.S)[1])
    # Cedar is one point below level 25. A hunt brings it, and the level a title.
    outer, base = player(START[MEMBERS[2]])
    with root(town | {MEMBERS[2]: outer + patch(base, {22: 62_499, 23: 28})}) as save:
        with server(app, save, NOW) as live:
            a, b, c = (Seat(live, save, name) for name in NAMES)
            require("<bdi>" not in a.get() + a.get("/arena/rankings"), "nobody has a title")
            for op, more in (("achievement-start", {}), ("fight", dict(mob=0)), ("achievement-title", dict(achievement=32))):
                expect(c.client.request("/play/" + op, c.client.fields(c.rev, **more)), 200)
            with guard(save):
                for path, line in (("/arena", "Rating: 1000 | Lv.25"), ("/arena/rankings", "Level 25")):
                    page = a.get(path)
                    named = f'<p><bdi><span class="honor uncommon">Veteran</span></bdi> · {line}</p>'
                    require(named in page and page.count("<bdi>") == 1, "one equipped title with tier")
                    require("url(/arena.webp)" in page, "picture on the page")
                require("url(/arena.webp)" not in a.get("/arena/spar/2"), "no picture for a spar")
                status, picture = request(live.port, "/arena.webp")
                require(status == 200 and picture == (app[1] / "arena.webp").read_bytes(), "the original picture")
                # Everybody starts with one worn shield. The eleven places stand in the order of the original.
                page = a.get("/friends/2")
                shield = "Common Wayfinder Buckler"
                require(re.findall("<dt>(.*?)</dt><dd>(.*?)</dd>", page) == [
                    (place, shield if place == "Off hand" else "Empty") for place in ("Head", "Neck", "Chest", "Gloves", "Belt",
                     "Legs", "Boots", "Main hand", "Off hand", "Ring", "Charm")], "places")
                require("#" not in page.split("<dl>")[1].split("</dl>")[0] and "Durability" not in page, "nothing else about it")
                require(f"<h1>{B}</h1>" in page and "Level 12 · <span class=\"online\">Online</span>" in page, "friend")
                require(all(a.client.base + path in page for path in ("/mail/write/2", "/arena/spar/2")), "links of a profile")
            expect(b.client.request("/play/unequip", b.client.fields(b.rev, slot=102)), 200)
            with guard(save):
                require(a.get("/friends/2").count("<dd>Empty</dd>") == 11, "taken off")
                require(a.client.base + "/friends/2" in a.get("/friends"), "link from the list")
                # One answer for everybody who may not look, whether that member exists or not.
                answers = {plain(seat.get(f"/friends/{number}", 404)).replace(f"/friends/{number}", "") for seat, numbers in
                           ((a, (0, 1, 3, 4, "02", "x", 2**32 + 2)),) for number in numbers}
                require(len(answers) == 1, "one refusal")
                for number in (1, 2):
                    c.get(f"/friends/{number}", 404)
                for cookie in (None, b.client.cookie):
                    expect(frame(live.port, a.client.base + "/friends/2", cookie=cookie), 403)
            # Asking opens nothing on either side.
            expect(c.client.request("/play/friend-send", c.client.fields(social(c), target=1)), 200)
            with guard(save):
                a.get("/friends/3", 404)
                c.get("/friends/1", 404)
                require(all("just now" in seat.get("/friends").lower() for seat in (a, c)), "new request")
        ages = ((NOW + 3 * HOUR - 1, "2h ago"), (NOW + WEEK - 1, "6d ago"), (NOW + WEEK, "1w ago"))
        for at, words in ages:
            with server(app, save, at) as live:
                a, c = Seat(live, save, A), Seat(live, save, C)
                require(all(f">{words}</time>" in seat.get("/friends") for seat in (a, c)), "age of a request")
        with server(app, save, NOW + WEEK) as live:
            a, b = Seat(live, save, A), Seat(live, save, B)
            require(a.get("/friends/2").count("<dd>Empty</dd>") == 11, "profile after a restart")
            expect(b.client.request("/play/friend-block", b.client.fields(social(b), target=1)), 200)
            with guard(save):
                a.get("/friends/2", 404)
                b.get("/friends/1", 404)
    return dict(titles=1, profiles=1, ages=len(ages) + 1)


def damaged(app, state, at):
    """Changed, foreign and mismatched files. Returns how many folders the game refused."""
    raw = state[ARENA]
    cases = [raw[:4], raw[:-1], raw + b"\0", b"X" + raw[1:], raw[:HEAD] + b"\2" + raw[HEAD+1:], raw[:HEAD] + b"\1" + raw[HEAD+1:],
             raw[:5] + pack("<Q", NOW - 1)[1:] + raw[12:], raw.replace(b"Alder", b"Cedar", 1)]
    # An older revision, a fight forgotten in the future, then the newest change and the first member's mark,
    # rating, wins, losses and best rating.
    cases.append(raw[:HEAD+1] + bytes([raw[HEAD+1] - 1]) + raw[HEAD+2:])
    cases.append(raw[:HEAD+9] + b"\xff" + raw[HEAD+10:])
    for spot in (LINES - 8, LINES, LINES + 4, LINES + 8, LINES + 12, LINES + 28):
        cases.append(raw[:spot] + bytes([raw[spot] ^ 1]) + raw[spot+1:])
    folders = [(state | {ARENA: bad}, "INVALID_SAVE") for bad in cases]
    # Neither side of a finished decision can be put back alone.
    folders += [({k: v for k, v in state.items() if k != ARENA}, "SAVE_CONFLICT"),
                (state | {MEMBERS[0]: START[MEMBERS[0]]}, "SAVE_CONFLICT")]
    if raw.startswith(b"PRV2"):
        folders.append(({k: v for k, v in state.items() if k != MAIL}, "SAVE_CONFLICT"))
    for folder, reason in folders:
        with root(folder) as save:
            refused(app, save, at, reason)
    return len(folders)


def turned_back(app, state, at):
    """The game does not start with a clock before the last change of the shared record. Reading alerts changes nothing else."""
    with root(state) as save:
        with server(app, save, at) as live:
            b = Seat(live, save, B)
            b.press(b.get("/arena/alerts"), "arena-read")
        require(changed(state, files(save)) == {ARENA}, "read alerts")
        refused(app, save, at - 1, "INVALID_SAVE")
        with guard(save):
            start(app, save, at)


def slow_clock(app, town):
    """A start by the computer's clock, an hour behind the last fight. A line about the clock comes only if the files are newer too."""
    ahead = int(time() * 1000) + HOUR
    with root(town) as save:
        with server(app, save, ahead) as live:
            Seat(live, save, A).act("fight", 2)
        refused(app, save, "live", "CHARACTER_UNAVAILABLE")
        for path in save.parent.glob("*.save"):
            os.utime(path, ns=(ahead * 1_000_000,) * 2)
        refused(app, save, "live", "CHARACTER_UNAVAILABLE", slow=True)


def compatibility(app, town):
    with fixture(encode(1, HERO)) as save, guard(save), instance(*app, save.parent, NOW) as (port, _):
        status, body = request(port, "/")
        require(status == 200 and b"/arena" not in body, "solo menu")
        require(request(port, "/arena")[0] != 200, "party only")
    # A party that never uses the Arena keeps its files.
    with root(town) as save, guard(save), server(app, save, NOW, ("party",)) as live:
        Seat(live, save, A).get()
    # Below level ten the screen shows the way and the server refuses.
    outer, base = player(town[MEMBERS[2]])
    young = town | {MEMBERS[2]: outer + patch(base, {22: 9_999, 23: 13})}
    with root(young) as save, guard(save), server(app, save, NOW) as live:
        c, a = Seat(live, save, C), Seat(live, save, A)
        require("Arena Locked" in c.get() and "Level 9 / 10" in c.get() and "<h3>Cedar</h3>" not in a.get(), "locked")
        board = [seat.get("/leaderboard/pvp_rating/party/top") for seat in (a, c)]
        require("Unranked" in board[1] and all(page.count("<article") == 2 for page in board), "no place below level ten")
        c.act("fight", 1, 400, "ARENA_LOCKED")
        a.act("fight", 3, 400, "TARGET_INSUFFICIENT_LEVEL")


def run(app):
    town = walk(app)
    compatibility(app, town)
    story, last = play(app, town)
    bouts, final, ends, goals = season(app, town)
    done = story + bouts
    totals = [recovered(app, *entry) for entry in done]
    broken = damaged(app, last, NOW + 6 * HOUR)
    turned_back(app, last, NOW + 7 * HOUR)
    slow_clock(app, town)
    # The first boss can appear half a day after the party's birth.
    at = NOW + 13 * HOUR
    conflicts = replaced_files(app, last, story[1][1], at)
    wild = beside_a_boss(app, at)
    two_decisions(app, wild, at)
    hours = knocked_out(app, wild, at)
    room = in_a_room(app, town)
    across_midnight(app, town)
    social = acquainted(app, town)
    digest = sha256()
    for name, raw in [*sorted(last.items()), *sorted(final.items())]:
        digest.update(pack("<I", len(name)) + name.encode() + pack("<I", len(raw)) + raw)
    return dict(decisions=len(done), stops=sum(n for n, _ in totals), refusedStarts=sum(n for _, n in totals),
                damaged=broken, earlierClocks=1, conflicts=conflicts, rounds=ROUNDS, fights=len(bouts),
                victories=ends["Victory"], defeats=ends["Defeat"], draws=ends["Draw"], cleanEscapes=ends["clean"], goals=goals,
                scouts=1, spars=1, races=1, lostReplies=1, roomRounds=room, knockedOutAfterHours=hours,
                saves_sha256=digest.hexdigest(), **social)


def main(run, file):
    """Print a driver's result. A failure shows only its line numbers and our own words. Other messages may hold private bytes."""
    name = Path(file).stem
    if len(sys.argv) != 3:
        sys.exit(f"usage: {name}.py BINARY ASSETS")
    try:
        print(canonical(run(tuple(Path(arg).resolve() for arg in sys.argv[1:]))))
    except Exception as exc:
        lines = [str(frame.lineno) for frame in extract_tb(exc.__traceback__) if frame.filename == file]
        sys.exit(f"{name} failed at lines {', '.join(lines)}: {exc if type(exc) is AssertionError else type(exc).__name__}")


if __name__ == "__main__":
    main(run, __file__)
