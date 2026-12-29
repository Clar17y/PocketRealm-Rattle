"""Private Linux party checks of guild expeditions. Run with python3 -B raid_restart.py BINARY ASSETS.

All fixtures are synthetic and written here, not by the game. Never print
responses, sessions or save bytes.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryFile
from unittest.mock import patch as replaced

import friend_restart as party
from friend_restart import A, B, NAMES, NOW, canonical, expect, guard, require
from build_restart import player, split_outer
from guild_restart import HALL, contents, encode_hall, group, hall, play, press, writes
from hunt_restart import patch
from lifecycle import HERO, encode, instance, request
from mail_restart import ALDER, BRIAR, CEDAR, REPLY, deny, files, interrupted, root, verify
from pvp_restart import ARENA, FRIENDS, GROUP, MAIL, refused
from struct import pack

RAIDS = "expeditions.save"
RESUMED = ("party",)
PAGES = ("/expeditions", "/expeditions/history", "/expeditions/shop")
LAUNCH, JOIN, START, ROUND, SWEEP, ABANDON, BUY = (
    "/play/expedition-" + verb for verb in ("launch", "join", "start", "round", "sweep", "abandon", "buy"))
# Alder leads the others, and the treasury pays for one launch.
IRON = encode_hall(hall(level=10, treasury=60_000))
FORGONE = b"A guild got nothing from a step of its expedition. None of its members has a readable save with room for it.\n"
# What the original refuses to members of a running expedition, with the fields of each form.
ELSEWHERE = {
    "travel": dict(destination=1), "explore": dict(turns=100, tier=1), "fight": dict(mob=1), "room": dict(site=1),
    "world-room": dict(site=1), "site-start": dict(map=1, site=1), "train": dict(mob=1, odd=1, even=1),
    "gather": dict(node=0, turns=30), "gather-world": dict(node=1, turns=30), "craft": dict(recipe=1, quantity=1),
    "forge-upgrade": dict(item=1, sacrifice=0), "forge-reroll": dict(item=1, sacrifice=0),
    "arena-fight": dict(target=3), "arena-scout": dict(target=3),
}


def following(word):
    return (word*1_664_525 + 1_013_904_223) % 2**32


FIRST = following(~NOW % 2**32)


def record(revision=0, seed=FIRST, updated=NOW, marks=(0, 0, 0), pending=b"", names=NAMES, magic=b"PRX1"):
    """A shared record without any expedition, and maybe with an open decision."""
    raw = magic + pack("<QB", NOW, len(names))
    for name in names:
        raw += bytes([len(name)]) + name.encode("ascii")
    raw += pack("<BIIQ", bool(pending), revision, seed, updated)
    return raw + pack(f"<{len(marks)}I", *marks) + pack("<H", 0) + pending


def head(names=NAMES):
    """Where a shared record says whether a decision is open."""
    return 13 + sum(1 + len(name) for name in names)


def decided(command, *reads, at=NOW, carrier=1):
    """An open decision, with the files that it reads."""
    return pack("<Q4IB", at, *command, carrier) + b"".join(pack("<I", len(raw)) + raw for raw in reads)


def reopened(raw, pending, names=NAMES):
    """A shared record as it was before this decision ended."""
    flag = head(names)
    return raw[:flag] + b"\1" + raw[flag+1:] + pending


def launch(*reads, actor=1, tier=1, **rest):
    return decided((0, actor, tier, 1), *reads, **rest)


def revision(raw):
    return int(player(raw)[1].split()[1])


def raider(raw, mark=1, joined=0, tokens=0, town=False):
    """The same character after its first decision, which took no turns, in the forest or in town."""
    newer, inner = split_outer(raw, 34)
    outer, base = player(inner)
    fields = {0: revision(raw)+1} | ({17: 0, 18: 1} if town else {})
    return newer + f"PR34 {mark} 1 {joined} {tokens} 0 0 0 ".encode() + outer + patch(base, fields)


def fresh():
    """Three members who never sent a letter, met a boss or saw an expedition."""
    return files(0)


@contextmanager
def playing(app, records):
    with root(records) as save, party.server(app, save, RESUMED) as live:
        yield save, live


def look(client, path, *texts):
    html = expect(client.request(path), 200).decode()
    page = party.named.Page(html)
    require(all(link.startswith((client.base+"/", "#")) for link in page.links), "private links")
    require(client.cookie.split("=")[1] not in html, "session isolation")
    for _, controls in page.forms:
        require([(c["name"], c["value"]) for c in controls[:2]] == list(client.fields().items()), "form scope")
    require(all(text in html for text in texts), "page contents")
    return page


def preview(client, tokens):
    page = look(client, "/expeditions/shop", f"{tokens} Tokens", "Set gear preview only. You keep your tokens.")
    require(not page.values(client.base+BUY, "item") and page.html.count("Preview only") == 15,
            "all gear stays a preview")


# Without a guild there is nothing to do, and looking writes nothing.
def outsiders(app):
    before = fresh()
    with playing(app, before) as (save, live), guard(save):
        client = live.login(A, 2)
        look(client, "/expeditions", "Join a guild")
        look(client, "/expeditions/history", "Join a guild")
        preview(client, 0)
        for path in ("/expeditions/1/1", "/expeditions/history/0", "/expeditions/0", "/expeditions/shop/1"):
            deny(client.request(path))
        for path, form, status, code in (
            (LAUNCH, dict(rev=0, guild=0, tier=1, confirm=1), 400, "NOT_IN_GUILD"),
            (LAUNCH, dict(rev=0, guild=0, tier=1), 400, "CONFIRMATION_REQUIRED"),
            (LAUNCH, dict(guild=0, tier=1, confirm=1), 400, "INVALID_FORM"),
            (JOIN, dict(rev=0, run=1), 404, "NOT_FOUND"),
            (BUY, dict(rev=2, item=0), 400, "INSUFFICIENT_TOKENS"),
            (BUY, dict(rev=2, item=15), 400, "INVALID_ITEM"),
        ):
            deny(client.request(path, client.fields(**form)), status, code)
        # The server still answers, and still knows who asks.
        look(client, "/expeditions")
        expect(client.request(LAUNCH, dict(client.fields(0, guild=0, tier=1, confirm=1), csrf="0"*64)), 403)
        verify(save, before)


# The original refuses a purchase after every other check. The tokens stay.
def shop(app):
    before = fresh()
    before[ALDER] = raider(before[ALDER], joined=1, tokens=120)
    before[BRIAR] = raider(before[BRIAR], mark=2, joined=1, tokens=120, town=True)
    before[RAIDS] = record(2, marks=(1, 2, 0))
    with playing(app, before) as (save, live), guard(save):
        for name, status, code in ((A, 400, "NOT_IN_TOWN"), (B, 400, "TEMPLATE_NOT_FOUND")):
            client = live.login(name, 3)
            preview(client, 120)
            for item in range(15):
                deny(client.request(BUY, client.fields(3, item=item)), status, code)
            look(client, "/expeditions/shop", "120 Tokens")
        verify(save, before)


# An officer launches. If the game stops at that moment, before or after the
# officer's file was written, the next start ends with the same files.
def recover(app, before):
    before = before | {HALL: IRON}
    rev = revision(before[ALDER])
    with playing(app, before) as (save, live):
        client = live.login(A, rev)
        first = contents(save)
        look(client, "/guild", "60,000/")
        html = expect(client.request(LAUNCH, client.fields(0, guild=1, tier=1, confirm=1)), 200).decode()
        require("Recruiting" in html and "Spent 50,000 turns of the treasury" in html, "launched")
        require(b"Expedition Launched!" in expect(client.request("/notices"), 200), "launch notice")
        look(client, "/guild", "10,000/")
        look(client, "/guild/log", "Tier 1 expedition launched")
        deny(client.request(LAUNCH, client.fields(1, guild=1, tier=1, confirm=1)), 400, "ACTIVE_EXPEDITION_EXISTS")
        after = contents(save)
    require({name for name in after if after[name] != first.get(name)} == {ALDER, RAIDS}, "written files")
    after = {name: after[name] for name in (*before, RAIDS)}
    # The guild's payment lies in the officer's save, which is otherwise the same.
    require(player(after[ALDER])[1] == patch(player(before[ALDER])[1], {0: rev+1}), "nothing else for the officer")
    word, drawn = int.from_bytes(after[RAIDS][head()+5:head()+9], "little"), FIRST
    for _ in range(64):
        drawn = following(drawn)
        if drawn == word:
            break
    require(drawn == word, "words drawn in order")
    pending = record(pending=launch(before[ALDER]))
    for written in (before, before | {ALDER: after[ALDER]}):
        with root(written | {RAIDS: pending}) as save:
            with party.server(app, save, RESUMED) as live:
                look(live.login(A, rev+1), "/guild", "10,000/")
            verify(save, after)
            with guard(save), party.server(app, save, RESUMED) as again:
                again.login(A, rev+1)
    # Any other file means that somebody else changed it.
    with root(before | {ALDER: raider(before[ALDER], joined=1), RAIDS: pending}) as save:
        refused(app, save, NOW, "SAVE_CONFLICT")
    # Every member was in the guild at launch. The previous release wrote
    # the same fields without the roster. Reopen that version too and keep
    # its whole-file digest comparable with the released observation.
    current = after[RAIDS]
    require(current[:4] == b"PRX2" and current[-8:] == pack("<Q", (1 << len(NAMES))-1), "launch roster")
    legacy = b"PRX1" + current[4:-8]
    with playing(app, after | {RAIDS: legacy}) as (save, live), guard(save):
        client = live.login(A, rev+1)
        look(client, "/expeditions", "Recruiting")
        require(b"Expedition Launched!" not in expect(client.request("/notices"), 200), "no invented invitations")
        require(contents(save)[RAIDS] == legacy, "old expedition unchanged")
    return current, legacy


# No save had room for what the guild gets when its officer called everybody
# back, and then the game stopped. The next start ends that step and says it in
# the terminal once.
def unheard(app, before):
    order = decided((5, 1, 0, 0), before[ALDER], before[BRIAR], carrier=0)
    with root(before | {RAIDS: reopened(before[RAIDS], order)}) as save:
        for lines in (FORGONE, b""):
            with TemporaryFile() as log, replaced.object(party, "ERRORS", log):
                with party.server(app, save, RESUMED) as live:
                    client = live.login(A, revision(contents(save)[ALDER]))
                    look(client, "/expeditions/history", "Tier 1 · Failed")
                log.seek(0)
                require(log.read() == lines, "lines in the terminal")


# The page loads itself again unless somebody can still sign up. A running
# expedition shows pictures, and the game serves every one of them.
def scenery(app):
    again = '<meta http-equiv="refresh" content="30"></head>'
    with playing(app, group(hall(level=10, treasury=60_000))) as (save, live):
        a, b, c = (live.login(name, 2) for name in NAMES)
        with guard(save):
            require(again not in look(a, "/expeditions", "Launch").html, "nothing to wait for")
        run = 1
        expect(a.request(LAUNCH, a.fields(0, guild=1, tier=1, confirm=1)), 200)
        launched = contents(save)
        for client in (a, b):
            require(again not in look(client, "/expeditions", "Sign Up (300 turns)").html, "a choice to make")
            html = expect(client.request(JOIN, client.fields(0, run=run)), 200).decode()
            require(';url=../expeditions"></head>' in html and "Signed Up" in html, "the page behind the form")
            require(again in look(client, "/expeditions", "Signed Up").html, "nothing left to choose")
        signed = contents(save)
        expect(a.request(START, a.fields(0, run=run, confirm=1)), 200)
        with guard(save):
            shown = set()
            for client in (a, b, c):
                html = look(client, "/expeditions", "Mobs Remaining").html
                require(again in html, "a round is on its way")
                shown |= set(re.findall(r'(?:src="|url\()/(\w+)\.webp', html))
            require(sum(name.startswith("expedition_") for name in shown) == 1 and len(shown) > 2, "scenery and enemies")
            for name in shown:
                body = expect(party.frame(live.port, f"/{name}.webp"), 200)
                require(body == (app[1] / f"{name}.webp").read_bytes(), "picture")
            for path in (f"/expeditions/{run}/1", *PAGES[1:]):
                require("http-equiv" not in look(a, path).html, "a page to read")
    # The tier changes but the theme is still one of the first tier.
    changed = bytearray(launched[RAIDS])
    changed[head() + 17 + 4*len(NAMES) + 2 + 12] = 3
    with root(launched | {RAIDS: bytes(changed)}) as save:
        refused(app, save, NOW, "INVALID_SAVE")
    # A matching decision number without a paid place.
    unpaid = signed[BRIAR].replace(b"PR34 3 1 1 ", b"PR34 3 1 0 ", 1)
    require(unpaid != signed[BRIAR], "one paid place")
    with root(signed | {BRIAR: unpaid}) as save:
        refused(app, save, NOW, "SAVE_CONFLICT")
    # A pending sign-up requires both a seat in the guild and a real expedition.
    outsider = hall(level=10, treasury=60_000)
    outsider["seats"][1] = [0]*9
    pending = decided((1, 2, 1, 1), launched[BRIAR], carrier=0)
    with root(launched | {HALL: encode_hall(outsider), RAIDS: reopened(launched[RAIDS], pending)}) as save:
        refused(app, save, NOW, "SAVE_CONFLICT")
    missing = decided((1, 2, 2, 1), launched[BRIAR], carrier=0)
    with root(launched | {RAIDS: reopened(launched[RAIDS], missing)}) as save:
        refused(app, save, NOW, "SAVE_CONFLICT")
    return signed


# Whoever is on a running expedition starts nothing else that takes turns. The
# others can still attack this member, and a friend can still ask for a spar.
def away(app):
    with root(group(hall(level=10, treasury=60_000)) | {GROUP: FRIENDS}) as save:
        def send(client, path, **fields):
            rev = revision(save.with_name(f"member-P{NAMES.index(client.name)+1:02}.save").read_bytes())
            return client.request("/play/"+path, client.fields(rev, **fields))

        def order(client, path):
            """Press the officer's button, which may ask for a tick."""
            rev = look(client, "/expeditions").values(client.base+path, "rev")[0]
            expect(client.request(path, client.fields(rev, run=1) | ({} if path == ROUND else {"confirm": 1})), 200)

        def told(live, *members):
            clients = [live.login(name, revision(contents(save)[file])) for name, file in zip(NAMES, (ALDER, BRIAR, CEDAR))]
            shown = [client.name for client in clients if "You are on an expedition" in look(client, "/").html]
            require(shown == list(members), "who is told")
            return clients

        with party.server(app, save, RESUMED) as live:
            a, b, c = told(live)
            for client in (a, b, c):
                play(client, "travel", destination=0)
            expect(a.request(LAUNCH, a.fields(0, guild=1, tier=1, confirm=1)), 200)
            for client in (a, b):
                expect(client.request(JOIN, client.fields(0, run=1)), 200)
            # A sign-up locks nothing.
            expect(send(b, "arena-scout", target=3), 200)
            order(a, START)
        # The lock lies in the shared record, so a restart keeps it.
        with party.server(app, save, RESUMED) as live:
            a, b, c = told(live, *NAMES[:2])
            with guard(save):
                for path, fields in ELSEWHERE.items():
                    deny(send(b, path, **fields), 400, "EXPEDITION_LOCKED")
            with writes(save, ARENA, BRIAR, CEDAR):
                expect(send(c, "arena-fight", target=2), 200)
            with writes(save, ARENA, MAIL, ALDER):
                edge = look(a, "/arena/spar/2").values(a.base + "/play/arena-spar", "friendship")[0]
                expect(send(a, "arena-spar", target=2, friendship=edge), 200)
            order(a, ROUND)
            order(a, ABANDON)
            told(live)
            for path in ("arena-fight", "travel"):
                expect(send(b, path, **ELSEWHERE[path]), 200)
    return len(ELSEWHERE)


def damaged(app):
    """The game starts with each whole set of files and refuses each damaged one, for the reason named here."""
    base = fresh() | {HALL: IRON}
    alder = base[ALDER]
    good = record(1, marks=(1, 0, 0))
    paid = base | {ALDER: raider(alder), RAIDS: good}
    # A letter was being paid for at the same moment. One of the two decisions is wrong.
    letter = interrupted(REPLY, False) | {HALL: IRON}
    order = launch(alder)
    for whole in (paid, base | {RAIDS: record(pending=order)}, letter):
        with playing(app, whole):
            pass
    bad = [(paid | {RAIDS: raw}, "INVALID_SAVE") for raw in (
        record(1, marks=(1, 0, 0), magic=b"PRE1"),
        record(1, marks=(1, 0, 0), names=("Alder", "Briar", "Cedas")),
        record(1, marks=(1, 0), names=NAMES[:2]),
        # Nothing has happened, or it happens later or before the party began.
        record(), record(1, marks=(2, 0, 0)),
        record(1, updated=NOW+1, marks=(1, 0, 0)), record(1, updated=NOW-1, marks=(1, 0, 0)),
        good[:-1], good + b"\0", good[:-31] + b"\2" + good[-30:])]
    # A mark in one file and none in the other.
    bad += [(files, "SAVE_CONFLICT") for files in (
        paid | {RAIDS: record(1, marks=(0, 1, 0))}, base | {ALDER: paid[ALDER]}, base | {RAIDS: good})]
    bad += [(base | {RAIDS: record(pending=pending)}, reason) for pending, reason in (
        (launch(alder, at=NOW+1), "INVALID_SAVE"),
        (launch(alder, actor=4, carrier=4), "INVALID_SAVE"),
        (launch(b""), "INVALID_SAVE"),
        # No theme belongs to the second tier.
        (launch(alder, tier=2), "SAVE_CONFLICT"),
        (order[:20] + b"\0" + order[21:], "INVALID_SAVE"),
        # Another member carries it.
        (launch(alder, base[BRIAR], carrier=2), "INVALID_SAVE"),
        (order[:-1], "INVALID_SAVE"), (order + b"\0", "INVALID_SAVE"),
        # An order that does not exist, and the start of an expedition that does not.
        (decided((6, 1, 0, 0), carrier=0), "INVALID_SAVE"), (decided((2, 1, 1, 0), carrier=0), "NOT_FOUND"))]
    # A valid officer in the wrong guild, or a plain member of the right one.
    bad += [(base | {RAIDS: record(pending=pending)}, "SAVE_CONFLICT") for pending in (
        decided((0, 1, 1, 2), alder), launch(base[BRIAR], actor=2, carrier=2))]
    # Without a guild, and beside the letter.
    bad += [(fresh() | {RAIDS: record(pending=order)}, "SAVE_CONFLICT"),
            (letter | {RAIDS: record(pending=launch(letter[ALDER]))}, "SAVE_CONFLICT")]
    for state, reason in bad:
        with root(state) as save:
            refused(app, save, NOW, reason)
    return len(bad)


# A file that somebody replaced stops the game before it writes or shows it.
def conflict(app):
    before = fresh() | {RAIDS: record(1, marks=(0, 0, 0))}
    with playing(app, before) as (save, live):
        client = live.login(A, 2)
        new = save.with_name("replacement")
        new.write_bytes(record(1, following(FIRST), marks=(0, 0, 0)))
        new.replace(save.with_name(RAIDS))
        with guard(save):
            deny(client.request("/expeditions"), 503, "SAVE_CONFLICT")
            require(live.proc.wait(timeout=5) == 1, "stop on conflict")


def solo(app):
    raw = encode(1, HERO)
    with party.fixture(raw) as save, guard(save), instance(*app, save.parent, NOW) as (port, _):
        for path in PAGES:
            require(request(port, path)[0] == 404, "party only")
        require(b"/expeditions" not in request(port, "/")[1], "legacy solo")


def switch(app):
    state = hall(level=10, treasury=60_000)
    state["last"] = 2
    state["guilds"].append(dict(state["guilds"][0], id=2, name="Dawn Watch", tag="DW", leader=3,
                                log=[[NOW, 1, 3, 0, 0, 0, 0]]))
    for seat, (guild, rank, size) in zip(state["seats"], [(1, 3, 2), (1, 2, 2), (2, 3, 1)]):
        seat[0], seat[1], seat[8] = guild, rank, size
    with playing(app, group(state)) as (save, live):
        a, b, c = (live.login(name, 2) for name in NAMES)
        page = look(b, "/expeditions", "Launch")
        old = next([(f["name"], f["value"]) for f in controls] for path, controls in page.forms if path == b.base+LAUNCH)
        press(b, "/guild/members", "leave", "You left the guild", guild=1)
        with guard(save):
            deny(b.request(LAUNCH, old), 409, "STALE_FORM")
            legacy = [(name, value) for name, value in old if name != "terms"]
            deny(b.request(LAUNCH, legacy), 400, "NOT_IN_GUILD")
            deny(b.request(LAUNCH, [(name, 4 if name == "tier" else value) for name, value in legacy]), 400, "INVALID_TIER")
        press(b, "/guild", "join", "Joined the guild", guild=2)
        press(c, "/guild/members", "promote", "Briar promoted to officer", target=2)
        with guard(save):
            deny(b.request(LAUNCH, old), 409, "STALE_FORM")
            for client in (a, b):
                look(client, "/guild", "60,000/")
                look(client, "/expeditions", "Launch")


def run(app):
    solo(app)
    outsiders(app)
    shop(app)
    switch(app)
    # With and without letters. The mailbox has no open decision of its own here.
    final, legacy = recover(app, fresh())
    require(recover(app, files(2)) == (final, legacy), "one result for every party")
    unheard(app, scenery(app))
    locked = away(app)
    bad = damaged(app)
    conflict(app)
    return dict(players=len(NAMES), pages=len(PAGES), recoveries=5, locked=locked, damaged=bad+6, conflicts=1,
                record_sha256=sha256(legacy).hexdigest())


def main(run):
    """Print the report of a check of expeditions. A failure shows only our own lines, since its text could hold a page or a save."""
    if len(sys.argv) != 3:
        sys.exit(f"usage: {Path(sys.argv[0]).name} BINARY ASSETS")
    try:
        print(canonical(run(tuple(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))))
    except Exception as exc:
        lines, tb = [], exc.__traceback__
        while tb:
            file = Path(tb.tb_frame.f_code.co_filename).stem
            if file.startswith("raid_"):
                lines.append(f"{file}:{tb.tb_lineno}")
            tb = tb.tb_next
        sys.exit("failed at " + ", ".join(lines))


if __name__ == "__main__":
    main(run)
