"""Read the Bestiary in private Linux games. Run with python3 -B.

Use BINARY ASSETS [--game PATH]. All games are synthetic, in private
directories and on fixed clocks. bestiary-world.mjs runs the pinned route and
the pinned screen, and every served page is compared with what they show. One
story supplies victories in every zone. In the others the characters fight for
themselves. Never print responses, sessions or save bytes.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
from random import Random
import re
from struct import pack
import subprocess
import sys

from artisan_restart import PIN
from compare import ROOT, canonical, check, request
import arrival_restart as named
from boss_restart import clock, root
from boss_saves import (COOLDOWN, EXPLORED, LAST_LEG, LEG, Save, blank, encode, fought as boss_fight, hunter,
                        member_file, remembered, section)
import friend_restart as party
import season_restart as season
from friend_restart import NOW, expect, guard, require
from lifecycle import fixture
from lore_read import SILENT
from upgrade import resume, server
from world_compare import TRACKS, prefix

GROUP, SHARED = "realm.save", "encounters.save"
LIST, BOSSES, PREFIXES = "/bestiary", "/bestiary/bosses", "/bestiary/prefixes"
HUNT, FIGHT, EXPLORE, TRACK = "/hunt", "/play/fight", "/play/explore", "/play/achievement-start"
NAMES = ("Alder", "Briar", "Cedar", "Dahlia", "Elder", "Fern", "Gorse", "Hazel")
CREATURES, EXPEDITION, WOLF, SPIRIT = 107, 32, 14, 26
VARIANTS = range(1, 11)
ALL = sum(1 << k for k in VARIANTS)
# Both sides of every limit, and the most that one form can hold.
MOST = 2**32 - 1
COUNTS = (*[0]*6, 1, 2, 3, 4, 5, 9, 10, 11, 24, 25, 26, MOST)
# Where the first save version keeps the seed, the creatures of Forest Edge and what was found there.
SEED, FOREST, ROW, PROGRESS = 20, 72, 15, 249
# Strong enough for every creature of the Deep Forest.
VETERAN = dict(level=99, stats=(20, 60, 20, 0, 0, 0), turns=50_000)
GRADES = ("Common", "Uncommon", "Rare", "Epic", "Legendary")
# The roster uses the Mana Potion picture for the missing Focused Mana Potion sprite.
PICTURES = {"forest_rat": "rat", "forest_spider": "spider", "forest_wolf": "wolf",
            "goblin_chieftain": "goblin_chieftan", "focused_mana_potion": "mana_potion"}


class Original:
    """The pinned original, answering one question at a time."""
    def __init__(self, game):
        script = Path(__file__).with_name("bestiary-world.mjs")
        self.proc = subprocess.Popen(["node", script, "--game", game], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        about = self.ask("about")
        check("original revision", about["revision"], PIN)
        self.source, self.creatures = about["source_sha256"], about["creatures"]
        self.full = {int(zone): turns for zone, turns in about["explore"].items()}
        self.forms = ["Normal", *(key.capitalize() for key in about["prefixes"])]

    def ask(self, what, **question):
        self.proc.stdin.write(json.dumps(dict(ask=what, **question)) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())


class Knowledge:
    """What one character knows: marks and victories by form for each creature."""
    def __init__(self, turns=None, survived=(0, 0), lore=True):
        self.lore = lore
        self.rows = {mob: [0, [0]*11] for mob in range(CREATURES)}
        self.turns, self.survived = turns or {}, survived

    def kills(self, mob):
        return sum(self.rows[mob][1])

    def add(self, mob, form, kills=0):
        self.rows[mob][0] |= 1 << form
        self.rows[mob][1][form] += kills

    def ask(self, source):
        """The same as rows of the original, which has none for the plain form."""
        return source.ask("show", lore=self.lore, kills={mob: self.kills(mob) for mob in self.rows},
                          marks=[[mob, k, kills[k]] for mob, (met, kills) in self.rows.items() for k in VARIANTS if met >> k & 1],
                          turns=self.turns, survived={WOLF: self.survived[0], SPIRIT: self.survived[1]})


def flat(html):
    """One line for each block, without tags and without separators inside numbers."""
    html = re.sub(r"<br>|</?(?:div|p|h\d|ul|li|article|section|nav|a)\b[^>]*>", "\n", html)
    lines = unescape(re.sub(r"<[^>]*>", " ", html)).split("\n")
    lines = [re.sub(r"(?<=\d),(?=\d{3})", "", " ".join(line.split())) for line in lines]
    return [line for line in lines if line]


def pictures(html):
    return re.findall(r'<img[^>]* src="/(\w+)\.webp"', html)


def listed(html, answer, report):
    """The heading, every tile in its order and the way to each open one."""
    heading = re.search(r'aria-current="page">(Monsters \d+/\d+)</a>', html)[1]
    require(heading == answer["heading"], "heading")
    body = html.split('<div class="beasts">', 1)[1].split("</section>", 1)[0]
    tiles = re.findall(r'<(a|div) class="panel( unknown)?"(?: href="([^"]*)")?>(.*?)</\1>', body)
    wild = [t for t in answer["tiles"] if t["id"] is not None]
    # One sentence stands for the tiles that can never open.
    rest = [t["text"] for t in answer["tiles"] if t["id"] is None]
    require(rest == ["???"]*EXPEDITION and f"<p>{EXPEDITION} more creatures live only on guild expeditions." in body, "expeditions")
    require(len(tiles) == len(wild) == CREATURES, "number of tiles")
    for (tag, unknown, link, inner), t in zip(tiles, wild):
        require(" ".join(flat(inner)) == t["text"], "text of a tile")
        require(bool(unknown) == (t["picture"] is None) and (tag == "a") == bool(t["picture"]), "state of a tile")
        if t["picture"]:
            require(link.endswith(f"/bestiary/{t['id']}"), "way to a creature")
            require(pictures(inner) == [PICTURES.get(t["picture"], t["picture"])], "picture of a creature")
        else:
            require(not pictures(inner) and "href" not in inner, "nothing about an unbeaten creature")
        report["tiles"][("beaten" if t["picture"] else "locked" if "Locked" in t["text"] else "unknown")] += 1


def expected(page):
    """The lines of the original's window as this port shows them."""
    name, level, defeated, tier, *lines = page["lines"]
    out = [name, "Zone " + level.lower(), defeated.replace(" 1 times", " 1 time"), tier]
    goods = iter(page["drops"])
    at = lines.index("Known Drops") if "Known Drops" in lines else None
    if at is None:
        at = lines.index("Found In") + 2
        lines[at:at] = ["Known Drops", "??? (Defeat 3+ times)"]
    else:
        for i, d in enumerate(goods):
            row = at + 1 + 2*i
            require(lines[row:row+2] == [d["name"], f"{d['percent']}% drop rate"], "drop of the original")
            units = d["low"] if d["low"] == d["high"] else f"{d['low']}–{d['high']}"
            lines[row:row+2] = [f"{d['name']} × {units}", f"{d['percent']}% drop rate · {GRADES[d['rarity']-1]}"]
    for i, line in enumerate(lines):
        if line.startswith("Boss Rotation"):
            lines[i+1:i+1] = ["Survive rounds against the", "world boss", "to reveal its moves."]
            break
    at = lines.index("Prefix Variants") + 1
    return out + lines[:at] + page["variants"] + lines[at:]


def opened(html, page):
    """One creature: its lines, pictures, frames and the move that stands out."""
    body = html.split('<article class="panel content beast">', 1)[1].split("</article>", 1)[0]
    actual, wanted = flat(body), expected(page)
    if actual != wanted:
        first = next((i for i, (a, b) in enumerate(zip(actual, wanted)) if a != b), min(len(actual), len(wanted)))
        raise AssertionError(f"creature {wanted[0]}, line {first}, lengths {len(actual)} vs {len(wanted)}")
    names = [page["picture"], *(d["picture"] for d in page["drops"])]
    require(pictures(body) == [PICTURES.get(n, n) for n in names], "pictures")
    frames = re.findall(r'<img class="honor (\w+)"', body)
    require(frames == [GRADES[d["rarity"]-1].lower() for d in page["drops"]], "frames")
    require(re.findall(r'<span class="wear-alert">(.*?)</span>', body) == page["warned"], "telegraphed move")


def explained(html, variants):
    body = html.split('<div class="pieces">', 1)[1].split("</section>", 1)[0]
    cards = re.findall(r"<article[^>]*>(.*?)</article>", body)
    require([flat(re.sub(r"</?span[^>]*>", " ", card)) for card in cards] == variants, "variants")
    require(("LOOT would raise" in body) == any("LOOT" in line for lines in variants for line in lines), "note about loot")


def compare(read, knowledge, source, report, mobs=range(CREATURES)):
    """The list, the variants and these creatures against the original. `read` returns a status and a page."""
    def ok(path):
        status, html = read(path)
        require(status == 200, "page")
        report["pages"] += 1
        return html
    answer = knowledge.ask(source)
    listed(ok(LIST), answer, report)
    explained(ok(PREFIXES), answer["variants"])
    require(f">{answer['heading']}</a>" in ok(BOSSES), "the same heading on every tab")
    # An unbeaten creature and a number that no creature has give the same answer.
    nothing = read(f"{LIST}/{CREATURES}")
    require(nothing[0] == 404, "no such creature")
    for mob in mobs:
        page = answer["pages"].get(str(mob))
        if page:
            opened(ok(f"{LIST}/{mob}"), page)
        else:
            require(read(f"{LIST}/{mob}") == nothing, "an unbeaten creature is unknown")
        report["opened" if page else "hidden"] += 1


def fought(html, source, mob):
    """What the page of a hunt says: the variant and whether the creature was beaten."""
    result, name, form = re.search(r"<h1>(Victory|Defeat|Draw)</h1>\s*<h2>([^<]+).*?</h2><p>(\w+) · Level", html, re.S).groups()
    require(name.strip() == source.creatures[mob][0], "opponent")
    return source.forms.index(form), result == "Victory"


def scholar(name, knowledge, *, revision=1_000_000_000, seed=1, **build):
    """A character with this knowledge who knows every zone and stands in the Deep Forest."""
    save = hunter(name, 2, **build)
    save.base[0], save.base[SEED] = revision, seed
    for mob in range(11):
        met, kills = knowledge.rows[mob]
        at = FOREST + ROW*mob + 3
        save.base[at:at+12] = [met, *kills]
    entries = [(mob, 0, 0, 0, met, *kills) for mob, (met, kills) in knowledge.rows.items() if mob > 10 and met]
    if not knowledge.lore:
        save.parts["PR36"] = section(SILENT)
    turns = knowledge.turns
    save.parts["PR9"] = section(prefix(2, 1, 0, 2047, progress=[turns.get(zone, 0) for zone in TRACKS], entries=entries))
    # The last journey through Forest Edge was quiet. Both ways out were already known.
    before = turns[1] - LEG
    tier = 1 + sum(before >= EXPLORED*part//4 for part in (1, 2, 3))
    save.base[PROGRESS] = turns[1]
    save.base[-len(LAST_LEG):] = [*LAST_LEG[:3], tier, before, 3, *LAST_LEG[6:-9], 0]
    return save


class Player:
    """A character alone, and what its player has learned from the fights it was shown."""
    def __init__(self, app, source, report, name, knowledge, **build):
        self.app, self.source, self.report, self.name, self.knowledge = app, source, report, name, knowledge
        save = scholar(name, knowledge, **build)
        self.rev, self.files = save.base[0], {GROUP: named.ROOT, f"character-{name}.save": save.encode()}

    @contextmanager
    def folder(self):
        with root(self.files) as self.save:
            yield
            self.files = {path.name: path.read_bytes() for path in self.save.parent.glob("*.save")}

    @contextmanager
    def playing(self):
        with resume(*self.app, self.save, NOW) as self.port:
            yield
        self.report["starts"] += 1

    def read(self, path):
        reply = request(self.port, f"/c/{self.name}{path}")
        if reply[0] == 200:
            named.scoped(reply, self.name, self.rev)
        return reply[0], reply[1].decode()

    def act(self, path, **form):
        # Starting achievement tracking has only the two hidden fields.
        body = dict(player=self.name, rev=self.rev, **form)
        reply = request(self.port, f"/c/{self.name}{path}", body)
        html = named.scoped(reply, self.name, self.rev + 1).html
        self.rev += 1
        return html

    def look(self, *mobs):
        """Reading shows what was learned and leaves every file as it is."""
        with guard(self.save):
            compare(self.read, self.knowledge, self.source, self.report, mobs or range(CREATURES))
            # A knockout takes the hunter back to town, where there are no opponents.
            saved = Save(self.save.with_name(f"character-{self.name}.save").read_bytes())
            location = saved.parts["PR9"][0]
            require(location in (0, 2), "home or the Deep Forest")
            here = [mob for mob, (_, zone) in enumerate(self.source.creatures) if zone == location and self.knowledge.kills(mob)]
            links = re.findall(r'/bestiary/(\d+)">Bestiary entry', self.read(HUNT)[1])
            require(list(map(int, links)) == here, "ways from the Hunt page")

    def hunt(self, mob):
        form, won = fought(self.act(FIGHT, mob=mob), self.source, mob)
        self.knowledge.add(mob, form, won)
        self.report["won" if won else "lost"] += 1
        return form, won

    def explore(self):
        """Every ambush of one journey through the Deep Forest: creature, variant and whether it was beaten."""
        names = {name: mob for mob, (name, zone) in enumerate(self.source.creatures) if zone == 2}
        html = self.act(EXPLORE, turns=LEG, tier=1)
        found = re.findall(r"<h3>Ambush</h3><p>([^<·]+) · (\w+)(?: · Elite)?<br>(\w+)", html)
        return [(names[unescape(name)], self.source.forms.index(form), result == "Victory") for name, form, result in found]


def beginner(app, source, report):
    """A new game. Nothing is known and every higher tier is closed."""
    with fixture() as save:
        with server(*app, save.parent, NOW) as port:
            def read(path):
                status, body = request(port, path)
                return status, body.decode()
            with guard(save):
                compare(read, Knowledge(), source, report)
                require(request(port, LIST, dict(rev=0))[0] == 404, "nothing to send")
        report["starts"] += 1
        return {save.name: save.read_bytes()}


def hunting(app, source, report):
    """A veteran beats the same creature again and again, first without and then with tracked achievements."""
    knowledge = Knowledge({1: source.full[1], 2: source.full[2]})
    player, prey = Player(app, source, report, NAMES[0], knowledge, **VETERAN), 11
    with player.folder():
        with player.playing():
            player.look(prey, WOLF)
            for _ in range(12):
                player.hunt(prey)
                player.look(prey)
            player.hunt(WOLF)
            player.look()
        with player.playing():
            player.look()
            player.act(TRACK)
            player.look()
            while knowledge.kills(prey) <= 25:
                player.hunt(prey)
                player.look(prey)
        with player.playing():
            player.look()
    return player.files


def lost(app, source, report):
    """A beginner falls to a variant. The hunt notes it, but only a victory opens the page."""
    # The first draw is 109.38 out of 156, in the Weak variant's [100, 115) band.
    seed = 1200
    files = {}
    for tracked in (False, True):
        for won in (0, 1):
            knowledge = Knowledge({1: source.full[1], 2: source.full[2]})
            if won:
                knowledge.add(WOLF, 0, won)
            player = Player(app, source, report, NAMES[1 + won + 2*tracked], knowledge, seed=seed)
            with player.folder():
                with player.playing():
                    if tracked:
                        player.act(TRACK)
                    form, beaten = player.hunt(WOLF)
                    require(form and not beaten, "a variant wins")
                    player.look()
                with player.playing():
                    player.look(WOLF)
            files |= player.files
    return files


def ambushed(app, source, report):
    """An ambush is lost to a variant. The original notes nothing. Without tracked achievements the port cannot tell."""
    def journey(seed, tracked):
        knowledge = Knowledge({1: source.full[1], 2: 0})
        for mob, (_, zone) in enumerate(source.creatures):
            if zone == 2:
                knowledge.add(mob, 0, 1)
        player = Player(app, source, report, NAMES[5 + tracked], knowledge, seed=seed, turns=LEG)
        with player.folder():
            with player.playing():
                if tracked:
                    player.act(TRACK)
                events = player.explore()
                for mob, form, won in events:
                    if won or not tracked:
                        knowledge.add(mob, form, won)
                    report["ambushes"] += 1
                surprise = [(mob, form) for mob, form, won in events if form and not won and not knowledge.rows[mob][1][form]]
                player.look()
            if surprise:
                with player.playing():
                    player.look()
        return player, events, surprise
    for seed in range(1, 1000):
        old, events, surprise = journey(seed, False)
        if surprise:
            break
    require(surprise, "a lost ambush against a variant")
    new, same, _ = journey(seed, True)
    require(events == same, "the same journey")
    for mob, form in surprise:
        require(old.knowledge.rows[mob][0] >> form & 1 and not new.knowledge.rows[mob][0] >> form & 1, "two answers")
    return old.files | new.files


def library(random, full):
    """Victories, meetings and lost fights in every zone, with explored turns around each tier."""
    def edge(zone):
        return min(full[zone], max(LEG if zone == 1 else 0, full[zone]*random.randint(0, 4)//4 + random.choice((-1, 0, 1))))
    k = Knowledge({zone: edge(zone) for zone in full}, tuple(random.choice((0, 1, 2, 3, 4, 7)) for _ in range(2)))
    for mob in range(CREATURES):
        left = random.choice(COUNTS)
        met = random.choice((0, ALL, random.getrandbits(10) << 1))
        for form in VARIANTS:
            if met >> form & 1:
                won = left if left == MOST else random.choice((0, 0, min(1, left), left//2))
                k.add(mob, form, won)
                left = left if left == MOST else left - won
        if left:
            k.add(mob, 0, left)
    return k


def group(names, knowledge, **build):
    """The characters of a group whose members know this, and all its files."""
    saves = [scholar(name, k, **build) for name, k in zip(names, knowledge)]
    # A shared file without a fight can have no surviving rounds. Build both
    # histories from the participants so PR28 and the standings agree.
    fights = []
    for boss, zone in enumerate((2, 4)):
        counts = [k.survived[boss] for k in knowledge]
        rounds = []
        for turn in range(1, max(counts) + 1):
            hits = {i: 1 for i, n in enumerate(counts, 1) if n >= turn}
            rounds.append((max(counts) - turn, hits))
        if rounds:
            fights.append(boss_fight(len(fights) + 1, zone, NOW + boss * COOLDOWN, rounds))
    record = remembered(saves, fights) if fights else blank(names)
    require([row[1:3] for row in record["standings"]] == [list(k.survived) for k in knowledge], "survived rounds")
    files = {GROUP: party.world(names=names), SHARED: encode(record)}
    files.update({member_file(i): save.encode() for i, save in enumerate(saves, 1)})
    return saves, files, record["updated"]


def shelves(app, source, report):
    """Eight members of a group know very different things. One of them hunts."""
    random = Random(49)
    knowledge = [library(random, source.full) for _ in NAMES]
    knowledge[-1].lore = False
    saves, files, at = group(NAMES, knowledge, **VETERAN)

    def visit(live, i, mobs=range(CREATURES)):
        client = live.login(NAMES[i], saves[i].base[0])

        def read(path):
            reply = client.request(path)
            if reply[0] == 200:
                client.page(reply)
            return reply[0], reply[2].decode()
        compare(read, knowledge[i], source, report, mobs)
        for path in (LIST, BOSSES, PREFIXES, f"{LIST}/{WOLF}"):
            expect(client.request(path, client.fields(client.rev)), 404, "NOT_FOUND")
        return client, read

    with root(files) as save, clock(at):
        with guard(save), party.server(app, save, ("party",), NAMES) as live:
            for i in range(len(NAMES)):
                visit(live, i)
        with party.server(app, save, ("party",), NAMES) as live:
            client, read = visit(live, 0)
            before = party.snapshot(save)
            prey = next(mob for mob in range(11, 23) if 0 < knowledge[0].kills(mob) < 1000)
            html = expect(client.request(FIGHT, client.fields(client.rev, mob=prey)), 200).decode()
            form, won = fought(html, source, prey)
            require(won, "a veteran wins")
            knowledge[0].add(prey, form, won)
            report["won"] += 1
            client.rev += 1
            after = party.snapshot(save)
            path = save.with_name(member_file(1))
            require(before.pop(path) != after.pop(path) and before == after, "only the file of the hunter")
            with guard(save):
                compare(read, knowledge[0], source, report, (prey,))
                visit(live, 1, (prey,))
        with guard(save), party.server(app, save, ("party",), NAMES) as live:
            saves[0].base[0] += 1
            visit(live, 0)
        report["starts"] += 3
        return {path.name: path.read_bytes() for path in save.parent.glob("*.save") if path.name != "accounts.save"}


def seasonal(app, source, report):
    """The same member switches from a known creature to a fresh book and back."""
    state = season.Story(app).state
    book = Knowledge({1: source.full[1], 2: source.full[2]})
    book.add(WOLF, 7, 10)
    state[season.MEMBERS[0]] = scholar(season.A, book).encode()
    with season.root(state) as save, clock(NOW):
        for step in (("create", "Frost", "2023-11-14", "2023-12-14T18:00"), ("prepare", 1), ("activate", 1)):
            require(season.run(app, save, NOW, *step)[0] == 0, "start a season")
        with party.server(app, save, season.RESUME, known=season.NAMES) as live:
            seat = season.Seat(live, season.A)

            def read(path):
                status, _, body = seat.client.request(path)
                return status, body.decode()

            for knowledge in (book, Knowledge(), book):
                if knowledge is not book:
                    seat.turn("season-join", rev=1, name="Moss")
                elif seat.name != season.A:
                    seat.turn("season-switch", rev=1, season=0)
                with season.guard(save):
                    compare(read, knowledge, source, report, (WOLF,))
        report["starts"] += 1
        report["season_switches"] = 2
        return season.files(save)


def interrupted(app, source, report):
    """Race a repeated order with another member. Kill between two committed hunts."""
    names = NAMES[:2]
    books = [Knowledge({1: source.full[1], 2: source.full[2]}) for _ in names]
    saves, files, at = group(names, books, **VETERAN)
    rev, prey = saves[0].base[0], 11

    def commit(i, reply):
        form, won = fought(expect(reply, 200).decode(), source, prey)
        require(won, "a veteran wins")
        books[i].add(prey, form, 1)
        report["won"] += 1

    def verify(client, i):
        client.page(client.request(LIST))
        def read(path):
            status, _, body = client.request(path)
            return status, body.decode()
        compare(read, books[i], source, report, (prey, WOLF))

    with root(files) as save, clock(at):
        with party.server(app, save, ("party",), names) as live:
            clients = [live.login(name, rev) for name in names]
            barrier = Barrier(3, timeout=10)

            def fight(i):
                client = clients[i]
                barrier.wait()
                return client.request(FIGHT, client.fields(rev, mob=prey))

            with ThreadPoolExecutor(3) as pool:
                a, b, other = pool.map(fight, (0, 0, 1))
            winner, stale = sorted([a, b], key=lambda r: r[0])
            expect(stale, 409, "STALE_FORM")
            commit(0, winner)
            commit(1, other)
            with guard(save):
                for i, client in enumerate(clients):
                    client.rev += 1
                    verify(client, i)
            before = party.snapshot(save)
            live.proc.kill()
            live.proc.wait(timeout=5)
        with party.server(app, save, ("party",), names) as live:
            clients = [live.login(name, rev + 1) for name in names]
            with guard(save):
                for i, client in enumerate(clients):
                    expect(client.request(FIGHT, client.fields(rev, mob=prey)), 409, "STALE_FORM")
                    verify(client, i)
            require(before == party.snapshot(save), "a restart preserved both victories")
            client = clients[0]
            commit(0, client.request(FIGHT, client.fields(client.rev, mob=prey)))
            client.rev += 1
            with guard(save):
                verify(client, 0)
                verify(clients[1], 1)
        report.update(starts=2, stale=3, interrupted=1, concurrent_members=2)
        return {path.name: row[2] for path, row in party.saves(save).items()}


def run(app, game):
    source = Original(game)
    report = Counter()
    report["tiles"] = Counter()
    digest = sha256()
    for story in (beginner, hunting, lost, ambushed, shelves, seasonal, interrupted):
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
