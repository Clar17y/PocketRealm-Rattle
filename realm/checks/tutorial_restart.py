"""The first steps of new and older characters in private, fixed-clock Linux games.

python3 -B realm/checks/tutorial_restart.py BINARY ASSETS

The guided explorations, the texts, the XP rates and the template costs come
from the pinned original. Every later deed is also done by a twin that skipped
the rest of the guide. Both saves must then be the same except for the step.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import sys
from threading import Barrier
from time import sleep

import friend_restart as party
import patrol_restart as patrol
from arrival_restart import BUCKLER, CREATE, FIRST, ROOT as ROOT_SAVE, SECOND, Page, priced, scoped, sibling, unread, untouched
from artisan_restart import PIN, birth
from build_restart import player, split_outer
from chat_records import announcements
from compare import BROWSER, ROOT, canonical, check, instance, request
from controlled import controlled
from gear_restart import EQUIP, FIGHT, REMOVE
from hunt_compare import compare_bytes
from hunt_restart import patch
from lifecycle import NOW, RECOVER, error, fixture, frame, ok, preserved, refused_start, reject
from outfit_restart import base_fields, rack, worn
from pack_restart import packed
from rotations_restart import POST, library, record, slot
from site_bench import initial
from styles_restart import CLAIM, practice, starter
from talents_restart import BUY, book
from upgrade import resume
from world_restart import EXPLORE, TRAVEL


GUIDE, HINT = "/play/tutorial", "/play/hint"
ROOM, GATHER, CRAFT, ABANDON = "/play/room", "/play/gather", "/play/craft", "/play/abandon"
START, ROUND = "/play/site-start", "/play/site-round"
TRACK, TITLE = "/play/achievement-start", "/play/achievement-title"
SWORD = starter(0, serial=2)
GRADUATE = 50
EXPLORING, DONE, FINISHED, SKIPPED = 6, 12, 13, 14
BAR = '<section class="guide-bar" aria-label="Guide">'
# The page that each step leads to, and the menu entry that it marks.
PLACES = {0: ("", ""), 1: ("/weapons", ""), 2: ("/equipment", "Inventory"), 3: ("/talents", "Skills"),
          4: ("/templates", "Skills"), 5: ("/character", "Skills"), 6: ("/explore", "Location"),
          7: ("/sites", "Sites"), 8: ("/#gather", "Location"), 9: ("/map", "Map"),
          10: ("/workshop", "Workshop"), 11: ("/workshop", "Workshop"), 12: ("/", "")}


def reference(script):
    command = ["node", Path(__file__).with_name(script + ".mjs"), "--game", ROOT / "game"]
    data = json.loads(subprocess.check_output(command, stdin=subprocess.DEVNULL, timeout=120))
    check("original revision", data["revision"], PIN)
    return data


def mark(step, report=0):
    return f"PR50 {step} {report} ".encode()


def origin(name, step):
    return f"PR14 {name} {NOW} {step} ".encode()


def told(raw):
    """The stored step and the report that belongs to the guided exploration."""
    words = split_outer(raw, 50)[1].split()
    first = int(words[words.index(b"PR14")+3])
    return (int(words[1]), int(words[2])) if words[0] == b"PR50" else (first, 0)


class Pupil(patrol.Campaign):
    """A new character from its first form to the guided exploration."""
    experience = range(80)  # It stays at level one.

    def __init__(self, game, name=FIRST):
        self.name, self.owner = game["name"], name
        self.sword = self.travel = self.remote = None
        self.player = start = game["initial"]
        self.born = player(birth())[1]
        self.steps, self.slots, self.items = [], [], [BUCKLER]
        self.fire = self.practice = self.world = self.spent = False
        self.opening = self.older = self.guide = self.report = 0
        self.forms, self.gear, self.rows = {}, {}, {}
        self.base = dict(rev=1)
        self.before = self.encode()
        self.tell(1)
        self.items = [BUCKLER, SWORD]
        self.post(CLAIM, style=0)
        self.tell(2)
        self.items = [BUCKLER, starter(0, serial=2, equipped=1)]
        self.post(EQUIP, item=SWORD[0])
        self.tell(3)
        self.fire = True
        self.post(BUY, node=36)
        self.tell(4)
        for action in start["actions"]:
            self.slots.append(slot(action))
            if len(self.slots) == 1:
                self.post(POST+"new", name="First steps", **self.slots[0])
            else:
                self.post(POST+"add", id=1, **self.slots[-1])
        self.tell(5)
        self.spent = True
        self.post("/play/allocate", attribute=1, points=5)
        self.tell(EXPLORING)
        self.ready = self.encode()
        self.base = self.departure()
        for trip in game["trips"]:
            self.play(trip)

    def tell(self, step):
        self.guide = step
        self.post(GUIDE, step=step)

    def departure(self):
        s = initial()
        idle = dict(xp=0, window=0, reset_at=NOW, points=0)
        s.update(rev=self.base["rev"], turns=64800, carry=0, turn_at=NOW, hp_at=NOW, stamina_at=NOW,
                 mana_at=NOW, zone=1, previous=0, discovered_at=NOW, character_xp=0, attributes=0,
                 skills=[dict(idle) for _ in range(3)], work=[dict(idle) for _ in range(2)])
        for node, count in zip(s["nodes"], (6, 6, 0)):
            node["remaining"] = count
        s["journey"].update(progress=0, exits=0, next_id=4,
                            sites=[dict(id=3, at=NOW, family=0, size=0, count=1, slots=[1, 0, 0, 1])])
        return s

    def play(self, trip):
        self.guide, self.report = EXPLORING+1, 1
        super().play(trip)

    def encode(self):
        p, s = self.player, self.base
        head = mark(self.guide, self.report) if self.guide >= EXPLORING else b""
        head += patrol.history(self.rows)
        if self.slots:
            head += library(2, 1, record(1, "First steps", *self.slots))
        if self.fire:
            head += book(36)
        head += origin(self.owner, min(self.guide, 5))
        head += practice(patrol.skill(p, 1), patrol.skill(p, 2), self.opening, self.forms)
        items = self.items
        if self.rows:
            items = [(i, wear, *rest) for (i, _, *rest), wear in zip(items, (p["shield"], p["condition"]))]
        head += rack(len(items)+1, items, {4: (p["weapon"], 136, *worn()[2:])} if self.gear else {})
        if self.spent:
            head += b"PR11 0 5 0 0 0 0 " + (b"4 0 5 0 0 0 0 " if self.rows else b"0 ")
        if not self.rows:
            fields = {0: s["rev"], 5: p["hp"], 20: p["seed"]} | ({23: 0} if self.spent else {})
            return head + patch(self.born, fields)
        s.update({k: p[k] for k in ("hp", "stamina", "mana", "seed", "gold")})
        s["melee"] = dict(zip(("xp", "window", "reset_at", "points"), patrol.skill(p, 0)))
        s["journey"]["summary"]["prior_exits"] = 0
        return head + packed(s)


class Late(patrol.Campaign):
    """An older character. It took five steps, and may have started the sixth."""

    def __init__(self, game, sword, guided=True):
        self.guide, self.report = (EXPLORING, 0) if guided else (5, None)
        super().__init__(game, sword)
        # Whoever stands at the fifth step has saved a template.
        first = next(i for i, step in enumerate(self.steps) if step.trip)
        self.before, self.steps = self.steps[first-1].raw, self.steps[first:]

    def play(self, trip):
        if self.report is not None:
            self.guide, self.report = EXPLORING+1, 1 if trip["lane"] == "forest" else 2
        super().play(trip)

    def encode(self):
        raw = super().encode()
        old = origin(self.owner, 0)
        check("one first day", raw.count(old), 1)
        head = b"" if self.report is None else mark(self.guide, self.report)
        return head + raw.replace(old, origin(self.owner, 5))


@dataclass
class Text:
    """One lesson, with local wording where the controls differ."""
    banner: str
    title: str
    body: str
    tab: str
    page: str


class Player:
    """One character of a server without accounts."""

    def __init__(self, port, save, name, counts):
        self.port, self.save, self.name, self.counts = port, save, name, counts
        self.target = sibling(save, name)

    @property
    def raw(self):
        return self.target.read_bytes()

    @property
    def rev(self):
        return base_fields(self.raw)[0]

    def form(self, **fields):
        return dict(player=self.name, rev=self.rev, **fields)

    def path(self, path):
        return f"/c/{self.name}{path}"

    def look(self, path="/"):
        with untouched(self.save):
            return scoped(request(self.port, self.path(path)), self.name, self.rev)

    def do(self, path, **fields):
        rev = self.rev
        with untouched(self.save, self.name):
            page = scoped(request(self.port, self.path(path), self.form(**fields)), self.name, rev+1)
        self.counts["accepted"] += 1
        return page

    def refuse(self, code, path, status=400, **fields):
        with untouched(self.save):
            error(request(self.port, self.path(path), self.form(**fields)), status, code)
        self.counts[code] += 1

    def offers(self, page, path=GUIDE, key="step"):
        return sorted(set(map(int, page.values(self.path(path), key))))


def bars(page):
    """The banner, or nothing."""
    count = page.html.count(BAR)
    check("at most one banner", count < 2, True)
    return unescape(page.html.split(BAR, 1)[1].split("</section>", 1)[0]) if count else ""


def marked(page):
    return re.findall(r'<a class="guide-next" href="[^"]*"(?: aria-current="page")?>([^<]*)'
                      r'<span class="spoken"> · Next step</span></a>', page.html)


def guided(who, texts, step, ready):
    """The pages of one step. The banner stands on every page and each choice exists once."""
    text = texts[step]
    to, tab = PLACES[step]
    choices = [FINISHED] if step == DONE else ([step+1] if ready else []) + [SKIPPED]
    for path in ("/", "/character", "/explore", "/map", "/skills"):
        page = who.look(path)
        shown = bars(page)
        banner = "Step complete." if 1 <= step <= 5 and ready else text.banner
        check("banner", banner in shown, True)
        check("marked menu entry", marked(page), [tab] if tab else [])
        check("link to the next page", f'href="{who.path(to)}"' in shown, bool(to) and to != path
              and not (step == DONE and ready))
        # A choice exists once, also where the guide has a section of its own.
        waits = step == DONE and not ready and path != "/"
        check("choices", page.values(who.path(GUIDE), "step"), [] if waits else list(map(str, choices)))
    home = unescape(who.look().html)
    if step == 5:
        expected = "Attribute points spent" if ready else 'Spend your remaining attribute points on <a href="' + who.path("/character") + '">Character</a>.'
        check("attribute lesson", expected in home, True)
    if step >= EXPLORING:
        check("text on Location", (text.title in home, text.body in home), (True, True))
    who.counts["guided pages"] += 5


def quiet(who, *paths):
    """No banner and no choice of the guide."""
    for path in paths or ("/", "/character", "/explore", "/map", "/skills"):
        page = who.look(path)
        check("no banner " + path, (bars(page), marked(page), who.offers(page)), ("", [], []))


def requests(who, step, ready):
    """Every other step is refused and nothing is written."""
    ended = step > DONE
    for number in range(16):
        if ended:
            code = "TUTORIAL_COMPLETE" if number == SKIPPED or (number == 0 and step == SKIPPED) else "INVALID_STEP"
        elif number == SKIPPED or (number == step+1 and ready):
            continue
        else:
            code = "INVALID_STEP"
        who.refuse(code, GUIDE, step=number)


def turn_back(who, forms):
    """Refusals of the guided exploration that come before its special rules."""
    for fields, code in forms:
        who.refuse(code, EXPLORE, **fields)


def first_day(binary, assets, pupil, texts, counts):
    """The server restarts after every form. Two of the replies never arrive."""
    kept = {}
    with fixture(ROOT_SAVE) as save, preserved(save):
        target = sibling(save, FIRST)
        with ExitStack() as servers:
            port = servers.enter_context(resume(binary, assets, save, NOW))
            with untouched(save, FIRST):
                scoped(request(port, CREATE, dict(name=FIRST)), FIRST, 1)
            compare_bytes(target.read_bytes(), pupil.before)
            for post in pupil.steps:
                who = Player(port, save, FIRST, counts)
                step, _ = told(who.raw)
                path = post.path.removeprefix(who.path(""))
                ready = path in (GUIDE, POST+"add")  # One action already makes a template.
                if path == EXPLORE:
                    page = who.look(EXPLORE.removeprefix("/play"))
                    check("fixed offer", [[(f["name"], f["value"], f["type"]) for f in fields[2:]]
                          for action, fields in page.forms if action == post.path],
                          [[("terms", "0-0-0", "hidden"), ("tier", "1", "hidden"), ("turns", "100", "hidden")]])
                    turn_back(who, [(dict(tier=1, turns=99), "INVALID_TURNS"), (dict(tier=1, turns=2501), "INVALID_TURNS"),
                                    (dict(tier=0, turns=100), "INVALID_TIER"), (dict(tier=2, turns=100), "INVALID_TIER")])
                guided(who, texts, step, ready)
                requests(who, step, ready)
                kept.setdefault(step, who.raw)
                with untouched(save):
                    error(request(port, post.path, post.form | dict(player=SECOND)), 400, "WRONG_CHARACTER")
                    counts["WRONG_CHARACTER"] += 1
                with untouched(save, FIRST):
                    if path in (GUIDE, EXPLORE) and post.form.get("step") in (None, EXPLORING):
                        unread(port, post.path, post.form, target)
                        counts["lost_reply"] += 1
                    else:
                        scoped(request(port, post.path, post.form), FIRST, post.form["rev"]+1)
                compare_bytes(target.read_bytes(), post.raw)
                counts["accepted"] += 1
                servers.close()
                port = servers.enter_context(resume(binary, assets, save, NOW))
                with untouched(save):
                    error(request(port, post.path, post.form), 409, "STALE_FORM")
                counts["STALE_FORM"] += 1
                counts["restarted"] += 1
        # Keep the full solo result for the byte-for-byte party replay, including fight history.
        explored = target.read_bytes()
    kept[EXPLORING+1] = pupil.steps[-1].raw
    return kept, explored


def renamed(raw, name, old=FIRST):
    head, middle, tail = raw.partition(f"PR14 {old} ".encode())
    check("one name", (bool(middle), tail.count(b"PR14 ")), (True, 0))
    return head + f"PR14 {name} ".encode() + tail


def twin(raw, name=SECOND):
    """The same save of a character that skipped the guide after its guided exploration."""
    step, report = told(raw)
    own = mark(step, report)
    newer, inner = split_outer(raw, 50)
    check("own record", inner.startswith(own), True)
    return renamed(newer + mark(SKIPPED, report) + inner[len(own):], name)


# Page, form and the step that follows. Other deeds between them do not count.
DEEDS = [
    ("/", GATHER, dict(node=0, turns=30), 7),
    ("/sites", ROOM, dict(site=3), 8),
    ("/", REMOVE, dict(slot=102), 8),
    ("/", GATHER, dict(node=1, turns=120), 9),
    ("/", GATHER, dict(node=0, turns=30), 9),
    ("/map", TRAVEL, dict(destination=0), 10),
    ("/map", TRAVEL, dict(destination=1), 10),
    ("/map", TRAVEL, dict(destination=0), 10),
    ("/workshop", CRAFT, dict(recipe=1, quantity=1), 11),
    ("/map", TRAVEL, dict(destination=1), 11),
    ("/map", TRAVEL, dict(destination=0), 11),
    ("/workshop", CRAFT, dict(recipe=1, quantity=1), 12),
]


class Pair:
    """A pupil and its twin without the guide take the same action at the same time."""

    def __init__(self, port, save, counts):
        self.pupil, self.other = (Player(port, save, name, counts) for name in (FIRST, SECOND))

    @staticmethod
    def write(save, raw):
        sibling(save, FIRST).write_bytes(raw)
        sibling(save, SECOND).write_bytes(twin(raw))

    def play(self, path, **fields):
        form = self.pupil.form(**fields)
        page = self.pupil.do(path, **fields)
        self.other.do(path, **fields)
        compare_bytes(twin(self.pupil.raw), self.other.raw)
        self.pupil.counts["twins"] += 1
        self.last = path, form
        return page

    def do(self, path, step, report, **fields):
        self.play(path, **fields)
        check(path, told(self.pupil.raw), (step, report))

    def stale(self):
        path, form = self.last
        with untouched(self.pupil.save):
            error(request(self.pupil.port, self.pupil.path(path), form), 409, "STALE_FORM")
        self.pupil.counts["STALE_FORM"] += 1


def deeds(binary, assets, start, texts, counts):
    """The remaining steps, with a restart after every deed."""
    kept, report = {}, told(start)[1]
    with fixture(ROOT_SAVE) as save, preserved(save):
        Pair.write(save, start)
        pair = None
        for page, path, fields, after in [*DEEDS, (None,)*4]:
            with resume(binary, assets, save, NOW) as port:
                last, pair = pair, Pair(port, save, counts)
                if last:
                    pair.last = last.last
                    pair.stale()
                    counts["restarted"] += 1
                who = pair.pupil
                step, _ = told(who.raw)
                kept.setdefault(step, who.raw)
                guided(who, texts, step, False)
                requests(who, step, step == DONE)
                if path:
                    quiet(pair.other, "/", page)
                    pair.do(path, after, report, **fields)
    return kept


def advised(who, *parts):
    """The guide always names a way on."""
    home = who.look()
    for part in parts:
        check("advice", part in home.html, True)
    check("skip", who.offers(home), [SKIPPED])


def by_hand(binary, assets, seven, counts):
    """A site also counts when the player decides every round. The guide waits as long as the fight."""
    held = "You are in the middle of a site fight."
    with fixture(ROOT_SAVE) as save, preserved(save):
        Pair.write(save, seven)
        with resume(binary, assets, save, NOW) as port:
            Pair(port, save, counts).do(START, 7, 1, map=0, site=3)
        fighting = True
        while fighting:
            with resume(binary, assets, save, NOW) as port:
                pair = Pair(port, save, counts)
                advised(pair.pupil, held, f'href="{pair.pupil.path("/site-fight")}"')
                pair.pupil.refuse("ENCOUNTER_SITE_LOCKED", EXPLORE, tier=1, turns=100)
                page = pair.play(ROUND, target=0)
                pair.stale()
                fighting = "<h1>Round " in page.html
                check("step after a round", told(pair.pupil.raw), (7 if fighting else 8, 1))
                counts["rounds"] += 1
        check("room log", "<h1>Site cleared</h1>" in page.html, True)
        # The site can also be left in the middle of a fight.
        Pair.write(save, seven)
        with resume(binary, assets, save, NOW) as port:
            pair = Pair(port, save, counts)
            pair.do(START, 7, 1, map=0, site=3)
            pair.do(ABANDON, 7, 1, site=3)
            advised(pair.pupil, "No site is left here.")


def setbacks(binary, assets, kept, counts):
    """Bad luck leaves the step as it is, and the guide still says how to go on."""
    seven, nine = kept[EXPLORING+1], kept[9]
    # One health point and a random state that ends the next fight in a knockout.
    weak = lambda raw: player(raw)[0] + patch(player(raw)[1], {5: 1, 20: 0})
    with fixture(ROOT_SAVE) as save, preserved(save):
        # The site is given up. Another journey finds the next one.
        Pair.write(save, seven)
        with resume(binary, assets, save, NOW) as port:
            pair = Pair(port, save, counts)
            pair.do(ABANDON, 7, 1, site=3)
            advised(pair.pupil, "No site is left here.")
            pair.do(EXPLORE, 7, 0, tier=1, turns=2500)
        # The mouse wins in the site and later in a hunt.
        Pair.write(save, weak(seven))
        with resume(binary, assets, save, NOW) as port:
            pair = Pair(port, save, counts)
            pair.do(ROOM, 7, 1, site=3)
            advised(pair.pupil, "You were knocked out.")
            pair.do(RECOVER, 7, 1)
            advised(pair.pupil, "Leave town first.")
        Pair.write(save, weak(nine))
        with resume(binary, assets, save, NOW) as port:
            pair = Pair(port, save, counts)
            pair.do(FIGHT, 9, 1, mob=1)
            advised(pair.pupil, "You were knocked out.")
            pair.do(RECOVER, 9, 1)
            advised(pair.pupil, "You are already in Millbrook.")
            pair.do(TRAVEL, 9, 1, destination=1)
            pair.do(TRAVEL, 10, 1, destination=0)
    counts["setbacks"] += 3


def advanced(raw, step):
    """The next save after a form of the guide. Only the revision and its own step change."""
    newer, inner = split_outer(raw, 50)
    now, report = told(inner)
    head, base = player(inner)
    if head.startswith(b"PR50 "):
        head = mark(step, report) + head.split(b" ", 3)[3]
    else:
        words = head.split(b" ")
        i = words.index(b"PR14") + 3
        check("first day", int(words[i]), now)
        words[i] = str(step).encode()
        head = b" ".join(words)
    return newer + head + patch(base, {0: base_fields(raw)[0]+1})


def skips(binary, assets, kept, counts):
    """The guide can end at each of its thirteen steps."""
    check("all steps", sorted(kept), list(range(DONE+1)))
    with fixture(ROOT_SAVE) as save, preserved(save):
        names = {step: f"Step_{step:02}" for step in kept}
        for step, name in names.items():
            sibling(save, name).write_bytes(renamed(kept[step], name))
        expected = {step: advanced(renamed(raw, names[step]), SKIPPED) for step, raw in kept.items()}
        with resume(binary, assets, save, NOW) as port:
            for step, name in names.items():
                who = Player(port, save, name, counts)
                form = who.form(step=SKIPPED)
                who.do(GUIDE, step=SKIPPED)
                compare_bytes(who.raw, expected[step])
                with untouched(save):
                    error(request(port, who.path(GUIDE), form), 409, "STALE_FORM")
                counts["skipped"] += 1
        with resume(binary, assets, save, NOW) as port:
            for step, name in names.items():
                who = Player(port, save, name, counts)
                quiet(who)
                requests(who, SKIPPED, False)
                if step == EXPLORING:
                    page = who.look("/explore")
                    check("ordinary offer", [f["name"] for action, fields in page.forms
                          if action == who.path(EXPLORE) for f in fields[2:]], ["terms", "tier", "focus", "turns"])
                    check("free amount", 'name="turns" min="100" max="2500"' in page.html, True)


def graduated(raw):
    """The achievement record with The Graduate earned now."""
    head, middle, tail = raw.partition(b"PR24 ")
    check("achievements tracked", bool(middle), True)
    words = tail.split(b" ")
    first = 14 + 2*int(words[12])
    rows = [words[i:i+3] for i in range(first, first+3*int(words[first-1]), 3)]
    check("not earned before", str(GRADUATE).encode() in [row[0] for row in rows], False)
    rows.append([str(n).encode() for n in (GRADUATE, NOW, 0)])
    rows.sort(key=lambda row: int(row[0]))
    words[first-1:first+3*len(rows)-3] = [str(len(rows)).encode(), *(word for row in rows for word in row)]
    return head + middle + b" ".join(words)


def finish(binary, assets, start, texts, counts):
    """Only the player's own confirmation ends the guide. Tracked achievements record it once."""
    with fixture(ROOT_SAVE) as save, preserved(save):
        for name in (FIRST, SECOND):
            sibling(save, name).write_bytes(renamed(start, name))
        with resume(binary, assets, save, NOW) as port:
            plain, proud = (Player(port, save, name, counts) for name in (FIRST, SECOND))
            for who in (plain, proud):
                guided(who, texts, DONE, False)
                requests(who, DONE, True)
            check("warning", "does not track achievements" in plain.look().html, True)
            check("offer to track", plain.look().values(plain.path(TRACK), "rev"), [str(plain.rev)])
            proud.do(TRACK)
            check("tracked", b"PR24 " in proud.raw, True)
            guided(proud, texts, DONE, True)
            for who in (plain, proud):
                expected = advanced(who.raw, FINISHED)
                form = who.form(step=FINISHED)
                who.do(GUIDE, step=FINISHED)
                compare_bytes(who.raw, graduated(expected) if who is proud else expected)
                with untouched(save):
                    error(request(port, who.path(GUIDE), form), 409, "STALE_FORM")
        with resume(binary, assets, save, NOW) as port:
            for who in (Player(port, save, name, counts) for name in (FIRST, SECOND)):
                quiet(who)
                requests(who, FINISHED, False)
            who.do(TITLE, achievement=GRADUATE)
            check("title", "The Graduate" in who.look().html, True)
            # Tracking that begins later cannot repeat the end of the guide.
            late = Player(port, save, FIRST, counts)
            late.do(TRACK)
            late.refuse("NOT_UNLOCKED", TITLE, achievement=GRADUATE)


def replay(binary, assets, start, steps, name, counts):
    """The guided exploration of a character with any level, region and luck."""
    with fixture(ROOT_SAVE) as save, preserved(save):
        target = sibling(save, name)
        target.write_bytes(start)
        with resume(binary, assets, save, NOW) as port:
            for post in steps:
                who, form = Player(port, save, name, counts), post.form
                if post.trip:
                    # An ordinary journey offers focus. This guided one is fixed.
                    check("no guided focus", form.get("focus", 0), 0)
                    form = {key: value for key, value in form.items() if key != "focus"}
                    page = who.look("/explore")
                    check("one fixed offer", [[(f["name"], f["value"], f["type"]) for f in fields]
                          for action, fields in page.forms if action == post.path],
                          [[(key, value, "hidden") for key, value in priced(form).items()]])
                    # An old page can still ask for another amount.
                    form = form | dict(turns=2500)
                with untouched(save, name):
                    scoped(request(port, post.path, form), name, form["rev"]+1)
                compare_bytes(target.read_bytes(), post.raw)
                counts["accepted"] += 1
        with resume(binary, assets, save, NOW) as port:
            who = Player(port, save, name, counts)
            t = post.trip
            page = who.look("/journey")
            check("receipt", f'{t["spent"]} turns spent of 100 offered' in page.html, True)
            check("refund", "50 turns refunded" in page.html, t["spent"] == 50)
            with untouched(save):
                error(request(port, post.path, post.form), 409, "STALE_FORM")
            counts["STALE_FORM"] += 1
            counts["guided"] += 1
            counts[("wins", "defeats", "wounded", "escapes")[t["fights"][0]["result"]-1]] += 1


def interrupted(binary, assets, start, post, explored, counts):
    """The guided exploration happens once and completely, or not at all."""
    with fixture(ROOT_SAVE) as save, preserved(save):
        target = sibling(save, FIRST)
        target.write_bytes(start)
        with resume(binary, assets, save, NOW) as port:
            gate = Barrier(2, timeout=5)

            def send(_):
                gate.wait()
                return request(port, post.path, post.form)

            with ThreadPoolExecutor(2) as browsers:
                winner, loser = sorted(browsers.map(send, range(2)))
            scoped(winner, FIRST, post.form["rev"]+1)
            error(loser, 409, "STALE_FORM")
            check("one exploration", target.read_bytes() == explored, True)
    counts["simultaneous"] += 1

    def killed(command, wait=0, hand=None, written=0):
        with fixture(ROOT_SAVE) as save:
            target = sibling(save, FIRST)
            target.write_bytes(start)
            with instance(command, assets, save.parent, NOW) as (port, proc):
                if hand:
                    # The first request of a day also makes a copy of the folder. The next replacement is the save.
                    ok(request(port, "/"))
                    with hand.replacing(proc, written):
                        frame(port, post.path, post.form, abandon=True)
                else:
                    frame(port, post.path, post.form, abandon=True)
                    sleep(wait)
                    proc.kill()
                    proc.wait(timeout=3)
            done = target.read_bytes() == explored
            check("old or new", done or target.read_bytes() == start, True)
            if hand:
                check("saved at replacement", done, bool(written))
            with resume(binary, assets, save, NOW) as port:
                reply = request(port, post.path, post.form)
                if done:
                    error(reply, 409, "STALE_FORM")
                else:
                    scoped(reply, FIRST, post.form["rev"]+1)
                check("one exploration", target.read_bytes() == explored, True)
        counts["killed"] += 1

    # The server dies at different moments of the same action, two of them right before and right after the save.
    for wait in range(1, 9):
        killed(binary, wait/500)
    with controlled(binary) as (command, hand):
        hand.clock(NOW)
        for written in (0, 1):
            killed(command, hand=hand, written=written)


def undisturbed(binary, assets, games, sword, counts):
    """Characters that already play. Nobody has to follow the guide."""
    quiet_game = next(g for g in games if g["name"] == "named")
    # Exploring at the fifth step stays an ordinary journey.
    game = Late(quiet_game, sword, guided=False)
    patrol.replay(binary, assets, game, Counter())
    counts["ordinary"] += sum(bool(step.trip) for step in game.steps)
    with fixture(ROOT_SAVE) as save, preserved(save):
        for step in range(6):
            name = f"Step_{step:02}"
            raw = renamed(game.before, name)
            sibling(save, name).write_bytes(raw.replace(origin(name, 5), origin(name, step)))
        with resume(binary, assets, save, NOW) as port:
            for step in range(6):
                who = Player(port, save, f"Step_{step:02}", counts)
                quiet(who, "/explore", "/map", "/sites")
                # Location and the pages of the step itself still offer it, as in earlier releases.
                for path, offered in (("/", True), ("/equipment", step in (1, 2))):
                    page = who.look(path)
                    check("no banner", (bars(page), marked(page)), ("", []))
                    check("quiet offer on " + path, SKIPPED in who.offers(page), offered)
            # The first campaign without a name has no guide.
            page = Page(ok(request(port, "/")))
            check("unnamed", (bars(page), page.values(GUIDE, "step")), ("", []))
            for step in (0, 1, 6, SKIPPED):
                reject(port, save, GUIDE, dict(rev=1, step=step), 404, "NOT_FOUND")
    counts["undisturbed"] += 7


def shared(client, texts, step, *paths):
    """A page of the whole group names the step and links to the player's own guide."""
    for path in paths:
        html = unescape(party.expect(client.request(path), 200).decode())
        check("one banner", html.count(BAR), 1)
        shown = html.split(BAR, 1)[1].split("</section>", 1)[0]
        check("step", texts[step].banner in shown, True)
        check("link home", re.findall(r'<a href="([^"]*)"', shown), [client.base+"/"])
        check("no form of the guide", client.base+GUIDE in html, False)


def together(binary, assets, pupil, explored, twelve, texts, counts):
    """Three members of one group stand at different steps. Nobody moves another one."""
    app = binary, assets
    starts = {party.A: renamed(birth(), party.A), party.B: renamed(pupil.ready, party.B),
              party.C: renamed(twelve, party.C)}
    pages = ("/friends", "/leaderboard", "/mail", "/bosses", "/arena", "/guild", "/expeditions")
    with fixture(party.world()) as save:
        files = {name: party.member(save, name) for name in starts}
        for name, raw in starts.items():
            files[name].write_bytes(raw)

        def act(client, path, expected, *, added=None, **fields):
            form = client.fields(client.rev, **fields)
            with party.guard(save, files[client.name], expected, added=added):
                reply = client.request(path, form)
                client.rev += 1
                client.page(reply)
            with party.guard(save):
                party.expect(client.request(path, form), 409, "STALE_FORM")
            counts["accepted"] += 1
            counts["STALE_FORM"] += 1
            return reply, form

        with party.server(app, save) as server:
            a, b, c = (server.login(name, base_fields(raw)[0]) for name, raw in starts.items())
            with party.guard(save):
                for client, step in ((a, 0), (b, EXPLORING), (c, DONE)):
                    page = client.page(client.request("/"))
                    check("own step", texts[step].banner in unescape(page.html), True)
                    shared(client, texts, step, *pages)
                own = a.fields(1, step=1)
                party.expect(a.request(GUIDE, dict(own, player=party.B)), 400, "WRONG_CHARACTER")
                party.expect(a.request(GUIDE, dict(own, csrf=b.csrf)), 403)
                party.expect(party.frame(server.port, b.base+GUIDE, b.fields(b.rev, step=SKIPPED), cookie=a.cookie), 403)
                party.expect(a.request(GUIDE, a.fields(1, step=2)), 400, "INVALID_STEP")
                party.expect(b.request(GUIDE, b.fields(b.rev, step=7)), 400, "INVALID_STEP")
            reply, first = act(a, GUIDE, advanced(starts[party.A], 1), step=1)
            check("old news of a new player", cookie(reply), SEEN)
            reply, last = act(b, EXPLORE, renamed(explored, party.B), tier=1, turns=100)
            check("no other mark", cookie(reply), None)
            # A member starts without achievements and can begin before the end.
            form = c.fields(c.rev)
            c.page(c.request("/"))
            party.expect(c.request(TRACK, form), 200)
            c.rev += 1
            raw = files[party.C].read_bytes()
            check("tracked", raw.count(b"PR24 "), 1)
            # Cedar finishes in Millbrook and is the only member tracking achievements.
            news = announcements([(NOW, 1, (3, 3, GRADUATE, 0))])
            act(c, GUIDE, graduated(advanced(raw, FINISHED)), step=FINISHED, added=news)
            act(a, GUIDE, advanced(files[party.A].read_bytes(), SKIPPED), step=SKIPPED)
            with party.guard(save):
                shared(b, texts, 7, *pages)
                for client in (a, c):
                    for path in pages:
                        html = party.expect(client.request(path), 200).decode()
                        check("no banner", BAR in html, False)
        with party.server(app, save) as server:
            a, b = server.login(party.A, a.rev), server.login(party.B, b.rev)
            with party.guard(save):
                party.expect(a.request(GUIDE, dict(first, csrf=a.csrf)), 409, "STALE_FORM")
                party.expect(b.request(EXPLORE, dict(last, csrf=b.csrf)), 409, "STALE_FORM")
                shared(b, texts, 7, *pages)
    counts["members"] += 3


# The newest entry has its own number above the hints, the news count starts at bit 24.
NEWS, SEEN = 24, 22 << 24
MARKS = {"/storage": (1, "Town Stash"), "/talents": (3, "Skill Tree"), "/templates": (4, "Combat Templates"),
         "/achievements": (6, "Achievements"), "/bestiary": (7, "Bestiary"), "/equipment": (8, "Equipment"),
         "/quests": (9, "Quests & Shop"), "/training": (10, "Training Grounds"), "/map": (11, "Zone Map"),
         "/sites": (12, "Encounter Sites"), "/forge": (0, "The Forge"), "/casino": (13, "Casino")}


def cookie(reply):
    """The new marks in this reply, independent of prior confirmations."""
    marks = None
    for line in reply[1].get_all("Set-Cookie", []):
        if not line.startswith(("pr_hint_", "pr_news=")):
            continue
        value, rest = line.split(";", 1)
        check("cookie attributes", rest, " Path=/; HttpOnly; SameSite=Strict; Max-Age=34560000")
        key, n = value.split("=")
        marks = (marks or 0) | (int(n) << 24 if key == "pr_news" else 1 << int(key[8:]))
    return marks


class Browser:
    """A browser that keeps the number of the explained features."""

    html = ""

    def __init__(self, port, save, name, seen=None):
        self.port, self.save, self.name, self.seen = port, save, name, seen
        self.rev = base_fields(sibling(save, name).read_bytes())[0]

    def send(self, path, form=None):
        kept = None if self.seen is None else f"pr_hints={self.seen}"
        reply = party.frame(self.port, f"/c/{self.name}{path}", form, cookie=kept)
        value = cookie(reply)
        check("a refusal keeps the browser's number", reply[0] == 200 or value is None, True)
        if value is not None:
            self.seen = ((self.seen or 0) & (0xffffff if value >> 24 else 0xffffffff)) | value
        return reply

    def titles(self, path):
        html = self.html = unescape(party.expect(self.send(path), 200).decode())
        page = scoped((200, html.encode()), self.name, self.rev)
        prefix = f"/c/{self.name}{HINT}{path}"
        forms = [int(fields[3]["value"]) for action, fields in page.forms if action == prefix]
        found = [part.split("</h2>")[0].split("<h2>")[1] for part in html.split('<section class="panel guide feature">')[1:]]
        check("a button for each explanation", len(forms), len(found))
        return dict(zip(forms, found))

    def confirm(self, path, number):
        form = dict(player=self.name, rev=self.rev, hint=number)
        return self.send(HINT+path, form)


def explained(binary, assets, town, field, counts):
    """Each page explains itself until this browser has confirmed it. The save never changes."""
    with fixture(ROOT_SAVE) as save, preserved(save):
        fresh = renamed(birth(), "Hazel")
        for name, raw in ((FIRST, town), (SECOND, field), ("Hazel", fresh)):
            sibling(save, name).write_bytes(renamed(raw, name) if name != "Hazel" else raw)
        with resume(binary, assets, save, NOW) as port:
            with untouched(save):
                mine = Browser(port, save, FIRST)
                check("news first", list(mine.titles("/")), [NEWS])
                for path, (number, title) in MARKS.items():
                    check("explanation of " + path, mine.titles(path), {number: title})
                    before = mine.seen or 0
                    reply = mine.confirm(path, number)
                    party.expect(reply, 200)
                    check("one more mark", mine.seen, before | 1 << number)
                    check("explained once", mine.titles(path), {})
                    # A second press changes nothing, so no cookie is sent.
                    check("no news", cookie(mine.confirm(path, number)), None)
                    counts["hints"] += 1
                party.expect(mine.confirm("/", NEWS), 200)
                check("news seen", (mine.seen >> 24, mine.titles("/")), (SEEN >> 24, {}))
                # Another browser starts again, and an unreadable number confirms nothing.
                for bad in ("x", "-1", "4294967296", "1x"):
                    other = Browser(port, save, FIRST, bad)
                    check("unreadable", other.titles("/storage"), {1: "Town Stash"})
                for number in (14, 23, 25, 4294967295):
                    party.expect(mine.confirm("/storage", number), 400, "INVALID_FORM")
                for form in (dict(player=FIRST, rev=1), dict(player=FIRST, hint=1),
                             dict(player=FIRST, rev=1, hint="01"), dict(player=FIRST, rev=1, hint=1, step=2)):
                    party.expect(mine.send(HINT+"/storage", form), 400, "INVALID_FORM")
                party.expect(mine.send(HINT+"/storage", dict(player=SECOND, rev=1, hint=1)), 400, "WRONG_CHARACTER")
                for path in ("/nowhere", "/play/rest", "storage", ""):
                    party.expect(mine.confirm(path, 1), 404)
                party.expect(mine.send(HINT+"/storage"), (404, 405))
                # Outside a town the casino has nothing to explain.
                other = Browser(port, save, SECOND)
                check("casino in the wild", other.titles("/casino"), {})
                # The guide comes before every hint.
                for path in MARKS:
                    check("quiet during the guide", Browser(port, save, "Hazel").titles(path), {})
            hazel = Browser(port, save, "Hazel")
            with untouched(save, "Hazel"):
                party.expect(hazel.send(GUIDE, dict(player="Hazel", rev=1, step=SKIPPED)), 200)
            hazel.rev += 1
            with untouched(save):
                check("no old news", (hazel.seen, hazel.titles("/")), (SEEN, {}))


def loot(binary, assets, start, counts):
    """Loot that waits for a choice hides every other explanation until it is gone."""
    head, base = player(start)
    pack = packed(initial(), next_id=2, sessions=[(1, NOW, [(34, 1), (34, 1)])]).split(b"PR5 ")[0]
    with fixture(ROOT_SAVE) as save, preserved(save):
        sibling(save, FIRST).write_bytes(head + pack + base)
        for later, titles in ((0, {2: "Loot Overflow"}), (600_000, {1: "Town Stash"})):
            with resume(binary, assets, save, NOW+later) as port, untouched(save):
                for path, (number, title) in MARKS.items():
                    expected = titles if path == "/storage" else {number: title} if later else {}
                    check("explanation of " + path, Browser(port, save, FIRST).titles(path), expected)
                check("news", list(Browser(port, save, FIRST).titles("/")), [NEWS] if later else [])
    counts["hints"] += 1


def slowed(binary, assets, start, cases, counts):
    """Every page names the skill whose rate the original would name."""
    with fixture(ROOT_SAVE) as save, preserved(save):
        for i, case in enumerate(cases):
            rows = {row["kind"].capitalize(): row for row in case["rows"]}
            sibling(save, f"Slow_{i:02}").write_bytes(trained(start, f"Slow_{i:02}", rows))
        with resume(binary, assets, save, NOW) as port, untouched(save):
            for i, case in enumerate(cases):
                who = Browser(port, save, f"Slow_{i:02}", SEEN)
                title = {5: "XP Rate"} if case["skillName"] else {}
                text = f"Your {case['skillName'].capitalize()} XP Rate dropped to {case['rate']}%."
                for path in ("/", "/rest", "/skills", "/inventory"):
                    check("slow skill", (who.titles(path), text in who.html), (title, bool(title)))
                check("next to another explanation", who.titles("/map"), title | {11: "Zone Map"})
                if title:
                    party.expect(who.confirm("/rest", 5), 200)
                    check("explained once", (who.titles("/rest"), who.titles("/map")), ({}, {11: "Zone Map"}))
                    counts["slow"] += 1


# What blocks an exploration, its refusal, what the guide says and what helps.
BLOCKED = {
    "Fallen": ({5: 0, 11: 100, 17: 0, 18: 2}, "IS_RECOVERING", "You were knocked out.",
               [(RECOVER, {}), (TRAVEL, dict(destination=1))]),
    "Away": ({17: 0, 18: 2}, "WRONG_ZONE", "Leave town first.", [(TRAVEL, dict(destination=1))]),
    "Tired": ({1: 99}, "INSUFFICIENT_TURNS", "You need 100 turns for this.", []),
}


def blocked(binary, assets, six, counts):
    """The ordinary refusals come first. The guided exploration waits until their reason is gone."""
    head, base = player(six)
    form = dict(tier=1, turns=2500)
    with fixture(ROOT_SAVE) as save, preserved(save):
        for name, (fields, *_) in BLOCKED.items():
            sibling(save, name).write_bytes(renamed(head + patch(base, fields), name))
        free = advanced(head + patch(base, {1: 99}), SKIPPED)
        sibling(save, "Free").write_bytes(renamed(free, "Free"))
        for later in (0, 1000):
            with resume(binary, assets, save, NOW+later) as port:
                for name, (_, code, advice, helps) in BLOCKED.items():
                    who = Player(port, save, name, counts)
                    if not later:
                        advised(who, advice)
                        who.refuse(code, EXPLORE, **form)
                        for path, fields in helps:
                            who.do(path, **fields)
                            check("still waiting", told(who.raw), (EXPLORING, 0))
                    if bool(later) != bool(helps):
                        who.do(EXPLORE, **form)
                        check("guided at last", told(who.raw), (EXPLORING+1, 1))
                        counts["blocked"] += 1
                if later:
                    # The bank now holds 100 turns. That is enough for the guide only.
                    Player(port, save, "Free", counts).refuse("INSUFFICIENT_TURNS", EXPLORE, **form)


def damaged(binary, assets, kept, counts):
    """A record that no play of this game leaves is refused, and the other characters still open."""
    six, seven, eight = kept[EXPLORING], kept[EXPLORING+1], kept[EXPLORING+2]
    body = six.removeprefix(mark(6))
    fought = seven.removeprefix(mark(7, 1))
    cases = {
        "early_step": mark(5)+body, "late_step": mark(15)+body, "first_step": mark(0)+body,
        "no_fight": mark(6, 1)+body, "no_report": mark(7, 1)+body, "wrong_report": mark(7, 2)+fought,
        "unknown_report": mark(7, 3)+fought, "still_exploring": mark(6, 1)+fought,
        "no_room": mark(8, 1)+fought, "done_early": mark(FINISHED, 1)+fought, "skipped_other": mark(SKIPPED, 2)+fought,
        "older_first_day": six.replace(origin(FIRST, 5), origin(FIRST, 4)),
        "finished_first_day": six.replace(origin(FIRST, 5), origin(FIRST, FINISHED)),
        "twice": mark(6)+six, "leading_zero": b"PR50 06 0 "+body, "short": b"PR50 6 "+body,
        "signed": b"PR50 -6 0 "+body, "too_large": b"PR50 4294967302 0 "+body,
        "not_outside": body.replace(b"PR15 ", mark(6)+b"PR15 ", 1),
        "changed_amount": fought_with(seven, offered=101), "changed_turn": fought_with(seven, turn=49),
        "changed_enemy": fought_with(seven, mob=0), "changed_charge": fought_with(seven, spent=99),
    }
    good = {"ready": six, "walked": seven, "cleared": eight, "skipped": mark(SKIPPED)+body,
            "skipped_later": mark(SKIPPED, 1)+fought}
    with fixture(ROOT_SAVE) as save, preserved(save):
        for name, raw in (cases | good).items():
            sibling(save, name).write_bytes(renamed(raw, name))
        with resume(binary, assets, save, NOW) as port, untouched(save):
            for name in cases:
                for path, form in (("/", None), (GUIDE, dict(player=name, rev=13, step=SKIPPED))):
                    try:
                        error(request(port, f"/c/{name}{path}", form), 503, "CHARACTER_UNAVAILABLE")
                    except AssertionError as exc:
                        raise AssertionError(f"{name}: {exc}") from exc
                counts["CHARACTER_UNAVAILABLE"] += 2
            for name in good:
                Player(port, save, name, counts).look()
    # The first campaign has no name and so no guide.
    with fixture(mark(6)+ROOT_SAVE) as save:
        refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    counts["INVALID_SAVE"] += 1


def fought_with(raw, **changes):
    """The guided report with one changed number. The rest of the save stays consistent."""
    head, base = player(raw)
    fields = base.split()
    # The journey's summary follows the only site. Its first event is the fight.
    start = fields.index(str(NOW).encode(), 280)
    check("summary", [int(n) for n in fields[start+1:start+4]], [100, 100, 1])
    places = dict(offered=start+1, spent=start+2, turn=start+11+12+1, mob=start+11+12+3)
    for key, value in changes.items():
        check("another value", fields[places[key]] != str(value).encode(), True)
        fields[places[key]] = str(value).encode()
    return head + b" ".join(fields) + b"\n"


WORK = ("Mining", "Woodcutting", "Foraging", "Refining", "Alchemy")
COMBAT = ("Melee", "Ranged", "Magic")
# The first of four base fields. Ranged and Magic have their own record.
FIELDS = dict(Mining=30, Woodcutting=34, Foraging=38, Refining=55, Alchemy=59, Melee=63)
ROW = re.compile(r"<h2>(\w+) · Level (\d+)</h2>\s*<p>([\d,]+) XP · \d+ talent points? earned( · Maximum level reached)?</p>"
                 r'<p>([\d,]+) XP this window · (?:Level (\d+) at ([\d,]+) XP · ([\d,]+) XP to go · )?<b class="(\w+)">XP rate (\d+)%</b></p>')


def number(text):
    return int(text.replace(",", ""))


def batches(rows, size):
    """Groups of equal size. The last one repeats its first row."""
    for i in range(0, len(rows), size):
        group = rows[i:i+size]
        yield group + group[:1]*(size-len(group))


def trained(raw, name, rows):
    """The same save under another name and with these rows of the original as its skills."""
    head, base = player(raw)
    fields = {skill: (r["xp"], r["window"], NOW, r["level"]-1) for skill, r in rows.items()}
    check("one practice record", head.count(practice()), 1)
    styles = {key.lower(): fields.pop(key) for key in ("Ranged", "Magic") if key in fields}
    values = {FIELDS[skill]+i: n for skill, row in fields.items() for i, n in enumerate(row)}
    return renamed(head.replace(practice(), practice(**styles)) + patch(base, values), name)


def rates(binary, assets, start, rows, counts):
    """Every level bound and every whole percent, five trades and three combat skills at a time."""
    work = list(batches([r for r in rows if r["kind"] == "mining"], len(WORK)))
    combat = list(batches([r for r in rows if r["kind"] == "melee"], len(COMBAT)))
    with fixture(ROOT_SAVE) as save, preserved(save):
        groups = {}
        for i in range(max(len(work), len(combat))):
            name = f"Skill_{i:03}"
            groups[name] = dict(zip((*WORK, *COMBAT), (*work[i % len(work)], *combat[i % len(combat)])))
            sibling(save, name).write_bytes(trained(start, name, groups[name]))
        with resume(binary, assets, save, NOW) as port, untouched(save):
            for name, expected in groups.items():
                html = ok(request(port, f"/c/{name}/skills"))
                shown = {row[0]: row[1:] for row in ROW.findall(html)}
                for skill, r in expected.items():
                    level, xp, last, window, following, at, left, mood, rate = shown[skill]
                    check(skill + " window", number(window), r["window"])
                    check(skill + " level", (int(level), number(xp), int(rate)), (r["level"], r["xp"], r["rate"]))
                    want = (str(r["level"]+1), r["next"], r["next"]-r["xp"]) if r["next"] else ("", 0, 0)
                    check(skill + " next level", (following, number(at or "0"), number(left or "0")), want)
                    check(skill + " last level", bool(last), r["next"] is None)
                    check(skill + " colour", mood, "good" if r["rate"] >= 70 else "fair" if r["rate"] >= 40 else "poor")
                total = int(re.search(r"<b>Total level (\d+)</b>", html)[1])
                # Seven trades that nobody has used yet stand at level one.
                check("total level", total, sum(r["level"] for r in expected.values()) + 7)
                counts["rates"] += len(expected)


def passes(binary, assets, start, rows, counts):
    """What one pass of a template costs, compared with what comes back meanwhile."""
    head, base = player(start)
    own = library(2, 1, record(1, "First steps", slot(34), slot(0)))
    check("own template", head.count(own), 1)
    line = re.compile(r"<p>(Stamina|Mana) · Costs up to ([\d,.]+), ([\d,.]+) comes back"
                      r'(?: · <b(?: class="rotation-alert")?>([^<]*)</b>)?</p>')
    with fixture(ROOT_SAVE) as save, preserved(save):
        for i, row in enumerate(rows):
            # A second action needs a condition. It does not change the cost.
            slots = [slot(normal) if then == 50 else slot(normal, 8, then=then) for normal, then in row["slots"]]
            raw = head.replace(own, library(2, 1, record(1, "Pass", *slots)))
            raw += patch(base, {7: row["pools"][0], 9: row["pools"][1]})
            sibling(save, f"Pass_{i:03}").write_bytes(renamed(raw, f"Pass_{i:03}"))
        with resume(binary, assets, save, NOW) as port, untouched(save):
            for i, row in enumerate(rows):
                html = ok(request(port, f"/c/Pass_{i:03}/templates/1"))
                expected = []
                for pool, cost, regained, label in zip(("Stamina", "Mana"), row["cost"], row["regained"], row["labels"]):
                    if label is not None:
                        check("pool", label.split(":")[0], pool)
                        label = label.split(": ")[1]
                        if label == "Sustainable":
                            label = "Recovery covers the average cost"
                        rounds = re.fullmatch(r"~([\d,]+) rounds? before exhaustion", label)
                        # The original counts passes and calls them rounds.
                        label = f"Runs out after about {rounds[1]} pass{'' if rounds[1] == '1' else 'es'}" if rounds else label
                    expected.append((pool, cost, regained, label or ""))
                check(f"pass {i}", line.findall(html), expected)
                size = len(row["slots"])
                check("steps", f"Estimated cost per pass · {size} step{'s'*(size > 1)}</h3>" in html, True)
                counts["passes"] += 1


def app(binary, assets, start, counts):
    """The files that let a browser install the game, and the page with the news."""
    with fixture(ROOT_SAVE) as save, preserved(save):
        sibling(save, FIRST).write_bytes(start)
        with resume(binary, assets, save, NOW) as port, untouched(save):
            page = Page(ok(request(port, f"/c/{FIRST}/character")))
            check("manifest link", '<link rel="manifest" href="/manifest.json">' in page.html, True)
            check("news link", page.links.count(f"/c/{FIRST}/whats-new"), 1)
            status, headers, body = party.frame(port, "/manifest.json")
            manifest = json.loads(body)
            check("manifest", (status, headers.get_content_type()), (200, "application/json"))
            check("own address", (manifest["start_url"], manifest["display"]), ("/", "standalone"))
            for icon in manifest["icons"]:
                status, headers, body = party.frame(port, icon["src"])
                check("icon", (status, headers.get_content_type(), body[:8]), (200, icon["type"], b"\x89PNG\r\n\x1a\n"))
                size = "x".join(str(int.from_bytes(body[i:i+4], "big")) for i in (16, 20))
                check("icon size", size, icon["sizes"])
            page = scoped(request(port, f"/c/{FIRST}/whats-new"), FIRST, base_fields(start)[0])
            entries = page.html.split('<section class="panel content news">')[1].split("</section>")[0]
            check("news", entries.count("<h2>"), SEEN >> 24)
            counts["icons"] += len(manifest["icons"])


def run(binary, assets):
    plans, pages = reference("tutorial-plans"), reference("guide-pages")
    texts = [Text(*row) for row in pages["lessons"]]
    # Keep the original checks for unchanged copy and every menu destination.
    texts[0].banner = "Welcome! Let’s learn the basics."
    texts[3].banner = "Learn a talent. Spend talent points in Talents and attribute points on Character."
    texts[5].banner = "Spend your remaining attribute points on Character."
    texts[6].banner = "Choose “Spend 100 turns exploring”."
    texts[6].body = "You can choose the amount on later trips."
    texts[7].banner = "Clear an encounter site."
    texts[7].body = "Open Combat templates to change your actions."
    texts[8].banner = "Gather materials for two crafting orders."
    texts[9].body = "You can craft in any town. Open the World map to see the routes and their costs."
    texts[10].banner = "Make one crafting order. Try an Oak Plank or Copper Ingot."
    texts[10].body = "Any recipe counts. Make a separate order for the next step."
    texts[11].banner = "Make one more crafting order."
    texts[11].body = "Any recipe counts."
    ordinary = patrol.reference(ROOT / "game")
    sword = ordinary["sword"]
    games = {g["name"]: g for g in plans["games"]}
    pupils = [Pupil(g) for name, g in games.items() if name.startswith("pupil")]
    others = [Late(g, sword) for name, g in games.items() if not name.startswith("pupil")]
    counts, saves = Counter(), sha256()
    # Unlike in the other drivers nothing has been explained to this browser.
    BROWSER.clear()

    pupil = pupils[0]
    kept, explored = first_day(binary, assets, pupil, texts, counts)
    kept |= deeds(binary, assets, kept[EXPLORING+1], texts, counts)
    for raw in [step.raw for game in (*pupils, *others) for step in game.steps] + [kept[step] for step in sorted(kept)]:
        saves.update(raw)
    for game in pupils:
        replay(binary, assets, game.ready, game.steps[-1:], FIRST, counts)
    for game in others:
        replay(binary, assets, game.before, game.steps, FIRST, counts)
    interrupted(binary, assets, pupil.ready, pupil.steps[-1], explored, counts)
    by_hand(binary, assets, kept[EXPLORING+1], counts)
    setbacks(binary, assets, kept, counts)
    skips(binary, assets, kept, counts)
    finish(binary, assets, kept[DONE], texts, counts)
    undisturbed(binary, assets, ordinary["games"], sword, counts)
    together(binary, assets, pupil, explored, kept[DONE], texts, counts)
    field = advanced(kept[EXPLORING], SKIPPED)
    explained(binary, assets, advanced(kept[DONE], SKIPPED), field, counts)
    loot(binary, assets, advanced(kept[DONE], SKIPPED), counts)
    slowed(binary, assets, field, pages["slow"], counts)
    blocked(binary, assets, kept[EXPLORING], counts)
    damaged(binary, assets, kept, counts)
    rates(binary, assets, field, pages["skills"], counts)
    passes(binary, assets, field, pages["passes"], counts)
    app(binary, assets, field, counts)
    check("results of the guided fight", all(counts[key] >= 3 for key in ("wins", "defeats", "wounded", "escapes")), True)
    return dict(revision=PIN, counts=counts, saves_sha256=saves.hexdigest(),
                reference_sha256=sha256(canonical([plans, pages]).encode()).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: tutorial_restart.py BINARY ASSET_DIR")
    print(canonical(run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
