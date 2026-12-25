"""Play the Arena in a private Linux party. Run with python3 -B pvp_restart.py BINARY ASSETS.

Three members scout, challenge, take revenge and spar over loopback HTTP with a
fixed clock. Only the experience of their first ten levels is supplied. Every
decision is also interrupted after each file. Never print responses, sessions,
letters or save bytes.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import re
from struct import calcsize, pack, unpack_from
import sys
from threading import Barrier
from time import monotonic, sleep
from unittest.mock import patch as replaced

import friend_restart as party
from friend_restart import A, B, C, NAMES, NOW, canonical, expect, fixture, frame, require, world
from build_restart import player
from hunt_restart import patch
from lifecycle import HERO, encode, instance, request

GROUP, MAIL, ARENA = "realm.save", "mail.save", "arena.save"
MEMBERS = tuple(f"member-P{i:02}.save" for i in (1, 2, 3))
HOUR = 3_600_000
LEVEL, XP = 12, 14_400
HEAD = 4 + 8 + 1 + sum(1 + len(name) for name in NAMES)
STANDING = "<8I"
FRIENDS = world(2, (1, 1, 2, 2))
PLAY = "/play/arena-"


def trained(name):
    """An exact birth after its first saved action, with the experience of level twelve."""
    outer, base = player(party.campaign(name))
    return outer + patch(base, {0: 2, 22: XP, 23: LEVEL + 4})


START = {GROUP: FRIENDS, **{key: trained(name) for key, name in zip(MEMBERS, NAMES)}}


@contextmanager
def root(records):
    with fixture() as save:
        for name, raw in records.items():
            save.with_name(name).write_bytes(raw)
        yield save


def snapshot(save):
    """Every file but the world boss, who can appear whenever the game starts."""
    return {path.name: entry for path, entry in party.snapshot(save).items() if path.name != "encounters.save"}


def files(save):
    return {name: entry[2] for name, entry in snapshot(save).items()}


@contextmanager
def guard(save):
    before = snapshot(save)
    yield
    require(snapshot(save) == before, "unrelated or refused write")


@contextmanager
def server(app, save, at, args=party.PARTY):
    with replaced.object(party, "NOW", at), party.server(app, save, args) as live:
        yield live


class Seat:
    """One signed-in member. The forms name the revision of the campaign on disk."""

    def __init__(self, live, save, name):
        self.save, self.name, self.actor = save, name, NAMES.index(name) + 1
        self.client = live.login(name, revision(files(save), self.actor))

    @property
    def rev(self):
        return revision(files(self.save), self.actor)

    def get(self, path="/arena", status=200, code=None):
        return expect(self.client.request(path), status, code).decode()

    def form(self, target, rev=None):
        return self.client.fields(self.rev if rev is None else rev, target=target)

    def post(self, op, form, status=200, code=None):
        return expect(self.client.request(PLAY + op, form), status, code).decode()

    def act(self, op, target, status=200, code=None):
        return self.post(op, self.form(target), status, code)


def revision(state, actor):
    return int(player(state[MEMBERS[actor-1]])[1].split()[1])


def turns(page):
    found = re.search(r"You have ([\d,]+) turns", page)
    require(found, "turns on the page")
    return int(found[1].replace(",", ""))


def standings(raw):
    """Mark, rating, wins, losses, draws, streak, best streak and best rating of each member."""
    require(raw[:4] == b"PRV1" and unpack_from("<Q", raw, 4)[0] == NOW, "arena record")
    at = HEAD + 1 + 4 + 4 + 8
    return [unpack_from(STANDING, raw, at + i * calcsize(STANDING)) for i in range(len(NAMES))]


def changed(before, after):
    return {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}


def pending(before, what, a, b, at, mail=0):
    """The shared record while a decision is being written. All four parts are fixed by its format."""
    raw = before.get(ARENA)
    if raw is None:
        # A record that nobody has used yet. Its first word follows from the group's birth.
        seed = ((NOW & 0xFFFFFFFF ^ 0x4152454E) * 1664525 + 1013904223) % 2**32
        raw = b"PRV1" + pack("<QB", NOW, len(NAMES))
        raw += b"".join(bytes([len(n)]) + n.encode() for n in NAMES) + b"\0"
        raw += pack("<IIQ", 0, seed, NOW) + pack(STANDING, 0, 1000, 0, 0, 0, 0, 0, 1000) * len(NAMES) + pack("<4I", 0, 0, 0, 0)
    require(raw[HEAD] == 0, "settled record")
    tail = pack("<Q4I", at, what, a, b, mail)
    for actor in (a, b):
        mine = before[MEMBERS[actor-1]]
        tail += pack("<I", len(mine)) + mine
    return raw[:HEAD] + b"\1" + raw[HEAD+1:] + tail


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


def recovered(app, before, after, record, order, at):
    count = 0
    for state in stops(before, after, record, order):
        with root(state) as save:
            # An hour passes before the restart. The decision keeps its own time.
            with server(app, save, at + HOUR, ("party",)):
                require(files(save) == after, "finished decision")
            with guard(save), server(app, save, at + HOUR):
                pass
        count += 1
    # A third version of a file, a missing one or a second unfinished decision stops the start.
    actor = order[0]
    other = next(key for key in MEMBERS if key not in order)
    outer, base = player(before[actor])
    spent = outer + patch(base, {0: int(base.split()[1]) + 1})
    letter = b"PRM1\1" + pack("<QB", NOW, len(NAMES)) + b"".join(bytes([len(n)]) + n.encode() + pack("<I", 0) for n in NAMES)
    letter += pack("<IQH", 0, NOW, 0) + pack("<IBBQ", 2, 1, 2, NOW) + pack("<H", 1) + b"x" + pack("<H", 1) + b"y"
    letter += pack("<I", len(before[MEMBERS[0]])) + before[MEMBERS[0]]
    whole = before | {ARENA: record}
    bad = [whole | {actor: spent}, {k: v for k, v in whole.items() if k != other},
           whole | {ARENA: record[:-1]}, whole | {ARENA: record + b"\0"}, whole | {MAIL: letter}]
    for state in bad:
        with root(state) as save:
            party.refused(app, save, ("party",)) if at == NOW else later(app, save, at)
    return count, len(bad)


def later(app, save, at):
    with replaced.object(party, "NOW", at):
        party.refused(app, save, ("party",))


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
            # Two copies of one challenge are paid once.
            form = a.form(2)
            start = Barrier(2, timeout=5)

            def submit(_):
                start.wait()
                return a.client.request(PLAY + "fight", form)

            with ThreadPoolExecutor(2) as workers:
                first, second = sorted(workers.map(submit, range(2)), key=lambda r: r[0])
            result = expect(first, 200).decode()
            expect(second, 409, "STALE_FORM")
            require("Arena Replay" in result and "Spent 500 turns" in result, "result")
            step(save, MEMBERS[:2], 0, 1, 2, NOW)
            with guard(save):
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
            shown = re.search(r'arena-read"><input type="hidden" name="csrf"[^>]*><input type="hidden" name="player"[^>]*>'
                              r'<input type="hidden" name="rev" value="(\d+)"', b.get("/arena/alerts"))
            require(shown, "alert form")
            campaigns = [before[key] for key in MEMBERS]
            for _ in range(2):
                b.post("read", b.client.fields(int(shown[1])))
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
            form = a.form(2)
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
        damaged(app, before, at)
    return done, before


def damaged(app, state, at):
    raw = state[ARENA]
    record = HEAD + 1 + 16
    cases = [raw[:4], raw[:-1], raw + b"\0", b"X" + raw[1:], raw[:HEAD] + b"\2" + raw[HEAD+1:], raw[:HEAD] + b"\1" + raw[HEAD+1:],
             raw[:5] + pack("<Q", NOW - 1)[1:] + raw[12:], raw.replace(b"Alder", b"Cedar", 1)]
    # An older revision, then newest change, mark, rating, totals and best rating of the first member.
    cases.append(raw[:HEAD+1] + bytes([raw[HEAD+1] - 1]) + raw[HEAD+2:])
    for at_byte in (HEAD + 9, record, record + 4, record + 8, record + 12, record + 28):
        cases.append(raw[:at_byte] + bytes([raw[at_byte] ^ 1]) + raw[at_byte+1:])
    for bad in cases:
        with root(state | {ARENA: bad}) as save:
            later(app, save, at)
    # Neither side of a finished decision can be put back alone.
    with root({k: v for k, v in state.items() if k != ARENA}) as save:
        later(app, save, at)
    with root(state | {MEMBERS[0]: START[MEMBERS[0]]}) as save:
        later(app, save, at)
    # An earlier clock than the record is refused too.
    with root(state) as save:
        later(app, save, at - 1)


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
        c.act("fight", 1, 400, "ARENA_LOCKED")
        a.act("fight", 3, 400, "TARGET_INSUFFICIENT_LEVEL")


def run(binary, assets):
    app = binary.resolve(), assets.resolve()
    town = walk(app)
    compatibility(app, town)
    done, last = play(app, town)
    totals = [recovered(app, *entry) for entry in done]
    digest = sha256()
    for name, raw in sorted(last.items()):
        digest.update(pack("<I", len(name)) + name.encode() + pack("<I", len(raw)) + raw)
    return dict(decisions=len(done), stops=sum(n for n, _ in totals), refusedStarts=sum(n for _, n in totals),
                fights=3, scouts=1, spars=1, races=1, lostReplies=1, saves_sha256=digest.hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    try:
        print(canonical(run(Path(sys.argv[1]), Path(sys.argv[2]))))
    except Exception as exc:
        # Even parser and helper exception messages may contain private bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        label = str(exc) if type(exc) is AssertionError else type(exc).__name__
        sys.exit("pvp_restart failed at lines " + ", ".join(lines) + ": " + label)
