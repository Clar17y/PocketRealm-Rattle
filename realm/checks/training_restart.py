"""Training against known creatures over HTTP, between real hunts, with a restart after every fight."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json
from pathlib import Path
import re
import sys
from time import sleep

from arrival_restart import Page, ROOT
import season_restart as season
from compare import canonical, check, instance, request
from controlled import controlled
from event_restart import HOUR
from lifecycle import NOW, fixture, frame, ok, preserved, refused_start
from site_restart import rooms
from siteplay_restart import NAME, Player, create, enter, lost

TRAIN = "/play/train-creature"
STAND_IN = dict(mob=0, odd=1, even=1)
MINUTE = 60_000
COUNTS, ENDS = Counter(), Counter()
TITLE = r'<div class="opponent">.*?<h1>([^<]*)</h1>'
# A name for each number of the record before its template, in the order of training.rt.
NAMES = ["tag", "at", "mob", "prefix", *["stat"]*6, *["worn"]*12, *["form"]*3, "mask", "level", "hp", "stamina", "mana",
         "seed", *["talents"]*4, "steps"]
# Nothing else in the save contradicts these. A change describes another fight that was possible.
POSSIBLE = {"at", "mask", "hp", "stamina", "mana", "seed", "talents", "action"}


def split(raw):
    """The words before the training record, those of the record and those behind it."""
    words = raw.decode().split(" ")
    if "PR55" not in words:
        return [], [], words
    start = words.index("PR55")
    end = start + len(NAMES) + 6*int(words[start + len(NAMES) - 1])
    return words[:start], words[start:end], words[end:]


def only_the_report(before, after, epoch):
    """Check the fight time and the exact bookkeeping that accompanies the report."""
    outer, record, rest = split(after)
    older, _, old = split(before)
    old, new = older + old, outer + rest
    check("same length", len(new), len(old))
    check("time of training", int(record[NAMES.index("at")]), epoch)
    # honors::settle stamps every accepted change when achievements are enabled.
    if "PR24" in old:
        old[old.index("PR24") + 2] = str(epoch)
    # PR2 through PR7 hold the revision and the random stream in the same places.
    base = next(i for i, word in enumerate(old) if re.fullmatch(r"PR[2-7]", word))
    # The decoder numbers these x[0] and x[20], starting just after the tag.
    rev, seed = base + 1, base + 21
    check("only revision and seed", [i for i, (a, b) in enumerate(zip(old, new)) if a != b], [rev, seed])
    check("one change", int(new[rev]), int(old[rev]) + 1)
    check("the stream moved on from here", old[seed], record[NAMES.index("seed")])


def cooldown(player):
    with preserved(player.file):
        return json.loads(ok(request(player.port, player.home + "/api/v1/training/cooldown")))["cooldownSeconds"]


def opponents(player):
    """Every creature on the page with the variants to choose from."""
    found = {}
    for card in player.get("/training").html.split("<article")[1:]:
        card = card.split("</article>")[0]
        mob = int(re.search(r'name="mob" value="(\d+)"', card)[1])
        found[mob] = [0, *(int(p) for p in re.findall(r'<option value="(\d+)"', card) if p != "0")]
    return found


def forest(player, epoch):
    """Real hunts at the forest edge, one an hour, until there is enough to train against. Returns the time at home."""
    for _ in range(200):
        epoch += HOUR
        last = []
        with player.serve(epoch):
            page = player.get("/rest")
            if any(path == player.home + "/play/recover" for path, _ in page.forms):
                # Knocked out and carried home, without any health.
                check("no health", "You have no health left." in player.get("/training").html, True)
                check("nobody to choose", opponents(player), {})
                rev = player.form(page, "/play/recover")
                player.refuse(TRAIN, rev | dict(mob=0, prefix=0), 400, "NO_HP")
                ok(player.post("/play/recover", rev))
                COUNTS["knockouts"] += 1
                last = [*opponents(player)][-1:]
            elif any(path == player.home + "/play/train" for path, _ in player.get("/training").forms):
                foes = opponents(player)
                if COUNTS["knockouts"] and sum(map(len, foes.values())) > 12:
                    return epoch
                ok(player.post("/play/travel", player.form(player.get("/map"), "/play/travel", destination=1)))
            else:
                # The creatures of the forest in turn, whether they win or not.
                form = player.form(player.get("/hunt"), "/play/fight", mob=COUNTS["hunts"] % 11)
                ok(player.post("/play/fight", form))
                COUNTS["hunts"] += 1
        # On its feet again with little health, against the last creature of the list.
        for mob in last:
            epoch += MINUTE
            fight(player, epoch, mob, 0)
    raise AssertionError("still a stranger in the forest")


def fight(player, epoch, mob, prefix):
    """One training fight. Its report is the same after a restart."""
    with player.serve(epoch):
        form = player.form(player.get("/training"), TRAIN, mob=mob, prefix=prefix)
        before = player.file.read_bytes()
        if COUNTS["training"] % 3:
            ok(player.post(TRAIN, form))
        else:
            lost(player, TRAIN, form)
        only_the_report(before, player.file.read_bytes(), epoch)
        player.refuse(TRAIN, form, 409, "STALE_FORM")
        form["rev"] = int(form["rev"]) + 1
        player.refuse(TRAIN, form, 409, "TRAINING_COOLDOWN")
        check("a whole minute", cooldown(player), 60)
        report = player.get("/log").html
        check("nothing earned", "You earned nothing and lost nothing." in report, True)
    with player.serve(epoch + MINUTE - 1):
        check("same report", player.get("/log").html.split("<aside")[0] == report.split("<aside")[0], True)
        check("last second", cooldown(player), 1)
        check("no forms yet", opponents(player), {})
        for action, fields in ((TRAIN, form), ("/play/train", form | STAND_IN)):
            fields = {k: v for k, v in fields.items() if action == TRAIN or k != "prefix"}
            player.refuse(action, fields, 409, "TRAINING_COOLDOWN")
    COUNTS["training"] += 1
    COUNTS["rounds"] += int(re.search(r"<p>(\d+) round", report)[1])
    ENDS[re.search(TITLE, report, re.S)[1]] += 1


def known(binary, assets):
    """A new character meets the forest, trains against all of it and hunts on."""
    with fixture(ROOT) as save:
        player = Player(binary, assets, save, NAME)
        with player.serve():
            create(player, 1)
            rev = player.form(player.get("/"), "/play/gather")
            rev = {k: rev[k] for k in ("player", "rev")}
            check("away", "You must be in a town to use the training grounds." in player.get("/training").html, True)
            player.refuse(TRAIN, rev | dict(mob=0, prefix=0), 403, "NOT_IN_TOWN")
            page = player.get("/map")
            ok(player.post("/play/travel", player.form(page, "/play/travel", destination=0)))
            rev["rev"] = int(rev["rev"]) + 1
            check("nobody yet", "Beat a monster in a hunt or ambush to train against it." in player.get("/training").html, True)
            player.refuse(TRAIN, rev | dict(mob=0, prefix=0), 400, "MOB_NOT_IN_BESTIARY")
        epoch = forest(player, NOW)
        with player.serve(epoch):
            foes = opponents(player)
            rev = player.form(player.get("/training"), TRAIN)
            mob = next(iter(foes))
            stranger = next(m for m in range(11, 107) if m not in foes)
            unmet = next(p for p in range(1, 11) if p not in foes[mob])
            player.refuse(TRAIN, rev | dict(mob=stranger, prefix=unmet), 400, "MOB_NOT_IN_BESTIARY")
            for prefix in (unmet, 11, 4294967295):
                player.refuse(TRAIN, rev | dict(mob=mob, prefix=prefix), 400, "PREFIX_NOT_IN_BESTIARY")
            bare = {k: v for k, v in rev.items() if k != "prefix"}
            for form in (bare, rev | dict(prefix=-1), rev | dict(prefix="00"), rev | dict(prefix=""), rev | dict(health=1)):
                player.refuse(TRAIN, form, 400, "INVALID_FORM")
        for mob, prefixes in foes.items():
            for prefix in prefixes:
                epoch += MINUTE
                fight(player, epoch, mob, prefix)
        # The practice fighter shares the minute, and the newer report is shown.
        epoch += MINUTE
        with player.serve(epoch):
            page = player.get("/training")
            check("all of them again", opponents(player), foes)
            report = ok(player.post("/play/train", player.form(page, "/play/train", **STAND_IN)))
            check("other report", "You earned nothing" in report, False)
            check("shared minute", cooldown(player), 60)
        with player.serve(epoch + MINUTE):
            check("other report stays", "You earned nothing" in player.get("/log").html, False)
        fight(player, epoch + MINUTE, *[(m, p[-1]) for m, p in foes.items()][-1])
        # The next journey and hunt go on as usual, and the report stays.
        with player.serve(epoch + HOUR):
            report = player.get("/log").html.split("<aside")[0]
            page = player.get("/map")
            ok(player.post("/play/travel", player.form(page, "/play/travel", destination=1)))
            ok(player.post("/play/fight", player.form(player.get("/hunt"), "/play/fight", mob=0)))
            check("report on the road", player.get("/log").html.split("<aside")[0] == report, True)
    check("different ends", len(ENDS) > 1, True)
    return dict(creatures=len(foes), variants=sum(map(len, foes.values())))


def locked(binary, assets):
    with fixture(ROOT) as save:
        player = Player(binary, assets, save, NAME)
        with player.serve():
            create(player, 1)
            enter(player)
            rev = {k: v for k, v in player.form(player.get("/site-fight"), "/play/site-round").items() if k != "target"}
            player.refuse(TRAIN, rev | dict(mob=106, prefix=9), 400, "ENCOUNTER_SITE_LOCKED")


def home(binary, assets, raw):
    """A save from before this record, brought to town. It opens unchanged."""
    with fixture(raw) as save:
        player = Player(binary, assets, save, "")
        with player.serve():
            for path in ("/", "/training", "/log", "/hunt"):
                player.get(path)
            check("opens unchanged", save.read_bytes() == raw, True)
            ok(player.post("/play/travel", player.form(player.get("/map"), "/play/travel", destination=0)))
            check("no new record", split(save.read_bytes())[1], [])
            check("known from its journeys", opponents(player), {0: [0], 4: [0]})
        return save.read_bytes()


def older(binary, assets, raw):
    with fixture(raw) as save:
        player = Player(binary, assets, save, "")
        with player.serve(NOW + HOUR):
            mob = next(iter(opponents(player)))
            ok(player.post(TRAIN, player.form(player.get("/training"), TRAIN, mob=mob, prefix=0)))
            report = player.get("/log").html
        words = save.read_bytes().split()
        # The character had no weapon levels yet, so their record joins.
        check("records", [name in words for name in (b"PR55", b"PR13", b"PR6")], [True]*3)
        with player.serve(NOW + HOUR):
            check("report", player.get("/log").html == report, True)
        return save.read_bytes()


def damaged(binary, assets, raw):
    """One number of the record changes at a time."""
    counts = Counter()
    outer, record, rest = split(raw)
    names = NAMES + ["action", "condition", "resource", "threshold", "effect", "then"]*int(record[len(NAMES) - 1])
    check("every number has a name", len(names), len(record))
    at = NOW + HOUR
    with fixture(raw) as save:
        player = Player(binary, assets, save, "")

        def refuse(words, reason="INVALID_SAVE"):
            save.write_bytes(" ".join(outer + words + rest).encode())
            refused_start(binary, assets, save, at, reason)
            counts["refused"] += 1

        for i, (name, old) in enumerate(zip(names, record)):
            refuse(record[:i])
            for new in ("", "0" + old, "-1", "4294967296"):
                refuse([*record[:i], new, *record[i + 1:]])
            if not old.isdigit():
                continue
            for new in {int(old) + 1, max(int(old) - 1, 0)} - {int(old)}:
                words = [*record[:i], str(new), *record[i + 1:]]
                if name == "at" and new > at:
                    refuse(words, "CLOCK_RANGE")
                    continue
                if name not in POSSIBLE:
                    refuse(words)
                    continue
                save.write_bytes(" ".join(outer + words + rest).encode())
                try:
                    with player.serve(at):
                        for path in ("/", "/training", "/log"):
                            player.get(path)
                except AssertionError as problem:
                    if "game exited" not in str(problem):
                        raise
                    refuse(words)
                    continue
                counts["possible"] += 1
        refuse(record + record)
        refuse(record[:1] + record)
        save.write_bytes(raw)
        with player.serve(at):
            player.get("/log")
        counts["possible"] += 1
    return counts


def killed(binary, assets, raw):
    """The process dies at any moment of a training fight. The file is old or new."""
    seen = set()
    epoch = NOW + 2*HOUR
    with fixture(raw) as save:
        player = Player(binary, assets, save, "")
        with player.serve(epoch):
            form = player.form(player.get("/training"), TRAIN)
            ok(player.post(TRAIN, form))
        after = save.read_bytes()

        def trial(command, delay=0, hand=None, wrote=0):
            COUNTS["kills"] += 1
            save.write_bytes(raw)
            with instance(command, assets, save.parent, epoch) as (port, process):
                if hand:
                    with hand.replacing(process, wrote):
                        frame(port, TRAIN, form, abandon=True)
                else:
                    frame(port, TRAIN, form, abandon=True)
                    sleep(delay)
                    process.kill()
                    process.wait()
            now = save.read_bytes()
            check("old or new", now in (raw, after), True)
            if hand:
                check("saved at replacement", now == after, bool(wrote))
                copies = list(save.parent.glob(".realm.save.tmp.*"))
                check("unfinished copy", len(copies), 1 - wrote)
                if copies:
                    check("complete fight ready to replace", copies[0].read_bytes() == after, True)
            seen.add(now == after)
            # Restart in the folder as the dead process left it and retry the original form.
            with player.serve(epoch):
                check("trained once or not at all", cooldown(player), 60*(now == after))
                if now == after:
                    player.refuse(TRAIN, form, 409, "STALE_FORM")
                else:
                    ok(player.post(TRAIN, form))
                check("same fight after retry", save.read_bytes() == after, True)
                check("same wait after retry", cooldown(player), 60)

        # Replace the first and last timed stops with exact stops on either side of the rename.
        delays = [0, .0005, .001, .002, .003, .005, .01, .05] * 3
        for delay in delays[1:-1]:
            trial(binary, delay)
        with controlled(binary) as (command, hand):
            hand.clock(epoch)
            for wrote in (0, 1):
                trial(command, hand=hand, wrote=wrote)
    return sorted(seen)


def members(app):
    """One permanent and one seasonal character. Only their respective files change."""
    names = season.NAMES[:2]
    paths = [season.MEMBERS[0], season.inside(1, season.MEMBERS[1])]
    with season.root(season.Story(app).state) as save:
        for step in [("create", "Frost", "2023-11-14", "2023-12-14"), ("prepare", 1), ("activate", 1)]:
            check("prepare season", season.run(app, save, NOW, *step)[0], 0)

        def server():
            return season.party.server(app, save, season.RESUME, known=season.NAMES)

        def ready(live):
            return [season.Seat(live, name) for name in names]

        def form(seat):
            page = Page(seat.get("/training"))
            controls = next(fields for path, fields in page.forms if path == seat.client.base + TRAIN)
            values = {c["name"]: c.get("value", "0") for c in controls}
            check("ordered party form", list(values), ["csrf", "player", "rev", "terms", "mob", "prefix"])
            return values

        def send(seat, values):
            season.expect(seat.client.request(TRAIN, values), 200)

        def verify(before, players, expected, epoch):
            check("only the trained characters changed", season.changed(before, save), set(paths[:expected]))
            current = season.files(save)
            for i, seat in enumerate(players):
                seconds = seat.client.api("training/cooldown")["cooldownSeconds"]
                check("individual wait", seconds, 60 if i < expected else 0)
                if i < expected:
                    only_the_report(before[paths[i]], current[paths[i]], epoch)
                    check("own report", "Training Complete" in seat.get("/log"), True)

        with server() as live:
            players = ready(live)
            players[1].turn("season-join", rev=1, name="Fern")
            for seat in players:
                seat.act("fight", mob=0)
                seat.act("travel", destination=0)
            before = season.files(save)
            forms = list(map(form, players))
            # Stop between two members' writes. Each training fight is a single replacement.
            send(players[0], forms[0])
            live.proc.kill()
            live.proc.wait()
        with server() as live:
            players = ready(live)
            verify(before, players, 1, NOW)
            send(players[1], form(players[1]))
            verify(before, players, 2, NOW)

        with season.clock(NOW + MINUTE), server() as live:
            players = ready(live)
            before = season.files(save)
            forms = list(map(form, players))
            start = Barrier(2)

            def train(pair):
                start.wait(timeout=10)
                send(*pair)

            with ThreadPoolExecutor(max_workers=2) as workers:
                list(workers.map(train, zip(players, forms)))
            verify(before, players, 2, NOW + MINUTE)
            with season.guard(save):
                for seat, values in zip(players, forms):
                    season.expect(seat.client.request(TRAIN, values), 409, "STALE_FORM")
        check("end season", season.run(app, save, NOW + MINUTE, "end", 1)[0], 0)
        with season.clock(NOW + 2*MINUTE), server() as live:
            seat = season.Seat(live, names[1])
            with season.guard(save):
                seat.act("train-creature", 403, "SEASON_ENDED", mob=0, prefix=0)


def run(binary, assets):
    foes = known(binary, assets)
    locked(binary, assets)
    members((binary, assets))
    trained = older(binary, assets, home(binary, assets, rooms(binary, assets)))
    numbers = damaged(binary, assets, trained)
    # How often the fight was already saved depends on the machine.
    check("both sides of the replacement", killed(binary, assets, trained), [False, True])
    return dict(ends=dict(sorted(ENDS.items())), **foes, damaged=numbers, **COUNTS, passed=[
        "restarts", "lost_responses", "stale_forms", "shared_minute", "refusals", "no_health", "site_fight", "nothing_else",
        "older_save", "damage", "kill", "two_members", "between_writes", "active_season", "ended_season"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: training_restart.py BINARY ASSETS")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
