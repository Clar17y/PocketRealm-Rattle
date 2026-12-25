"""Private Linux party checks of guild expeditions. Run with python3 -B raid_restart.py BINARY ASSETS.

All fixtures are synthetic and written here, not by the game. Never print
responses, sessions or save bytes.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sys

import friend_restart as party
from friend_restart import A, B, NAMES, NOW, canonical, expect, guard, require
from build_restart import player
from hunt_restart import patch
from lifecycle import HERO, encode, instance, request
from mail_restart import ALDER, BRIAR, REPLY, deny, files, interrupted, root, verify
from struct import pack

RAIDS = "expeditions.save"
RESUMED = ("party",)
GUILD = 7
PAGES = ("/expeditions", "/expeditions/history", "/expeditions/shop")
LAUNCH, JOIN, BUY = ("/play/expedition-" + verb for verb in ("launch", "join", "buy"))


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


def launch(before, at=NOW, actor=1, guild=GUILD, tier=1, carrier=1):
    """The decision to launch, with the one file that it reads."""
    return pack("<Q4IBI", at, 0, actor, guild, tier, carrier, len(before)) + before


def revision(raw):
    return int(player(raw)[1].split()[1])


def raider(raw, mark=1, joined=0, tokens=0, town=False):
    """The same character after its first decision, which took no turns, in the forest or in town."""
    outer, base = player(raw)
    fields = {0: revision(raw)+1} | ({17: 0, 18: 1} if town else {})
    return f"PR34 {mark} 1 {joined} {tokens} 0 0 0 ".encode() + outer + patch(base, fields)


def fresh():
    """Three members who never sent a letter, met a boss or saw an expedition."""
    return files(0)


def refused(app, records, label):
    try:
        with root(records) as save:
            party.refused(app, save, RESUMED)
    except Exception:
        raise SystemExit(f"raid_restart started with {label}") from None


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


# Without a guild there is nothing to do, and looking writes nothing.
def outsiders(app):
    before = fresh()
    with playing(app, before) as (save, live), guard(save):
        client = live.login(A, 2)
        look(client, "/expeditions", "Join a guild")
        look(client, "/expeditions/history", "Join a guild")
        look(client, "/expeditions/shop", "0 Tokens", "refuses every purchase")
        for path in ("/expeditions/1/1", "/expeditions/history/0", "/expeditions/0", "/expeditions/shop/1"):
            deny(client.request(path))
        for path, form, status, code in (
            (LAUNCH, dict(last=0, tier=1, confirm=1), 403, "NOT_IN_GUILD"),
            (LAUNCH, dict(last=0, tier=1), 400, "CONFIRMATION_REQUIRED"),
            (LAUNCH, dict(tier=1, last=0, confirm=1), 400, "INVALID_FORM"),
            (JOIN, dict(run=1, place=0), 404, "NOT_FOUND"),
            (BUY, dict(rev=2, item=0), 400, "INSUFFICIENT_TOKENS"),
            (BUY, dict(rev=2, item=15), 400, "INVALID_ITEM"),
        ):
            deny(client.request(path, client.fields(**form)), status, code)
        # The server still answers, and still knows who asks.
        look(client, "/expeditions")
        expect(client.request(LAUNCH, dict(client.fields(last=0, tier=1, confirm=1), csrf="0"*64)), 403)
        verify(save, before)


# The original refuses a purchase after every other check. The tokens stay.
def shop(app):
    before = fresh()
    before[ALDER] = raider(before[ALDER], joined=1, tokens=120)
    before[BRIAR] = raider(before[BRIAR], mark=2, joined=1, tokens=120, town=True)
    before[RAIDS] = record(2, marks=(1, 2, 0))
    with playing(app, before) as (save, live), guard(save):
        for name, status, code in ((A, 403, "NOT_IN_TOWN"), (B, 400, "TEMPLATE_NOT_FOUND")):
            client = live.login(name, 3)
            items = look(client, "/expeditions/shop", "120 Tokens").values(client.base+BUY, "item")
            require(items == [str(i) for i in range(15)], "everything affordable")
            for item in items:
                deny(client.request(BUY, client.fields(3, item=item)), status, code)
            look(client, "/expeditions/shop", "120 Tokens")
        verify(save, before)


# A launch was decided when the game stopped, before or after the officer's
# file was written. The next start finishes it. Its guild does not exist here,
# so the expedition itself is dropped again.
def recover(app, before):
    after = before | {ALDER: raider(before[ALDER])}
    rev = revision(after[ALDER])
    pending = record(pending=launch(before[ALDER]))
    finals = []
    for written in (False, True):
        with root((after if written else before) | {RAIDS: pending}) as save:
            with party.server(app, save, RESUMED) as live:
                live.login(A, rev)
            final = save.with_name(RAIDS).read_bytes()
            word = int.from_bytes(final[-26:-22], "little")
            require(final == record(2, word, marks=(1, 0, 0)), "finished record")
            drawn = FIRST
            for _ in range(64):
                drawn = following(drawn)
                if drawn == word:
                    break
            require(drawn == word, "words drawn in order")
            verify(save, after | {RAIDS: final})
            with guard(save), party.server(app, save, RESUMED) as again:
                again.login(A, rev)
            finals.append(final)
    require(finals[0] == finals[1], "one result")
    # Any other file means that somebody else changed it.
    foreign = before | {ALDER: raider(before[ALDER], joined=1), RAIDS: pending}
    refused(app, foreign, "a foreign file")
    return finals[0]


def damaged():
    base = fresh()
    alder = base[ALDER]
    good = record(1, marks=(1, 0, 0))
    paid = {ALDER: raider(alder)}
    cases = {
        "another kind of file": record(1, marks=(1, 0, 0), magic=b"PRE1"),
        "another party": record(1, marks=(1, 0, 0), names=("Alder", "Briar", "Cedas")),
        "a missing member": record(1, marks=(1, 0), names=NAMES[:2]),
        "no launch": record(),
        "a mark from the future": record(1, marks=(2, 0, 0)),
        "a change from the future": record(1, updated=NOW+1, marks=(1, 0, 0)),
        "a change before the party": record(1, updated=NOW-1, marks=(1, 0, 0)),
        "half a record": good[:-1],
        "more than a record": good + b"\0",
        "an unknown state": good[:-31] + b"\2" + good[-30:],
        "marks of nobody": record(1, marks=(0, 1, 0)),
    }
    for label, raw in cases.items():
        yield label, base | paid | {RAIDS: raw}
    yield "a mark without a record", base | paid
    yield "a record without its mark", base | {RAIDS: good}
    for label, pending in {
        "a decision from the future": launch(alder, at=NOW+1),
        "a decision of nobody": launch(alder, actor=4, carrier=4),
        "a decision about nothing": launch(b""),
        "a decision without a theme": launch(alder, tier=2),
        "a decision for no guild": launch(alder, guild=0),
        "half a decision": launch(alder)[:-1],
        "more than a decision": launch(alder) + b"\0",
        "another decision": pack("<Q4IB", NOW, 6, 1, 0, 0, 0),
        "a start of nothing": pack("<Q4IB", NOW, 2, 1, 1, 0, 0),
    }.items():
        yield label, base | {RAIDS: record(pending=pending)}
    # A letter was being paid for at the same moment. One of the two is wrong.
    letter = interrupted(REPLY, False)
    yield "two open decisions", letter | {RAIDS: record(pending=launch(letter[ALDER]))}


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


def run(binary, assets):
    app = binary.resolve(), assets.resolve()
    solo(app)
    outsiders(app)
    shop(app)
    # With and without letters. The mailbox has no open decision of its own here.
    final = recover(app, fresh())
    require(recover(app, files(2)) == final, "one result for every party")
    bad = list(damaged())
    for label, records in bad:
        refused(app, records, label)
    conflict(app)
    return dict(players=len(NAMES), pages=len(PAGES), recoveries=4, damaged=len(bad)+2, conflicts=1,
                record_sha256=sha256(final).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: raid_restart.py BINARY ASSETS")
    try:
        print(canonical(run(Path(sys.argv[1]), Path(sys.argv[2]))))
    except Exception as exc:
        # Messages of parsers and helpers may contain private bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("raid_restart failed at lines " + ", ".join(lines))
