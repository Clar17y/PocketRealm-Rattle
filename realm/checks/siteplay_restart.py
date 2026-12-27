"""Site rooms by hand and with a template, over HTTP, with a restart after every round."""
from collections import Counter
from contextlib import contextmanager
from itertools import product
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from arrival_restart import Page, ROOT, sibling
from build_restart import split_outer
from compare import canonical, check, instance, request, server
from controlled import controlled
from event_restart import HOUR, header
from gear_compare import encode as legacy
from journey_restart import EXPLORE, OFFER, field
from lifecycle import NOW, error, fixture, frame, ok, preserved, refused_start
from site_restart import rooms
from world_restart import veteran

NAME = "Ash"
KEEP = 302_400_000
# Kills during the write of a round, and as many right after it.
KILLS = 8
# Two occupants of each site have left by then, and the character has rested.
LATER = NOW + 28_800_000
COUNTS = Counter()
ROUND = "/play/site-round"
START = "/play/site-start"
LOCKED = [("/play/travel", dict(destination=0)), ("/play/explore", dict(turns=100, tier=1)), ("/play/fight", dict(mob=0)),
          ("/play/gather", dict(node=0, turns=30)), ("/play/train", dict(mob=0, odd=1, even=1)),
          ("/play/train-creature", dict(mob=0, prefix=0)),
          ("/play/craft", dict(recipe=1, quantity=1)), ("/play/forge-reroll", dict(item=1, sacrifice=2)),
          ("/play/room", dict(site=99)), ("/play/world-room", dict(site=99)), (START, dict(map=0, site=99))]


class Player:
    """One character's pages and file. An empty name is the older solo game."""

    def __init__(self, binary, assets, save, name):
        self.game, self.save, self.home = (binary, assets), save, f"/c/{name}" if name else ""
        self.file = sibling(save, name) if name else save

    @contextmanager
    def serve(self, epoch=NOW):
        raw = self.file.read_bytes() if self.file.exists() else None
        COUNTS["starts"] += 1
        with server(*self.game, self.save.parent, epoch) as port:
            if raw is not None:
                check("reopened", self.file.read_bytes(), raw)
            self.port = port
            yield

    def get(self, path):
        with preserved(self.file):
            return Page(ok(request(self.port, self.home + path)))

    def form(self, page, action, site=None, **choice):
        """What a browser sends: hidden fields and the selected choices."""
        for path, fields in page.forms:
            sent = {a["name"]: a["value"] for a in fields
                    if a.get("type") == "hidden" or (a.get("type") == "radio" and "checked" in a)}
            if path == self.home + action and (site is None or sent["site"] == str(site)):
                return sent | choice
        raise AssertionError(f"no form for {action}")

    def automatic(self, page):
        return any(path in (self.home + "/play/room", self.home + "/play/world-room") for path, _ in page.forms)

    def post(self, action, form):
        return request(self.port, self.home + action, form)

    def refuse(self, action, form, status, code):
        with preserved(self.file):
            error(self.post(action, form), status, code)

    def turns(self):
        with preserved(self.file):
            return json.loads(ok(request(self.port, self.home + "/api/v1/turns")))["currentTurns"]


def create(player, gathers):
    ok(request(player.port, "/play/create", dict(name=NAME)))
    for _ in range(gathers):
        form = player.form(player.get("/"), "/play/gather", node=0, turns=30)
        ok(player.post("/play/gather", form))


def enter(player, site=3):
    form = player.form(player.get("/sites"), START, site)
    page = Page(ok(player.post(START, form)))
    check("first round", "<h1>Round 1</h1>" in page.html and player.automatic(page), True)
    player.refuse(START, form, 409, "STALE_FORM")


def lost(player, action, form):
    """The browser goes away. The round must count once all the same."""
    before = player.file.read_bytes()
    frame(player.port, player.home + action, form, abandon=True)
    deadline = monotonic() + 5
    while player.file.read_bytes() == before:
        if monotonic() >= deadline:
            raise TimeoutError("the round did not reach the file")
        sleep(.01)


def fight(player, target=0, epoch=NOW, live_room=True):
    """Every round in a new process. Returns the report and the round count."""
    rounds = 0
    while True:
        with player.serve(epoch):
            page = player.get("/site-fight")
            check("round shown", f"<h1>Round {rounds + 1}</h1>" in page.html, True)
            check("automatic offer", player.automatic(page), live_room and rounds == 0)
            form = player.form(page, ROUND, target=target)
            turns = player.turns()
            if rounds == 1:
                rev = {k: form[k] for k in form if k != "target"}
                for action, fields in LOCKED:
                    player.refuse(action, rev | fields, 400, "ENCOUNTER_SITE_LOCKED")
                player.refuse(ROUND, rev | dict(target=6), 400, "INVALID_FORM")
                player.refuse(ROUND, rev, 400, "INVALID_FORM")
                check("banner", "A site fight is in progress" in player.get("/").html, True)
            if rounds % 3 == 1:
                lost(player, ROUND, form)
            else:
                ok(player.post(ROUND, form))
            player.refuse(ROUND, form, 409, "STALE_FORM")
            rounds += 1
            page = player.get("/site-fight")
            if "No fight in progress" not in page.html:
                check("nothing charged yet", player.turns(), turns)
                continue
            report = player.get("/room-log").html
            spent = turns - player.turns()
        with player.serve(epoch):
            check("report after a restart", player.get("/room-log").html, report)
        check("rounds", f"Fought by hand · {rounds} round" in report, True)
        check("cost", f"Spent {spent} turns" in report and spent % 50 == 0 and spent > 0, True)
        check("listed rounds", report.count('<details class="hunt-round"'), rounds)
        check("room action snapshots", report.count("<p>After your action · "), rounds)
        check("room hit check", "% chance · sample " in report, True)
        COUNTS.update(fights=1, rounds=rounds)
        return report


def by_hand(binary, assets):
    """New characters differ only in how often they gathered before."""
    results = {}
    for gathers in range(4):
        with fixture(ROOT) as save:
            player = Player(binary, assets, save, NAME)
            with player.serve():
                create(player, gathers)
                enter(player)
            report = fight(player, target=gathers % 2)
            result = re.search(r"<h1>([^<]*)</h1>", report)[1]
            results[result] = results.get(result, 0) + 1
            with player.serve():
                sites = player.get("/sites").html
                check("site after " + result, "site-3" in sites, result.startswith("Defeated"))
                rev = re.search(r"Save (\d+)", sites)[1]
                player.refuse(ROUND, dict(player=NAME, rev=rev, target=0), 400, "NO_COMBAT_SESSION")
    # A beginner against a whole room of a real journey.
    with fixture(field(81)) as save:
        player = Player(binary, assets, save, "")
        with player.serve():
            ok(player.post(EXPLORE, OFFER))
            enter(player, 4)
        report = fight(player, target=2)
        result = re.search(r"<h1>([^<]*)</h1>", report)[1]
        results[result] = results.get(result, 0) + 1
        check("no reward", "No XP this attempt. No kills were saved. Only enemies still at the site" in report, True)
        with player.serve():
            sites = player.get("/sites").html
            check("escaped or sent home", 'id="site-4"' in sites, result.startswith("Defeated"))
            if result.startswith("Defeated"):
                check("everyone is back", re.search(r'id="site-4".*?(\d+) defeated', sites, re.S)[1], "0")
    check("both ends seen", len(results) >= 2 and "Site cleared" in results, True)
    return results


@contextmanager
def camp(binary, assets):
    """A character of an older version in Deep Forest, where its search finds four sites."""
    with fixture(legacy(veteran())) as save:
        player = Player(binary, assets, save, "")
        with player.serve():
            ok(player.post("/play/travel", dict(rev=37, destination=2)))
            ok(player.post("/play/explore", dict(rev=38, tier=1, turns=2500)))
        yield player


def abroad(binary, assets):
    with camp(binary, assets) as player:
        with player.serve():
            enter(player, 3)
        report = fight(player)
        # The same words and targets as the automatic fight in vault_restart.py.
        for phrase in ("<h1>Site cleared</h1>", "9 rounds", "Spent 150 turns", "+54 Melee XP", "+16 character XP"):
            check("abroad " + phrase, phrase in report, True)
        with player.serve():
            sites = player.get("/sites").html
            check("only this site is gone", ('id="site-3"' in sites, 'id="site-5"' in sites), (False, True))
            enter(player, 5)
            ok(player.post("/play/abandon-world", player.form(player.get("/site-fight"), "/play/abandon-world")))
            check("no fight abroad", "No fight in progress" in player.get("/site-fight").html, True)
            check("first report stays", player.get("/room-log").html.count("Site cleared"), 1)


def card(player, site):
    """Living and defeated occupants and automatic rooms, or nothing if the site is gone."""
    found = re.search(rf'id="site-{site}".*?</article>', player.get("/sites").html, re.S)
    return found and tuple(map(int, re.search(
        r"(\d+) active of \d+ · (\d+) defeated · \d+ expired · Rooms cleared automatically · (\d+) of 2<", found[0]).groups()))


def several_rooms(binary, assets):
    """Both rooms of a site by hand or automatically, in every mixture.

    Without a template and a fight by hand, automatic rooms stay in the older record.
    """
    for site, *order in product((8, 9), (True, False), (True, False)):
        with camp(binary, assets) as player:
            automatic = 0
            for room, manual in enumerate(order, 1):
                with player.serve(LATER):
                    living, down, _ = card(player, site)
                    if manual:
                        enter(player, site)
                    else:
                        form = player.form(player.get("/sites"), "/play/world-room", site)
                        ok(player.post("/play/world-room", form))
                        player.refuse("/play/world-room", form, 409, "STALE_FORM")
                        report = player.get("/room-log").html
                        automatic += 1
                if manual:
                    report = fight(player, epoch=LATER)
                foes = int(re.search(r"Spent (\d+) turns", report)[1]) // 50
                with player.serve(LATER):
                    check("report between the rooms", player.get("/room-log").html, report)
                    left = card(player, site)
                title = re.search(r"<h1>([^<]*)</h1>", report)[1]
                if room == 1:
                    wanted = "Room 1 cleared" if manual else "Room cleared", (living - foes, down + foes, automatic)
                else:
                    wanted = "Site cleared", None
                check(f"site {site} room {room}", (title, left), wanted)
            record = split_outer(player.file.read_bytes(), 35)[1].split(b" PR", 1)[0].split()
            check("new record", record[0] == b"PR35", any(order))
            if any(order):
                # The record ends with the report: its time, short, enemies, complete, automatic rooms.
                check("only automatic rooms improve the chest", record[-11:-9], [b"1", str(automatic).encode()])


def layout(fields):
    """A name for each number of the record, in the order of site_log.rt."""
    names = ["tag", "recipes", "sites"]

    def newest():
        return int(fields[len(names) - 1])

    def add(part, words):
        names.extend(f"{part} {word}" for word in words.split())

    def entry(part):
        add(part, "at id zone family room total " + "stat "*6 + "worn "*12 + "form "*3
            + "mask level hp stamina mana seed " + "potion "*14 + "enemies")
        for _ in range(newest()):
            add(part, "position mob role prefix")
        add(part, "events")
        for _ in range(newest()):
            add(part, "event target")
        add(part, "manual")
        rounds = 0
        if newest():
            add(part, "rounds")
            rounds = newest()
        add(part, "steps")
        for _ in range(newest()):
            add(part, "action condition resource threshold effect then")
        add(part, "step target "*rounds)

    for _ in range(newest()):
        add("site", "map id killed decayed cleared manual")
    names.append("parts")
    check("a fight and a report", newest(), 3)
    add("open", "touched")
    entry("open")
    entry("last")
    add("end", "at short enemies complete bonus elites minis known paid paid paid gold evasion limit")
    return names


# Nothing else in the save contradicts these. A change describes another fight that was possible.
POSSIBLE = {f"open {n}" for n in ("mask", "hp", "stamina", "mana", "seed", "potion", "action", "target")} \
    | {f"last {n}" for n in ("at", "mask", "hp", "stamina", "mana", "potion", "target")} \
    | {"end paid", "end gold", "end limit"}


def damaged(binary, assets):
    """The second room of a site is being fought. One number of the record changes at a time."""
    counts = Counter()
    with camp(binary, assets) as player:
        with player.serve(LATER):
            enter(player, 9)
        fight(player, epoch=LATER)
        with player.serve(LATER):
            enter(player, 9)
            for _ in range(2):
                ok(player.post(ROUND, player.form(player.get("/site-fight"), ROUND, target=3)))
        newer, inner = split_outer(player.file.read_bytes(), 35)
        record, older = inner.split(b" PR", 1)
        fields = record.decode().split(" ")
        names = layout(fields)
        check("every number has a name", len(names), len(fields))

        def write(words):
            player.file.write_bytes(newer + " ".join(words).encode() + b" PR" + older)

        def refused(reason="INVALID_SAVE"):
            refused_start(binary, assets, player.file, LATER, reason)
            counts["refused"] += 1

        for i, (name, old) in enumerate(zip(names, fields)):
            write(fields[:i])
            refused()
            for new in ("", "0" + old, "-1", "4294967296"):
                write([*fields[:i], new, *fields[i + 1:]])
                refused()
            if not old.isdigit():
                continue
            for new in {int(old) + 1, max(int(old) - 1, 0)} - {int(old)}:
                write([*fields[:i], str(new), *fields[i + 1:]])
                if name.split()[-1] in ("at", "touched") and new > LATER:
                    refused("CLOCK_RANGE")
                    continue
                opened = False
                try:
                    with player.serve(LATER):
                        opened = True
                        for path in ("/", "/sites", "/room-log"):
                            player.get(path)
                        page = player.get("/site-fight")
                        ok(player.post(ROUND, player.form(page, ROUND)))
                except AssertionError as problem:
                    # Only the first start may refuse the file.
                    if opened or "game exited" not in str(problem):
                        raise
                    refused()
                    continue
                with player.serve(LATER):
                    pass
                check(f"{name} {old} to {new}", name in POSSIBLE, True)
                counts["possible"] += 1
    return counts


def under_events(binary, assets):
    """World events count from the start of a fight to its end, whatever happens in between."""
    # Fortified beasts, then a frenzy, both for five more hours.
    record = header([NOW, 7, 2, 8, 1, 0, NOW - HOUR, 6, 1, 0, NOW - HOUR])
    seen = {}

    def foes(page):
        return re.search(r"<fieldset.*?</fieldset>", page.html, re.S)[0]

    with fixture(ROOT) as save:
        player = Player(binary, assets, save, NAME)
        with player.serve():
            create(player, 1)
        calm = player.file.read_bytes()
        for events in (b"", record):
            player.file.write_bytes(events + calm)
            with player.serve():
                enter(player)
                page = player.get("/site-fight")
                check("named", ("+30% HP" in page.html, "+25% DMG" in page.html), (bool(events),)*2)
                seen[events] = int(re.search(r"\d+ / (\d+) HP</b><progress", foes(page))[1])
                if events:
                    continue
                # Events that begin now belong to the next fight.
                before, page = foes(page), player.get("/events")
                ok(player.post("/play/events-start", player.form(page, "/play/events-start")))
                check("same enemies", foes(player.get("/site-fight")), before)
        check("more health", seen[record], int(1.3 * seen[b""]))

        begun = player.file.read_bytes()
        marks = b" 2 6 0 8 0 1 "
        check("events of the fight", begun.count(marks), 1)
        for wrong in ("1 6 0 8 0", "3 6 0 8 0", "4 6 0 8 0", "2 6 1 8 0", "2 6 0 8 1", "2 8 0 8 0", "2 4 0 8 0", "2 12 18 8 0", "2 58 0 8 0",
                      "2 6 0 68 0", "02 6 0 8 0", "2 6 0 8 -1", "2 6 0 8"):
            player.file.write_bytes(begun.replace(marks, f" {wrong} 1 ".encode()))
            with player.serve(), preserved(player.file):
                error(request(player.port, player.home + "/site-fight"), 503, "CHARACTER_UNAVAILABLE")
        player.file.write_bytes(begun)

        late = NOW + 7 * HOUR
        with player.serve(late):
            check("over", "Fortified Beasts" in player.get("/events").html, False)
            check("not in the fight", f"/ {seen[record]} HP" in foes(player.get("/site-fight")), True)
        # The last mouse left after four hours. Only the manual snapshot remains.
        report = fight(player, epoch=late, live_room=False)
        for event in ("Fortified Beasts (+30%)", "Frenzy (+25%)"):
            check(event, f"World event at the time: {event}" in report, True)


def templates(binary, assets):
    with fixture(ROOT) as save:
        player = Player(binary, assets, save, NAME)
        with player.serve():
            create(player, 1)
            for name, action in (("Heavy", 1), ("Careful", 3)):
                page = player.get("/templates")
                rev = dict(player=NAME, rev=re.search(r"Save (\d+)", page.html)[1])
                ok(player.post("/play/template-new", rev | dict(name=name, normal=action, condition=0, resource=1,
                                                               threshold=50, effect="", then=50)))
            enter(player)
            before = player.file.read_bytes()
        with player.serve():
            page = player.get("/site-fight")
            chosen = re.search(r"Active template · (\w+)", page.html)[1]
            ok(player.post(ROUND, player.form(page, ROUND)))
            page = player.get("/site-fight")
            other = [m for m in re.findall(r'<option value="(\d+)">', page.html)]
            check("one other template", len(other), 1)
            ok(player.post("/play/site-template", player.form(page, "/play/site-template", template=other[0])))
            page = player.get("/site-fight")
            check("switched", re.search(r"Active template · (\w+)", page.html)[1] != chosen, True)
            check("same fight", "<h1>Round 2</h1>" in page.html, True)
        # The same start fought at once, with the first template.
        player.file.write_bytes(before)
        with player.serve():
            form = player.form(player.get("/site-fight"), "/play/room")
            turns = player.turns()
            report = Page(ok(player.post("/play/room", form))).html
            check("automatic report", "Automatic battle" in report and "Fought by hand" not in report, True)
            check("automatic price", (turns - player.turns()) % 50, 0)
            check("fight closed", "No fight in progress" in player.get("/site-fight").html, True)
            player.refuse(ROUND, dict(player=NAME, rev=int(form["rev"]) + 1, target=0), 400, "NO_COMBAT_SESSION")
            report = player.get("/room-log").html
        with player.serve():
            check("automatic replay", player.get("/room-log").html, report)


def leaving(binary, assets):
    with fixture(ROOT) as save:
        player = Player(binary, assets, save, NAME)
        with player.serve():
            create(player, 0)
            enter(player)
            ok(player.post(ROUND, player.form(player.get("/site-fight"), ROUND)))
            turns = player.turns()
        started = player.file.read_bytes()
        with player.serve(NOW + KEEP):
            check("kept for 84 hours", "<h1>Round 2</h1>" in player.get("/site-fight").html, True)
        with player.serve(NOW + KEEP + 1):
            page = player.get("/site-fight")
            check("gone after 84 hours", "No fight in progress" in page.html, True)
            check("free again", "A site fight is in progress" in player.get("/").html, False)
        with player.serve():
            check("reading wrote nothing", player.file.read_bytes(), started)
            page = player.get("/site-fight")
            ok(player.post("/play/abandon", player.form(page, "/play/abandon")))
            check("no charge", player.turns(), turns)
            check("no fight", "No fight in progress" in player.get("/site-fight").html, True)
            check("no site", "site-3" in player.get("/sites").html, False)
        with player.serve():
            check("free to travel", "A site fight is in progress" in player.get("/map").html, False)


def killed(binary, assets):
    """The process dies while it writes a round and right after it. The next start goes on from the folder as it was left."""
    counts, copies = Counter(), lambda: list(save.parent.glob(".*.tmp.*"))
    with fixture(ROOT) as save:
        player = Player(binary, assets, save, NAME)
        with player.serve():
            create(player, 0)
            enter(player)
            form = player.form(player.get("/site-fight"), ROUND)
        before = player.file.read_bytes()
        with player.serve():
            ok(player.post(ROUND, form))
        after = player.file.read_bytes()
        def trial(command, hand=None, wrote=0):
            player.file.write_bytes(before)
            with instance(command, assets, save.parent, NOW) as (port, process):
                if hand:
                    with hand.replacing(process, wrote):
                        frame(port, player.home + ROUND, form, abandon=True)
                else:
                    frame(port, player.home + ROUND, form, abandon=True)
                    deadline = monotonic() + 5
                    while not copies() and player.file.read_bytes() == before:
                        check("a write to interrupt", monotonic() < deadline, True)
                    process.kill()
                    process.wait()
            now, left = player.file.read_bytes(), copies()
            check("old or new", now in (before, after), True)
            end = "saved" if now == after else "unfinished" if left else "not begun"
            check("copies left by the kill", len(left), int(end == "unfinished"))
            if hand:
                check("interrupted at replacement", end, "saved" if wrote else "unfinished")
            # Nobody reads the unfinished copy that a dead process can leave. The lost round can be played once more.
            # These starts are not counted, because their number depends on the machine.
            with server(binary, assets, save.parent, NOW) as player.port:
                page = ok(request(player.port, player.home + "/site-fight"))
                check("next round", f"<h1>Round {1 + (now == after)}</h1>" in page, True)
                if now == before:
                    ok(player.post(ROUND, form))
            check("the same round", player.file.read_bytes(), after)
            counts[end] += 1
            check("restart removed the unfinished file", len(copies()), 0)

        # Race the write first. Catch any missing outcomes at the rename itself.
        for _ in range(KILLS):
            trial(binary)
        with controlled(binary) as (command, hand):
            hand.clock(NOW)
            for wrote, end in enumerate(("unfinished", "saved")):
                for _ in range(KILLS - counts[end]):
                    trial(command, hand, wrote)
    print("killed", canonical(counts), file=sys.stderr)
    met = [end for end in ("unfinished", "saved") if counts[end] >= KILLS]
    check("killed during the write and after it", met, ["unfinished", "saved"])
    return met


def older(binary, assets):
    """A save from before this record, with one of its two rooms cleared."""
    one = rooms(binary, assets)
    check("older format", one.startswith(b"PR6 "), True)
    with fixture(one) as save:
        player = Player(binary, assets, save, "")
        with player.serve():
            for path in ("/", "/sites", "/room-log", "/site-fight"):
                player.get(path)
            check("opens unchanged", save.read_bytes(), one)
            check("older report", "Room cleared" in player.get("/room-log").html, True)
            page = player.get("/sites")
            form = player.form(page, START, 3)
            page = Page(ok(player.post(START, form)))
            ok(player.post(ROUND, player.form(page, ROUND)))
        newer, middle = split_outer(save.read_bytes(), 35)
        check("record", middle.startswith(b"PR35 0 0 "), True)
        for old, new in ((b" 0 0 1 ", b" 0 0 2 "), (b"PR35 0 0", b"PR35 1 0"), (b"PR35 ", b"PR35 PR35 ")):
            with TemporaryDirectory() as directory:
                copy = Path(directory).resolve() / "realm.save"
                copy.write_bytes(newer + middle.replace(old, new, 1))
                refused_start(binary, assets, copy, NOW, "INVALID_SAVE")
        with player.serve():
            for _ in range(200):
                page = player.get("/site-fight")
                if "No fight in progress" in page.html:
                    break
                ok(player.post(ROUND, player.form(page, ROUND)))
            report = player.get("/room-log").html
            check("second room", "<h1>Site cleared</h1>" in report and "Room 2 of 2" in report, True)
            check("site gone", 'id="site-3"' in player.get("/sites").html, False)
        words = split_outer(save.read_bytes(), 35)[1].split()
        check("still the older part", b"PR6" in words and words[0] == b"PR35", True)
        with player.serve():
            check("report", player.get("/room-log").html, report)


def run(binary, assets):
    results = by_hand(binary, assets)
    abroad(binary, assets)
    several_rooms(binary, assets)
    under_events(binary, assets)
    templates(binary, assets)
    leaving(binary, assets)
    kills = killed(binary, assets)
    older(binary, assets)
    numbers = damaged(binary, assets)
    return dict(ends=results, killed=kills, damaged=numbers, **COUNTS, passed=[
        "round_restarts", "lost_responses", "stale_forms", "locks", "wider_map", "several_rooms", "world_events", "templates",
        "automatic", "expiry", "abandon", "older_save", "damage"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: siteplay_restart.py BINARY ASSETS")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
