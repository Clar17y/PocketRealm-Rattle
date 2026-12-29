"""Offline boss forecasts or Linux private-party checks. Run with python3 -B.

Use --reference-only or BINARY ASSETS. All games are synthetic, in private
directories and on fixed clocks. Time passes by starting a game later. Every
expected number comes from the pinned original, through boss_saves.py. Never
print responses, sessions or save bytes.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from html import unescape
from itertools import count
import re
from struct import pack
from unittest.mock import patch

import friend_restart as party
from chat_records import announcements
from friend_restart import NOW, expect, guard, named, require
from mail_restart import Letter, mailbox, root as folder, verify
from rotations_restart import library, record, slot
from boss_saves import (BOSS_FILE, COOLDOWN, MINUTE, PEOPLE, ROUNDS, TURNS, Original, Party, Save, beaten, deadline,
                        decode, encode, fought, hunter, main, member_file, remembered)


JOIN = "/play/boss-join"
RESUME = ("party",)
SKILL = ("Melee", "Ranged", "Magic")

# Every page text these checks look for. Change them here when a page changes.
TEXT = dict(
    nothing="No world boss has appeared yet.", boss="{name} (Lv.{level})", health="<b>{percent}%</b>",
    state="Round {round} — {phase}", next=">{clock} UTC</time> · in {minutes} minute",
    soon="The next round starts as soon as somebody signs up.", threat="<h2>Threat</h2>",
    place="You are signed up for round {n}.", paid="Signed up for round {n} · Spent 200 turns",
    choice="Auto re-signup is {what}", round="Boss dealt {taken:,} dmg | Players dealt {dealt:,} dmg",
    people="Round entries ({n})", queued="<strong>{name}</strong>{notes}",
    left="HP: {percent}% | Alive: {alive} Dead: {dead}", turn="<strong>{name}</strong>{notes}<br>{action}{damage:,} dmg",
    fallen=' <span class="wear-alert">[KO]</span>', won="Boss Defeated!", credit="Kill credit: {name}",
    reward="{name}</b> x{n:,}", xp="+{n:,} {skill} XP", level="(Level up! Lv.{n})", recipe="Recipe learned: {name}",
    knocked="You were knocked out and lost {gold:,} gold.",
    escaped="You escaped with {hp:,} health and lost {gold:,} gold.",
    recovering="You escaped while still recovering and lost {gold:,} gold.",
    outside="Only those who took part see everyone's health and threat.", unseen="No boss encounters yet.",
    near="A world boss is in {zone}.", away="You are still signed up for round {n} against the world boss in {zone}.",
    anywhere="You fight on from anywhere.", potions="Potions do nothing in this fight.",
    plan='So do rounds against a <a href="/bosses">world boss</a>', untracked="Your achievements are not counted yet.",
    entry="View fight {n}", older="Older fights are no longer kept.", gone="The turns of this round are no longer kept.",
    dropped="Rounds before round {n} are no longer kept.", trophy="Alpha Wolf Fang", sighting="Everyone can fight it",
)


def says(html, key, wanted=True, **values):
    require((TEXT[key].format(**values) in html) == wanted, "page text: " + key)


class Game:
    """A party in the model and, with a binary, the same party in a private directory."""
    def __init__(self, app, source, saves, record=None):
        self.app, self.party = app, Party(source, saves, record)
        self.save = self.live = self.now = None
        self.clients = {}

    @contextmanager
    def at(self, now):
        """Run the game at one moment. Starting it settles whatever became due."""
        self.now = now
        self.party.settle(now)
        if not self.app:
            yield
            return
        with clock(now), party.server(self.app, self.save, RESUME, self.party.names) as self.live:
            self.check()
            yield
            self.check()
        self.clients = {}

    def check(self):
        verify(self.save, self.party.announced())

    def put(self):
        """Write what no game did, such as a seed with a certain future."""
        for name, raw in self.party.files().items() if self.app else ():
            self.save.with_name(name).write_bytes(raw)

    def enter(self, live, actor):
        return live.login(self.party.names[actor-1], self.party.save(actor).base[0])

    def client(self, actor):
        if actor not in self.clients:
            self.clients[actor] = self.enter(self.live, actor)
        client = self.clients[actor]
        client.rev = self.party.save(actor).base[0]
        return client

    def fields(self, actor, auto=0):
        """The form that this player's page offers for the latest fight, as names and values."""
        f = self.party.fight()
        edits = f.get("edits", {}).get(actor, 0)
        fields = dict(rev=f["round"] + 1, fight=f["id"], row=2 + edits if edits else place(f, actor))
        return fields | (dict(auto=1) if auto else {})

    def sign(self, actor, auto=0, refused=None):
        """Send that form. The original decides whether it is accepted."""
        fields, client = self.fields(actor, auto), self.app and self.client(actor)
        answer = self.party.join(actor, auto, self.now) or {}
        require(answer.get("code") == refused, "decision of the original")
        late = self.party.round(self.now)
        if not self.app:
            return
        reply = client.request(JOIN, client.fields(**fields))
        if refused:
            expect(reply, answer["status"], refused)
        else:
            html = self.read(actor, reply=reply)
            if fields["row"]:
                says(html, "choice", what=("off", "on")[bool(auto)])
            else:
                says(html, "paid", n=fields["rev"])
        # A waiting fight can be overdue. Its round is over before the next page.
        if late:
            self.read(actor, "/bosses")
        self.check()

    def errand(self, actor, action, **fields):
        """An ordinary action of one member. It is no business of the shared fight, so the model takes its result."""
        client, log = self.client(actor), self.party.save(actor).log
        reply = client.request(action, client.fields(client.rev, **fields))
        self.party.saves[actor-1] = Save(self.save.with_name(member_file(actor)).read_bytes())
        require(self.party.save(actor).log == log, "no trace of it in the boss log")
        self.read(actor, reply=reply)
        self.check()

    def refuse(self, actor, status, code, **changes):
        """Send the form with something wrong in it. Nothing may change."""
        if self.app:
            client = self.client(actor)
            with guard(self.save):
                fields = client.fields(**self.fields(actor)) | changes
                expect(client.request(JOIN, {k: v for k, v in fields.items() if v is not None}), status, code)

    def read(self, actor, path=None, reply=None):
        """A page of this player, without its entities. Its links and forms belong to nobody else."""
        client = self.client(actor)
        html = expect(reply or client.request(path), 200).decode()
        view = named.Page(html)
        require(all(link.startswith((client.base+"/", "#")) for link in view.links), "links stay with this player")
        require(client.cookie.split("=")[1] not in html, "private session")
        for action, controls in view.forms:
            if action == client.base+JOIN and reply is None:
                f = self.party.fight()
                hidden = client.fields(**self.fields(actor))
                expected = [(key, str(value)) for key, value in hidden.items()] + [("auto", "1")]
                require(controls[3]["type"] == "hidden" and controls[3]["value"], "current terms")
                expected.insert(3, ("terms", controls[3]["value"]))
                require([(c["name"], c["value"]) for c in controls] == expected, "sign-up form")
                require(("checked" in controls[-1]) == (place(f, actor) == 2), "current choice")
        return unescape(html)

    def show(self, *actors, path=None):
        """Check what each of these players sees of the latest fight."""
        if not self.app:
            return
        for actor in actors:
            with guard(self.save):
                self.fight_page(actor, self.read(actor, path or "/bosses"))

    def home(self, *actors):
        """The first page says where the boss is, or to a fighter who has left that the fight goes on."""
        p, f = self.party, self.party.fight()
        for actor in actors:
            with guard(self.save):
                html = self.read(actor, "/")
            words = dict(n=f["round"] + 1, zone=p.ask("look", self.now, f)["zone"])
            away = place(f, actor) > 0 and self.may(actor) == "WRONG_ZONE"
            says(html, "away", away, **words)
            says(html, "near", not away, **words)
            says(html, "untracked")

    def may(self, actor):
        """What the original answers to a sign-up of this player."""
        return self.party.ask("join", self.now, self.party.fight(), [actor], actor=actor, auto=False)["code"]

    def fight_page(self, actor, html):
        p, f = self.party, self.party.fight()
        if f is None:
            return says(html, "nothing")
        look = p.ask("look", self.now, f)
        phase = dict(waiting="Waiting", in_progress="In Progress", defeated="Defeated")[look["status"]]
        says(html, "boss", name=look["name"], level=look["level"])
        says(html, "health", percent=look["percent"])
        says(html, "state", round=f["round"], phase=phase)
        require(look["zone"] in html, "boss zone")
        side = next((i for i, s in enumerate(f["sides"]) if s[0] == actor), None)
        inside = side is not None or place(f, actor) > 0
        says(html, "outside", not inside and bool(f["sides"] or f["queue"]))
        # A defeat takes away everybody's threat.
        says(html, "threat", inside and look["status"] == "in_progress")
        says(html, "people", n=sum(row[1] for row in f["sides"]) + len(f["queue"]))
        for waiting, auto, *_ in f["queue"]:
            says(html, "queued", name=p.names[waiting-1], notes=" (auto)" * (auto and inside))
        for past in f["past"][:-11:-1]:
            self.round_text(html, past, inside)
        code = self.may(actor)
        require((JOIN in html) == (code == "OK"), "sign-up is offered to those who can")
        says(html, "potions", code == "OK")
        says(html, "place", place(f, actor) > 0, n=f["round"] + 1)
        says(html, "anywhere", place(f, actor) > 0 and code == "WRONG_ZONE")
        if look["next"] and look["next"] > self.now:
            seconds, minutes = look["next"] // 1000 % 86400, -((self.now - look["next"]) // MINUTE)
            says(html, "next", clock=f"{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}", minutes=minutes)
        says(html, "soon", look["status"] == "waiting" and look["next"] <= self.now)
        if f["past"] and f["past"][-1]["fates"]:
            fate = dict(zip([row[0] for row in f["past"][-1]["rows"]], f["past"][-1]["fates"])).get(actor)
            if fate:
                escape, gold, hp = fate
                says(html, "knocked" if escape == 0 else "escaped" if hp else "recovering", hp=hp, gold=gold)
        says(html, "won", beaten(f))
        if f.get("killer"):
            says(html, "credit", name=p.names[f["killer"]-1])
        if beaten(f) and side is not None and "names" in f["spoils"][side]:
            self.receipt(html, f["spoils"][side])

    def round_text(self, html, past, inside):
        """What a round came to, and what its fighters did as far as this player may know."""
        says(html, "round", dealt=past["dealt"], taken=past["taken"])
        if "percent" in past:
            says(html, "left", **{key: past[key] for key in ("percent", "alive", "dead")})
        for actor, auto, hp, _, _, _, _, action, tired, critical, targeted, damage, _, taken, _ in past["rows"]:
            notes = " (auto)" * (auto and inside) + TEXT["fallen"] * (hp == 0)
            says(html, "turn", name=self.party.names[actor-1], notes=notes, damage=damage,
                 action=self.party.source.actions[action] + " · " if inside else "")
            if targeted:
                require((f" · Targeted · Took {taken} damage" in html) == inside, "target details for participants")
            if critical:
                require((" · Critical hit" in html) == inside, "critical marker for participants")
            if tired:
                require((" · Exhausted → Defend" in html) == inside, "exhaustion for participants")

    def receipt(self, html, spoils):
        names = spoils["names"]
        for name, n in zip(names, [n for _, n in spoils["items"]] + [spoils["trophies"]]):
            says(html, "reward", name=name, n=n)
        says(html, "xp", n=spoils["xp"], skill=SKILL[spoils["skill"]])
        if spoils["level"]:
            says(html, "level", n=spoils["level"])
        if spoils["recipe"]:
            says(html, "recipe", name=names[-1])


@contextmanager
def clock(now):
    with patch.object(party, "NOW", now):
        yield


@contextmanager
def root(files):
    """A folder in which every member already has an account. A round does not wait for a slow sign-in."""
    group = files.get("realm.save", b"")
    known = {"accounts.save": party.enrolled(group)} if group.startswith(b"PRF1") else {}
    with folder(files | known) as save:
        yield save


@contextmanager
def playing(app, source, saves, record=None):
    game = Game(app, source, saves, record)
    if not app:
        yield game
        return
    with root(game.party.files()) as game.save:
        yield game


def place(f, actor):
    """No place, a place, or one that renews itself, as the form numbers them."""
    return next((1 + auto for who, auto, *_ in f["queue"] if who == actor), 0)


def arrival(p, after, zone):
    """The first whole minute from this one on whose attempt meets a boss in this zone."""
    last = p.fight()
    return next(at for at in count(after, MINUTE)
                if p.ask("spawn", at, last=last and last["start"]).get("zone") == zone)


def seeded(game, good):
    """Give the shared record the first seed with which something goes as a story needs it."""
    for game.party.record["seed"] in range(1, 5000):
        if good():
            return game.put()
    raise AssertionError("no such seed")


def natural(app, source):
    """A boss comes by itself. Three members bring it down and a fourth only watches."""
    people = [hunter("Alder", level=45, stats=(15, 15, 15, 0, 0, 4), style=0, turns=9000),
              hunter("Briar", level=30, stats=(5, 0, 20, 0, 0, 9), style=1, turns=9000),
              hunter("Cedar", turns=200, turn_at=NOW), hunter("Dahlia", 1)]
    with playing(app, source, people) as game:
        with game.at(NOW):
            game.show(1, 4)
            if app:
                expect(game.client(1).request(JOIN, game.client(1).fields(1, fight=1, row=0)), 404, "NOT_FOUND")
        with game.at(arrival(game.party, NOW + MINUTE, 2)):
            f = game.party.fight()
            game.show(1, 4)
            game.sign(4, refused="WRONG_ZONE")
            game.sign(1, auto=1)
            game.show(1, 2)
            for status, code, changes in (
                    (409, "STALE_FORM", dict(row=0)), (409, "STALE_FORM", dict(row=1)), (409, "STALE_FORM", dict(rev=2)),
                    (409, "STALE_FORM", dict(rev=0)), (409, "STALE_FORM", dict(row=3)), (404, "NOT_FOUND", dict(fight=2)),
                    (404, "NOT_FOUND", dict(fight=0)), (400, "INVALID_FORM", dict(fight=None)), (400, "INVALID_FORM", dict(auto=0)),
                    (400, "INVALID_FORM", dict(auto="")), (400, "INVALID_FORM", dict(auto=1, extra=1)),
                    (400, "INVALID_FORM", dict(row="01")), (400, "WRONG_CHARACTER", dict(player="Briar")), (403, None, dict(csrf=None))):
                game.refuse(1, status, code, **changes)
            game.sign(1, auto=0)
            game.sign(1, auto=1)
            game.sign(2, auto=1)
            game.show(1, 2, 3, 4)
        with game.at(deadline(f) - 1):
            game.sign(3)
            game.show(3)
        with game.at(deadline(f)):
            require(f["round"] == 1, "due at equality")
            game.show(1, 3, 4)
        with game.at(deadline(f) - 1):
            require(f["round"] == 1, "not due a moment earlier")
        for late in count():
            if beaten(f):
                break
            require(f["queue"] and late < 100, "somebody still fights")
            # Later rounds count from when the last one was really resolved.
            with game.at(deadline(f) + late % 3 * 1234):
                if late % 5 == 0:
                    game.show(1, 2, 4)
        with game.at(game.now + 1):
            game.show(1, 2, 3, 4)
            game.show(1, 4, path=f"/bosses/{f['id']}")
            game.sign(1, refused="ENCOUNTER_ENDED")
            game.sign(4, refused="WRONG_ZONE")
            if app:
                shelf = game.read(1, "/inventory")
                says(shelf, "trophy")
                says(game.read(4, "/inventory"), "trophy", False)
                for actor, seen in ((1, True), (3, True), (4, False)):
                    history = game.read(actor, "/bosses/history")
                    says(history, "entry", seen, n=1)
                    says(history, "unseen", not seen)
                    expect(game.client(actor).request("/bosses/history/2"), 404, "NOT_FOUND")
        with game.at(f["start"] + COOLDOWN):
            require(game.party.fight() is f, "nothing comes at twelve hours")
        return game.party


def wiped(app, source):
    """Everyone falls at once and escapes differently. The boss keeps its wounds and waits."""
    hurt = dict(hp=1, gold=1000)
    people = [hunter("Alder", stats=(5, 0, 0, 0, 0, 0), **hurt), hunter("Briar", 0, gold=333, hp=0, recovery=100),
              hunter("Cedar", stats=(0, 0, 0, 0, 0, 5), **hurt), hunter("Dahlia", gold=19, hp=1), hunter("Elder")]
    everyone = {1: 40, 2: 30, 3: 0, 4: 21}
    f = fought(1, 2, NOW + MINUTE, [(1100, everyone), (1000, everyone), (900, everyone)],
               [[actor, actor % 2, 1, 5, 40.5, 12.25, 3 - actor] for actor in (3, 1, 4, 2)])
    with playing(app, source, people, remembered(people, [f])) as game:
        p = game.party

        def mixed():
            answer = p.forecast(deadline(f))
            escapes = {row[0]: fate[0] for row, fate in zip(answer["rows"], answer.get("fates", []))}
            return set(escapes.values()) == {0, 1, 2} and escapes[1] == 0 and escapes[2] and escapes[3] == 2
        seeded(game, mixed)
        with game.at(deadline(f)):
            require(f["past"][-1]["alive"] == 0 and not f["queue"] and p.save(1).log["down"], "everyone fell")
            require(p.save(2).log["down"] == 0 and p.save(2).base[21] < 333, "the recovering one lost only gold")
            game.show(1, 2, 3, 4, 5)
            game.sign(1, refused="IS_RECOVERING")
            game.sign(2, refused="WRONG_ZONE")
        with game.at(deadline(f) + 60*MINUTE):
            require(f["round"] == 4, "an empty round never comes")
            game.show(3, 5)
            # Nobody has to wait for a deadline that has passed.
            game.sign(5, auto=1)
            require(f["round"] == 5 and f["past"][-1]["at"] == game.now, "an overdue round")
            game.show(1, 5)
        with game.at(deadline(f)):
            game.show(5)
        return p


HEAL = library(2, 1, record(1, "Aid", slot(36, 2, 0, 90, then=42), slot(5)))
GUARD = library(2, 1, record(1, "Wall", slot(47), slot(3), slot(4), slot(48, 1, 1, 60, then=0)))
RALLY = library(2, 1, record(1, "Lead", slot(49), slot(14), slot(16), slot(2, 8, then=1)))


def crowd(n, zone, **words):
    """Members who fight in different ways, from their starter weapon to a whole template."""
    kinds = (dict(level=45, stats=(10, 10, 5, 0, 5, 5), style=0), dict(level=30, stats=(5, 0, 20, 0, 5, 9), style=1),
             dict(level=40, stats=(5, 0, 0, 25, 0, 5), style=2, nodes=(38, 42, 46), rotation=HEAL), dict(),
             dict(level=60, stats=(30, 0, 0, 0, 0, 0), style=0, nodes=(56, 57, 54, 59, 60), rotation=GUARD),
             dict(level=20, style=0, broken=True), dict(level=99, stats=(5, 30, 0, 0, 0, 5), style=0, rotation=RALLY,
                                                        nodes=(0, 4, 2, 6, 55, 58, 61, 64)),
             dict(level=60, stats=(0, 0, 0, 40, 5, 0), style=2))
    return [hunter(name, zone, **kind | dict(turns=20_000) | words) for name, kind in zip(PEOPLE[:n], kinds)]


def sizes(app, source):
    """Both bosses against one, two, three and eight members, each for a whole rotation."""
    done = []
    for zone in (2, 4):
        for n in (1, 2, 3, 8):
            people = crowd(max(n, 2), zone)
            f = fought(1, zone, NOW + n*MINUTE)
            with playing(app, source, people, remembered(people, [f], seed=1000*zone + n)) as game:
                with game.at(f["start"] + 7*MINUTE):
                    for actor in range(1, n+1):
                        game.sign(actor, auto=actor != 2)
                for _ in range(5):
                    if not f["queue"]:
                        break
                    with game.at(deadline(f)):
                        game.show(1, max(n, 2))
                if zone == 4:
                    # The first heal undoes all the damage.
                    hurt, healed = f["past"][2:4]
                    require(hurt["hp"] < hurt["cap"] and healed["hp"] == healed["cap"], "full health after round four")
                done.append(game.party)
    return done


def rewards(app, source):
    """A fight that eight took part in. Two are no longer there and a ninth never was."""
    people = crowd(8, 2)
    lessons = sum(1 << code-1 for code in (5, 17, 33, 34))
    people[6] = hunter("Gorse", 1, turns=3)
    people[7] = hunter("Hazel", 0, hp=0, recovery=100, log=dict(joined=4, wolves=4, recipes=lessons))
    people.append(hunter("Iris"))
    hits = {1: 90, 2: 60, 3: None, 4: 1, 5: 0, 6: 12, 7: 200, 8: 150}
    f = fought(1, 2, NOW + COOLDOWN, [(1000, hits), (7, {1: 90, 2: 60, 3: 5, 4: 1, 5: 0, 6: 12})],
               [[actor, 1, 90, 3, 80.5, 53.0, 2*actor] for actor in (1, 2, 3, 4, 5, 6)])
    # The first has nearly used up a window that ends a millisecond later. For the second a new one starts now.
    window = deadline(f) - COOLDOWN
    people[0].base[64:66] = 6500, window + 1
    people[1].parts["PR13"][1:3] = 6500, window
    with playing(app, source, people, remembered(people, [f])) as game:
        def rich():
            paid = [reward for _, reward in game.party.forecast(deadline(f)).get("rewards", [])]
            return paid and sum(r["recipe"] > 0 for r in paid) > 1 and any(r["level"] for r in paid) \
                and any(len(r["items"]) > 2 for r in paid)
        seeded(game, rich)
        with game.at(deadline(f)):
            require(beaten(f) and len(f["spoils"]) == 8 and not f["queue"], "all eight are paid")
            require(f["spoils"][7]["recipe"] == 0, "nothing left to learn")
            require([s["xp"] < s["raw"] for s in f["spoils"]] == [True] + [False]*7, "one of two windows is over")
            game.show(*range(1, 10))
            if app:
                says(game.read(7, "/inventory"), "trophy")
        return game.party


def renewals(app, source):
    """Who stays signed up depends on the turns of that very moment, to the millisecond."""
    f = fought(1, 2, NOW + MINUTE, [(1500, dict.fromkeys(range(1, 7), 5))],
               [[actor, auto, 90, 2, 50.0, 25.0, 10] for actor, auto in ((4, 1), (1, 1), (2, 1), (3, 1), (5, 0), (6, 1))])
    now = deadline(f)
    # Exactly enough, one short, enough at this moment, short by a millisecond, not asked, and none at all.
    turns = [(200, now), (199, now), (199, now-1000), (199, now-999), (5000, now), (0, now)]
    people = [hunter(name, turns=n, turn_at=at) for name, (n, at) in zip(PEOPLE, turns)]
    with playing(app, source, people, remembered(people, [f])) as game:
        seeded(game, lambda: game.party.forecast(now)["alive"] == 6)
        with game.at(now):
            require([q[0] for q in f["queue"]] == [1, 3], "renewed places")
            game.sign(2, auto=1, refused="INSUFFICIENT_TURNS")
            game.sign(4, refused="INSUFFICIENT_TURNS")
            # With nothing left to spend a choice is still free.
            require(game.party.save(1).base[1] == 0, "the last turns")
            game.sign(1, auto=0)
            game.show(1, 2, 5)
        with game.at(now + 1):
            game.sign(4)
        return game.party


def cooldown(app, source):
    """Twelve hours after the last boss came the next one may, and not a moment earlier."""
    people = crowd(2, 2)
    f = fought(1, 2, NOW + MINUTE, [(0, {1: 300, 2: 300})])
    with playing(app, source, people, remembered(people, [f])) as game:
        p, limit = game.party, f["start"] + COOLDOWN
        # Without the wait this seed would bring a boss at either moment.
        seeded(game, lambda: all(p.ask("spawn", at, last=None).get("zone") == 4 for at in (limit, limit + 1)))
        with game.at(limit):
            require(p.fight() is f, "still too early")
            game.show(1)
        with game.at(limit + 1):
            require(p.fight()["zone"] == 4, "the next boss")
            game.show(1, 2)
            game.sign(1, refused="WRONG_ZONE")
        return p


def archive(app, source):
    """A hundred fights are kept. One more pushes the first out."""
    people = crowd(3, 2)
    fights = [fought(i+1, 2, NOW + i*30*MINUTE, [(9, {1: 7, 2: 1}), (0, {1: 7 + i, **({3: 2} if i % 9 == 0 else {})})])
              for i in range(100)]
    with playing(app, source, people, remembered(people, fights)) as game:
        p = game.party
        with game.at(fights[-1]["past"][-1]["at"]):
            if app:
                for actor, mine in ((1, 100), (3, 12)):
                    for page in range(1, (mine+9)//10 + 1):
                        html = game.read(actor, f"/bosses/history/{page}")
                        numbers = [100-i for i in range(100) if actor == 1 or (99-i) % 9 == 0][10*page-10:10*page]
                        require([int(n) for n in re.findall(r"View fight (\d+)<", html)] == numbers, "history page")
                    expect(game.client(actor).request(f"/bosses/history/{page+1}"), 404, "NOT_FOUND")
                game.read(3, "/bosses/1")
        with game.at(arrival(p, fights[-1]["start"] + COOLDOWN + 1, 2)):
            require([f["id"] for f in p.record["fights"]] == list(range(2, 102)), "the first fight is forgotten")
            game.show(1, 3)
            if app:
                says(game.read(1, "/bosses/history/10"), "older")
                expect(game.client(1).request("/bosses/1"), 404, "NOT_FOUND")
            game.sign(2, auto=1)
        with game.at(deadline(p.fight())):
            game.show(2)
        return p


def endless(app, source):
    """A fight outgrows what the file keeps. Totals stay, the oldest turns and rounds go."""
    people = crowd(8, 2)
    hits = {actor: actor % 3 for actor in range(1, 9)}
    fights, start = [], NOW
    for number in (1, 2, 3):
        fights.append(fought(number, 2, start, [(9, hits)]*(ROUNDS-1) + [(9 if number == 3 else 0, hits)]))
        start = fights[-1]["past"][-1]["at"]
    latest = fights[-1]
    latest["queue"] = [[actor, 1, 90, 2, 50.0, 25.0, 10] for actor in range(1, 9)]
    kept = lambda: [sum(len(past["rows"]) for past in f["past"]) for f in fights]
    with playing(app, source, people, remembered(people, fights)) as game:
        require(kept() == [TURNS - 16*ROUNDS, 8*ROUNDS, 8*ROUNDS], "as many turns as fit")
        with game.at(deadline(latest)):
            require(latest["round"] == ROUNDS + 1 and len(latest["past"]) == ROUNDS, "the first round goes")
            require(kept() == [0, 0, 8*ROUNDS], "and with it all older turns")
            game.show(1)
            if app:
                says(game.read(1, f"/bosses/3/{ROUNDS//10}"), "dropped", n=2)
                says(game.read(1, "/bosses/1"), "gone")
        return game.party


def explorer(app, source):
    """Somebody finds a boss on a journey. A solo game of the same binary shows what the journey itself does."""
    scout = hunter("Alder", turns=5000)
    first = source.ask("find", now=NOW, seed=1, zone=2, progress=0, known=15, turns=100, search=True)
    scout.base[20] = first["from"]
    with playing(app, source, [scout, hunter("Briar")]) as game, root({}) as solo:
        p, form = game.party, dict(rev=scout.base[0], turns=100, tier=1)
        alone = solo.with_name("character-Alder.save")
        solo.write_bytes(named.ROOT)
        alone.write_bytes(scout.encode())
        with party.process(app, solo, ()) as proc:
            port = int(party.line(proc.stdout).rsplit(":", 1)[1].strip("/"))
            named.view(port, "Alder", form["rev"], "/play/explore", turns=100, tier=1)
        journey = alone.read_bytes()
        require(Save(journey).parts["PR9"][-3:] == [6, first["turn"], first["event"]], "the journey met a boss")
        with game.at(NOW):
            client = game.client(1)
            reply = client.request("/play/explore", client.fields(**form))
            p.find(1, NOW, journey, first)
            says(game.read(1, reply=reply), "sighting")
            game.check()
            with guard(game.save):
                expect(client.request("/play/explore", client.fields(**form)), 409, "STALE_FORM")
            says(game.read(1, "/journey"), "sighting")
            game.show(1, 2)
            game.sign(2)
        # Another boss sighting while one is there is an ordinary event.
        p.save(1).base[20] = first["from"]
        game.put()
        busy = source.ask("find", now=NOW+1, seed=first["from"], zone=2, progress=100, known=15, turns=100, occupied=True)
        with game.at(NOW + 1):
            game.errand(1, "/play/explore", turns=100, tier=1)
            require(p.save(1).parts["PR9"][-3:] == [6, busy["turn"], busy["event"]], "an ordinary event")
        return p


def errands(app, source):
    """Between rounds everyone lives on. What they wear and where they are counts when it matters."""
    people = crowd(3, 2)
    f = fought(1, 2, NOW + MINUTE)
    with playing(app, source, people, remembered(people, [f], seed=77)) as game:
        p = game.party
        with game.at(f["start"]):
            game.home(3)
            for actor in (1, 2, 3):
                game.sign(actor, auto=1)
            game.home(3)
            game.errand(1, "/play/unequip", slot=101)
            game.errand(3, "/play/travel", destination=1)
            game.home(1, 3)
            says(game.read(1, "/templates").replace(game.client(1).base, ""), "plan")
        with game.at(deadline(f)):
            require(p.save(1).view()["worn"] == [136] and [r[0] for r in f["past"][0]["rows"]] == [1, 2, 3], "all three fight")
            game.show(1, 3)
            game.sign(3, refused="WRONG_ZONE")
            game.errand(3, "/play/travel", destination=2)
            game.sign(3, auto=0)
        with game.at(deadline(f)):
            game.show(1, 2, 3)
        return p


STORIES = (natural, wiped, sizes, rewards, renewals, cooldown, archive, endless)
LIVE = (explorer, errands)


def outcome(steps, i):
    """What a start leaves behind that has to finish this decision. It goes on with work that is due by itself."""
    # The interrupted step has no announcement. Only new work on restart has one.
    rows = []
    while i+1 < len(steps) and steps[i+1].at == steps[i].at and steps[i+1].command in ((), (1, 0, 0, 0)):
        i += 1
        rows.extend(steps[i].news)
    return steps[i].after | announcements(rows, steps[i].record["names"])


def start(app, save, now):
    """Start the game, let it settle and stop it. It announces its address only after that."""
    with clock(now), party.process(app, save, RESUME) as proc:
        require(party.line(proc.stdout).startswith("http://127.0.0.1:"), "the game starts")


def interruptions(app, parties):
    """Stop each decision after every file it writes. The next start always finishes it."""
    starts = 0
    for p in parties:
        for i, step in enumerate(p.steps):
            for written in range(len(step.changed) + 1 if step.changed else 0):
                with root(step.stopped(written)) as save:
                    start(app, save, step.at)
                    verify(save, outcome(p.steps, i))
                starts += 1
    return starts


# One value for each kind of field that no sound file can hold. The rest only
# say what happened, so another value is another possible past.
WRONG = {
    "magic": b"PRB0", "edits": 2**32 - 1, "order": 255, "created": NOW-1, "members": 1, "name size": 0, "name": b"X", "pending": 2, "revision": 0, "updated": 0,
    "mark": 1 << 31, "wolf seen": 0, "lifetime damage": 0, "fights": 0, "fight": 0, "round": 999, "boss": 26, "zone": 1,
    "finder": 200, "start": NOW-1, "resolved at": 0, "boss health": 1 << 31, "dealt": 1 << 31, "damage taken": 1 << 31,
    "taken": 1 << 31, "alive": 250, "dead": 250, "turns": 250, "turn actor": 0, "turn flags": 16, "action": 50,
    "damage": 1 << 30, "healing": 1 << 30, "absorbed": 1 << 30, "escape": 3, "carried health": 1038, "carried turn": 0,
    "carried stamina": -1.0, "carried mana": 1000.5, "carried threat": 1 << 33, "contributors": 250, "contributor": 0,
    "items": 250, "item": (88, 1), "trophies": 5, "skill": 3, "level": 101, "recipe": 1, "places": 250, "place": 0, "auto": 2,
    "decided at": 0, "command": 9, "file size": 0, "file before": b"PR5",
}
FREE = {"seed", "spirit seen", "gold lost", "health left", "xp"}
FORMS = {1: "<B", 4: "<I", 8: "<Q"}


def rewritten(raw, kind, at, size):
    """The file with this one field changed to its wrong value."""
    value = WRONG[kind]
    if isinstance(value, bytes):
        new = (value * size)[:size]
    elif isinstance(value, float):
        new = pack("<d", value)
    elif isinstance(value, tuple):
        new = pack("<II", *value)
    else:
        new = pack("<i" if kind == "healing" else FORMS[size], value)
    return raw[:at] + new + raw[at+size:]


def damages(before, step):
    """Files that no game wrote, or that do not belong together. Yields what is wrong and all the files."""
    stable, pending = step.after, step.stopped(1)
    for label, files in (("settled", stable), ("pending", pending)):
        raw = files[BOSS_FILE]
        *_, fields = decode(raw)
        for kind, at, size in fields:
            if kind == "totals":
                for i in range(9):
                    yield label, files | {BOSS_FILE: raw[:at+4*i] + pack("<I", 1 << 30) + raw[at+4*i+4:]}
            elif kind not in FREE and (new := rewritten(raw, kind, at, size)) != raw:
                yield label, files | {BOSS_FILE: new}
        for end in sorted({at for _, at, _ in fields} | {len(raw) - 1}):
            yield "truncated", files | {BOSS_FILE: raw[:end]}
        for tail in (b"\0", raw[-1:], raw):
            yield "trailing", files | {BOSS_FILE: raw + tail}
        for name in files:
            yield "missing", {key: value for key, value in files.items() if key != name}
        yield "swapped", files | {member_file(1): files[member_file(2)], member_file(2): files[member_file(1)]}
        yield "older record", files | {BOSS_FILE: before[BOSS_FILE]}
    changed = step.changed
    for actor in changed:
        name = member_file(actor)
        yield "older member", stable | {name: before[name]}
        # An action that nobody should have been able to take in between.
        for source in (before, step.after):
            other = Save(source[name])
            other.base[0] += 1
            yield "third version", pending | {name: other.encode()}
        log = Save(stable[name])
        log.parts["PR28"][0] += 1
        yield "newer mark", stable | {name: log.encode()}
        bare = Save(stable[name])
        del bare.parts["PR28"]
        yield "no mark", stable | {name: bare.encode()}
    # A second decision in another shared file, and the record of another party.
    names = tuple(decode(stable[BOSS_FILE])[0]["names"])
    letter = Letter(1, 1, 2, 6, "Leaf", "Hill")
    post = mailbox(0, (0,)*len(names), (), (2, letter, before[member_file(1)]), names)
    yield "two decisions", pending | {"mail.save": post}
    other = decode(stable[BOSS_FILE])[0]
    other["names"] = [*other["names"][:-1], "Zinnia"]
    yield "another party", stable | {BOSS_FILE: encode(other)}


def refusals(app, parties):
    """No damaged file is repaired, ignored or overwritten."""
    seen = {}

    def refuse(case):
        label, files = case
        with root(files) as save:
            party.refused(app, save, RESUME)
        return label
    for p, wanted in parties:
        step = next(step for step in reversed(p.steps) if wanted(step))
        # The same files start when nothing is wrong with them.
        for files, end in ((step.after, step.after), (step.stopped(1), step.after)):
            with root(files) as save:
                start(app, save, step.at)
                verify(save, end)
        with clock(step.at), ThreadPoolExecutor(8) as pool:
            for label in pool.map(refuse, damages(step.before, step)):
                seen[label] = seen.get(label, 0) + 1
    return seen


def pages(app, files, now, names, actor, paths):
    """One player's pages without what every start or session draws anew."""
    with root(files) as save, clock(now), party.server(app, save, RESUME, names) as live:
        client = live.login(names[actor-1], Save(files[member_file(actor)]).base[0])
        texts = []
        for path in paths:
            html = expect(client.request(path), 200).decode()
            texts.append(html.replace(client.base, "").replace(live.scope, "").replace(client.csrf, ""))
        verify(save, files)
        return texts


def privacy(app, p, actor, change):
    """Pages do not depend on what only concerns somebody else."""
    files, now = p.files(), p.record["updated"]
    record = decode(files[BOSS_FILE])[0]
    change(record["fights"][-1])
    other = files | {BOSS_FILE: encode(record)}
    require(other != files, "a difference to hide")
    paths = ("/", "/bosses", "/bosses/1", "/bosses/history", "/inventory")
    require(pages(app, files, now, p.names, actor, paths) == pages(app, other, now, p.names, actor, paths),
            "somebody else's business shows")


def secrets(app, wipe, win):
    """Outsiders learn nothing about anyone's turns, and nobody what others lost or won."""
    def turns(f):
        for past in f["past"]:
            for row in past["rows"]:
                if row[2]:
                    row[1:7] = [1-row[1], row[2]+1, row[3]+5, 3.5, 4.5, row[6]+9]

    def spoils(f):
        for side, spoil in zip(f["sides"], f["spoils"]):
            if side[0] != 1:
                spoil.update(items=[[33, 77]], trophies=4, skill=2, xp=12345, level=88, recipe=0)
    cases = ((wipe, 3, fates_except(3)), (wipe, 2, fates_except(2)),
             (win, 9, turns), (win, 9, spoils), (win, 1, spoils))
    for p, actor, change in cases:
        privacy(app, p, actor, change)
    return len(cases)


def deaths(app, wipe):
    """A native save that tracks achievements counts the same deaths in a wipe as the original."""
    step = next(step for step in wipe.steps if step.command == (1, 0, 0, 0) and len(step.changed) == 4)
    past = wipe.record["fights"][-1]["past"][3]
    fallen = {row[0]: int(fate[0] == 0) for row, fate in zip(past["rows"], past["fates"])}
    with root(step.before) as save:
        def counted():
            return {actor: Save(save.with_name(member_file(actor)).read_bytes()).parts["PR24"][11] for actor in fallen}
        with clock(step.at - 1), party.server(app, save, RESUME, wipe.names) as live:
            for actor in fallen:
                rev = Save(step.before[member_file(actor)]).base[0]
                client = live.login(wipe.names[actor-1], rev)
                says(expect(client.request("/"), 200).decode(), "untracked")
                expect(client.request("/play/achievement-start", client.fields(rev)), 200)
                says(expect(client.request("/"), 200).decode(), "untracked", False)
        require(not any(counted().values()), "nobody has died yet")
        start(app, save, step.at)
        require(counted() == fallen and 0 < sum(fallen.values()) < len(fallen), "a death for each knockout")


def fates_except(actor):
    def change(f):
        for past in f["past"]:
            for row, fate in zip(past["rows"], past["fates"]):
                if row[0] != actor:
                    fate[:] = [1, 7, 1]
    return change


def length(p):
    """What the first fight took from the archer, who was in every round, and its whole minutes since the boss came."""
    f, paid, actor = p.record["fights"][0], 0, p.names.index("Briar") + 1
    rounds = next(side[1] for side in f["sides"] if side[0] == actor)
    for step in p.steps:
        old, new = (Save(files[member_file(actor)]).view() for files in (step.before, step.after))
        # One turn comes back each second, counted anew from every payment.
        paid += old["turns"] - new["turns"] + (new["turn_at"] - old["turn_at"]) // 1000
    require(rounds == f["round"] and paid == 200 * rounds, "every round and its price")
    return dict(rounds=f["round"], turns=paid, minutes=(f["past"][-1]["at"] - f["start"]) // MINUTE)


def run(app=None):
    digest = sha256()
    with Original() as source:
        parties = []
        for story in STORIES:
            told = story(app, source)
            parties += told if isinstance(told, list) else [told]
        for step in (step for p in parties for step in p.steps):
            for files in (step.after, {BOSS_FILE: step.pending()} if step.changed else {}):
                for name, raw in sorted(files.items()):
                    digest.update(pack("<I", len(raw)) + name.encode() + raw)
        fights = [f for p in parties for f in p.record["fights"][-1:]]
        report = dict(parties=len(parties), decisions=sum(len(p.steps) for p in parties),
                      rounds=sum(step.command == (1, 0, 0, 0) for p in parties for step in p.steps),
                      wins=sum(map(beaten, fights)), first_fight=length(parties[0]),
                      forecasts=source.asked, saves_sha256=digest.hexdigest(), http=bool(app))
        if app:
            lived = [story(app, source) for story in LIVE]
            by = dict(zip(("natural", "wiped"), parties))
            win = next(p for p in parties if len(p.names) == 9)
            report["interruptions"] = interruptions(app, [p for p in parties + lived if len(p.record["fights"]) == 1])
            report["refused"] = refusals(app, ((by["wiped"], lambda s: not s.record["fights"][-1]["past"][3:]),
                                               (win, lambda s: True)))
            report["private"] = secrets(app, by["wiped"], win)
            deaths(app, by["wiped"])
    return report


if __name__ == "__main__":
    main(run, "--reference-only")
