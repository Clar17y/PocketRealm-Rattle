"""Run seasons in a private Linux party. Run with python3 -B season_restart.py BINARY ASSETS.

The host plans, starts, ends and merges a season from the command line. Three
members play in it over loopback HTTP with a fixed clock. Experience, mined ore
and gold are supplied between two starts. This driver keeps a season file of its
own and compares every byte after every step. A step is killed right after each
file that it puts in place. Never print responses, sessions, names of other
files or save bytes.
"""
from collections import Counter
from contextlib import contextmanager
import ctypes
from hashlib import sha256
import os
from pathlib import Path
import re
import select
from stat import S_IMODE
from struct import pack, unpack_from
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
from time import monotonic
from types import SimpleNamespace

from boss_restart import RESUME, clock
from chat_records import CHAT, announcements
from compare import stopped
import friend_restart as party
from friend_restart import A, B, C, NAMES, NOW, campaign, expect, frame, player, require
from hunt_restart import patch
from pvp_restart import main
import rotations_restart as rotations

GROUP, SEASONS, ARENA, ACCOUNTS = "realm.save", "seasons.save", "arena.save", "accounts.save"
MEMBERS = tuple(f"member-P{i:02}.save" for i in (1, 2, 3))
HOUR = 3_600_000
WEEK = 7 * 24 * HOUR
# The party begins on a Tuesday. This is the Monday after it, 00:00 UTC.
MONDAY = 1_700_438_400_000
END = MONDAY + WEEK + HOUR
# At midnight, a minute earlier, a world boss would appear and change one more file.
LATE = MONDAY + 2*WEEK + 60_000
LIMIT, PURSE = 65_536, 2_147_483_647
UPCOMING, ACTIVE, ENDED, ARCHIVED = range(4)
TIMES = ("created", "starts", "ends", "prepared", "activated", "ended", "evaluated", "archived")
# The crown categories that this story reaches, and the group of each of the 25.
MINING, LEVEL, XP, SKILLS = 9, 20, 21, 22
TRADES = range(6, 20)
GROUPS = [0]*4 + [1]*2 + [2]*4 + [3]*8 + [4]*2 + [5]*3 + [6]*2
PASSWORDS = party.enrolled(party.world())


def inside(number, name):
    return f"season-{number}/{name}"


# The files of a folder.

@contextmanager
def root(files, accounts=PASSWORDS):
    """A group in which everybody has an account. A name with a slash at its end is an empty folder."""
    with TemporaryDirectory() as directory:
        for name, raw in (files | {ACCOUNTS: accounts}).items():
            path = Path(directory).resolve() / name
            (path if name.endswith("/") else path.parent).mkdir(mode=0o700, exist_ok=True)
            if not name.endswith("/"):
                path.write_bytes(raw)
        yield Path(directory).resolve() / GROUP


def entries(save):
    found = {}
    for path in save.parent.rglob("*"):
        # Daily copies include their own historic season folders.
        if path.relative_to(save.parent).parts[0] == "copies" and path.name != "copies":
            continue
        st = path.lstat()
        if path.is_dir():
            require(S_IMODE(st.st_mode) == 0o700, "private folder")
        else:
            found[path.relative_to(save.parent).as_posix()] = (st.st_ino, st.st_mtime_ns, path.read_bytes())
    return found


def files(save):
    """Everything but the accounts and what a killed game had not put in place."""
    return {name: entry[2] for name, entry in entries(save).items() if name != ACCOUNTS and ".tmp." not in name}


@contextmanager
def guard(save):
    before = entries(save)
    yield
    require(entries(save) == before, "unrelated or refused write")


@contextmanager
def watched(save):
    """The files that the game puts in place, in their order. The kernel keeps each of them until it is read."""
    libc = ctypes.CDLL(None)
    fd = libc.inotify_init1(os.O_NONBLOCK)
    folders, names = {}, []
    for path in (save.parent, *save.parent.glob("season-*")):
        # Something was created here or moved to here.
        folders[libc.inotify_add_watch(fd, bytes(path), 0x100 | 0x80)] = "" if path == save.parent else path.name + "/"
    require(-1 not in folders, "watched folders")

    def read(wait=0):
        while select.select([fd], [], [], wait)[0]:
            raw, wait = os.read(fd, 65_536), 0
            while raw:
                watch, _, _, size = unpack_from("<iIII", raw)
                name, raw = raw[16:16+size].rstrip(b"\0").decode(), raw[16+size:]
                if not name.startswith("."):
                    names.append(folders[watch] + name)
        return names

    try:
        yield read
    finally:
        os.close(fd)


# The season file as this driver expects it.

def level(xp, least=1):
    """Level n needs min(10n, 100) n² experience."""
    return max([least, *(n for n in range(1, 200) if min(10*n, 100) * n**2 <= xp)])


def text(value):
    raw = value.encode()
    return pack("<H", len(raw)) + raw


def line(values):
    return pack("<I", sum(1 << c for c in values)) + b"".join(pack("<Q", values[c]) for c in sorted(values))


class Tally:
    """The values at the start of a week and all crowns of one realm."""

    def __init__(self):
        self.taken, self.base, self.crowns = 0, [{} for _ in NAMES], [Counter() for _ in NAMES]

    def encode(self):
        raw = pack("<Q", self.taken)
        for base, crowns in zip(self.base, self.crowns):
            raw += line(base) + bytes([len(crowns)])
            raw += b"".join(pack("<BI", 3*c + place, n) for (c, place), n in sorted(crowns.items()))
        return raw

    def week(self, rows, at):
        """Crowns for the three best gains of each category since the last values, then new values."""
        given = 0
        for c in range(25) if self.taken and at < self.taken + 2*WEEK else ():
            gains = sorted(((new[c] - old[c], i) for i, (new, old) in enumerate(zip(rows, self.base))
                            if c in new and c in old and new[c] > old[c]), reverse=True)
            for gain, i in gains[:5]:
                place = sum(more > gain for more, _ in gains)
                if place < 3:
                    self.crowns[i][c, place] += 1
                    given += 1
        self.taken, self.base = at, rows
        return given

    def groups(self, i):
        return [sum(n for (c, _), n in self.crowns[i].items() if GROUPS[c] == group) for group in range(7)]


class Book:
    def __init__(self):
        self.revision = self.updated = self.week = self.crowned = 0
        self.home, self.active, self.seasons = Tally(), [0]*len(NAMES), []

    def encode(self):
        raw = b"PRS1" + pack("<QB", NOW, len(NAMES)) + b"".join(bytes([len(n)]) + n.encode() for n in NAMES)
        raw += pack("<IQQI", self.revision, self.updated, self.week, self.crowned) + self.home.encode()
        raw += bytes([*self.active, len(self.seasons)])
        for s in self.seasons:
            raw += text(s.name) + bytes([s.status]) + pack("<8Q", *(getattr(s, key) for key in TIMES)) + bytes([len(s.tiers)])
            for category, first, last, title, gifts in s.tiers:
                raw += pack("<BII", category, first, last) + text(title) + bytes([len(gifts), *gifts])
            for seat in s.seats:
                raw += bytes([len(seat[0])]) + seat[0].encode() + pack("<Q", seat[1]) if seat else b"\0"
            raw += s.tally.encode() + b"".join(map(line, s.finals))
            raw += b"".join(b"\1" + pack("<IQQ", *row) if row else b"\0" for row in s.rows)
        return raw

    def write(self, at):
        self.revision, self.updated = self.revision + 1, at

    def create(self, name, starts, ends, at):
        times = dict.fromkeys(TIMES, 0) | dict(created=at, starts=starts, ends=ends)
        self.seasons.append(SimpleNamespace(name=name, status=UPCOMING, tiers=[], seats=[None]*len(NAMES), tally=Tally(),
                                            finals=[{} for _ in NAMES], rows=[None]*len(NAMES), **times))
        self.write(at)

    def new_week(self, state, at):
        """The first start of a week."""
        self.notices = {}
        def award(tally, scores, folder=""):
            old = [tally.groups(i) for i in range(len(NAMES))]
            count = tally.week(scores, at)
            for i, name in enumerate(MEMBERS):
                # Everyone earns these crowns in Forest Edge. Only the first
                # new achievement escapes the one-minute wait.
                new = tally.groups(i)
                first = next((131 + 3*g + n for g in range(7) for n, limit in enumerate((1, 3, 10))
                              if old[i][g] < limit <= new[g]), None)
                if first is not None:
                    self.notices[folder + name] = (folder + CHAT, (at, 2, (3, i+1, first, 0)))
            return count
        self.week = MONDAY + (at-MONDAY)//WEEK*WEEK
        self.crowned = award(self.home, [scores(state[name]) for name in MEMBERS])
        for number, s in enumerate(self.seasons, 1):
            if s.status == ACTIVE:
                self.crowned += award(s.tally, [scores(state[inside(number, name)]) if seat else {}
                                                for name, seat in zip(MEMBERS, s.seats)], inside(number, ""))
        if self.crowned:
            self.notices[SEASONS] = (CHAT, (at, 0, f"Weekly crowns awarded! {self.crowned} crowns earned this week."))
        self.write(at)

    def merge(self, number, i, state, at):
        s = self.seasons[number-1]
        xp = words(state[inside(number, MEMBERS[i])])[22]
        s.rows[i], self.active[i] = (level(xp), xp, at), 0
        self.home.crowns[i] += s.tally.crowns[i]
        s.tally.crowns[i] = Counter()
        self.write(at)


def words(raw):
    return [int(n) for n in player(raw)[1].split()[1:]]


def scores(raw, final=False):
    """One character on the boards. A week compares experience where the final boards show levels. Nobody here has hunted,
    fought or bet, so the other boards stay empty."""
    xp, mined = words(raw)[22], words(raw)[30]
    if final:
        return dict.fromkeys(TRADES, 1) | {MINING: level(mined), LEVEL: level(xp), XP: xp, SKILLS: 14 + level(mined)}
    return dict.fromkeys(TRADES, 0) | {MINING: mined, LEVEL: xp, XP: xp, SKILLS: mined}


def held(book, i):
    """How the save of a permanent character begins once it knows its crowns."""
    return b"PR38 %s " % " ".join(map(str, book.home.groups(i))).encode()


def supplied(raw, xp, mined, gold):
    """The same character with other experience, ore and gold."""
    outer, base = player(raw)
    return outer + patch(base, {0: max(2, words(raw)[0]), 21: gold, 22: xp, 23: 4 + level(xp), 30: mined, 33: level(mined) - 1})


# The host at the command line.

def run(app, save, at, *step, stop=None, lost=False):
    """One step while nobody plays, killed right after its nth file if wanted. Returns its answer and its files.

    The question before a merge has to warn if the rewards of the season would be lost.
    """
    asks = step[0] in ("activate", "end", "evaluate", "merge")
    with watched(save) as read, TemporaryFile() as answer:
        # A missing season exits before reading stdin. Have the answer ready
        # before launch so even that refusal cannot race a write to a pipe.
        if asks:
            answer.write(b"yes\n")
            answer.seek(0)
        with subprocess.Popen([app[0], save.parent, "--season", str(at), *map(str, step)], cwd=save.parent, env={},
                              stdin=answer, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            end = monotonic() + party.SLOW
            try:
                while proc.poll() is None:
                    require(monotonic() < end, "a step in time")
                    if len(read(0.02)) >= (stop or 1_000):
                        proc.kill()
                said, why = proc.communicate(timeout=30)
            finally:
                proc.kill()
        asked = why.startswith(b"Confirm ")
        require(asked or not (lost or asks and proc.returncode == 0), "a question before the step")
        if asked:
            prompt, _, why = why.partition(b"\n")
            require(prompt.startswith(f"Confirm {step[0]} season {step[1]} ".encode()) and
                    (step[0] != "merge" or b"permanent realm" in prompt), "the selected season and action")
            require((b"lost for good" in prompt) == lost, "a warning about rewards")
        return proc.returncode, said.decode(), why.decode(), read()


class Story:
    """The files of a group and the season file that belongs to them."""

    def __init__(self, app):
        self.app, self.book, self.steps, self.stops, self.refusals = app, Book(), 0, 0, 0
        self.lost, self.streams = 0, {}
        self.state = {GROUP: party.world(), **{key: campaign(name) for key, name in zip(MEMBERS, NAMES)}}

    def start(self, save, at):
        require(run(self.app, save, at, "list")[0] == 0, "another start")
        return files(save)

    def finish(self, save, at, later, *step):
        """The next start, and the same step again if that was not enough, end with these files.

        They are those of a step without a stop. Only news about a week can be missing: the notice about its crowns, and
        announcements of achievements that a character file already holds.
        """
        if self.start(save, at) != later:
            require(run(self.app, save, at, *step)[0] == 0, "the same step again")
        require(files(save) == later, "the same files after a stop")
        with guard(save):
            self.start(save, at)
        self.stops += 1

    def news(self, writes):
        """A restart announces only awards whose character files still need writing."""
        streams = {path: list(rows) for path, rows in self.streams.items()}
        for path in writes:
            if path in self.book.notices:
                channel, row = self.book.notices[path]
                streams.setdefault(channel, []).append(row)
        return streams

    @staticmethod
    def chats(streams):
        return {path: announcements(rows)[CHAT] for path, rows in streams.items()}

    def host(self, at, *step, said, wrote):
        weekly = step == ("list",) and self.book.crowned
        if weekly:
            streams = self.news(wrote)
            changes = {name for name, _ in self.book.notices.values()}
            # Local news precedes the permanent realm, which holds World.
            wrote = wrote + sorted(changes, reverse=True)
        with root(self.state) as save:
            require(run(self.app, save, at, *step) == (0, said, "", wrote), "answer and files of a step")
            after = files(save)
            later = self.start(save, at)
        if weekly:
            require({k: v for k, v in after.items() if k.split("/")[-1] == CHAT} == self.chats(streams),
                    "weekly news in both realms")
        require(after[SEASONS] == self.book.encode(), "season file")
        # A new folder stands for all files in it.
        require({k for k in after if after[k] != self.state.get(k)} == {k for k in after if {k, k.split("/")[0]} & set(wrote)}, "changed files")
        for k in range(1, len(wrote) + 1):
            for _ in range(50):
                with root(self.state) as save:
                    # On a busy machine a second file can be there before the game ends.
                    if len(run(self.app, save, at, *step, stop=k)[3]) == k:
                        expected = later
                        if weekly:
                            # The crown decision is durable from the first write.
                            # The optional news may be lost up to its own replacement.
                            recovered = self.news(wrote[k:])
                            for path in changes.intersection(wrote[:k]):
                                recovered[path] = streams[path]
                            expected = {key: data for key, data in later.items() if key not in changes} | self.chats(recovered)
                        self.finish(save, at, expected, *step)
                        self.lost += expected != later
                        break
            else:
                raise AssertionError("no stop between two files")
        if weekly:
            self.streams = streams
        self.state = after
        self.steps += 1

    def refuse(self, at, *rows):
        with root(self.state) as save, guard(save):
            for *step, reason in rows:
                require(run(self.app, save, at, *step) == (1, "", stopped(reason), []), "refused step")
                self.refusals += 1

    @contextmanager
    def server(self, at):
        """The members play. The driver goes on with the files that they leave."""
        with root(self.state) as save:
            with clock(at), party.server(self.app, save, RESUME, known=NAMES) as live:
                yield live, save
            self.state = files(save)
        require(self.state[SEASONS] == self.book.encode(), "season file after the web")


# The members at their browsers.

class Seat:
    """One browser. The address after a sign-in, a join or a switch names the character."""

    def __init__(self, live, member):
        self.port = live.port
        self.follow(live.submit("/login", name=member, password=party.PASSWORD))

    def follow(self, moved):
        require(moved[0] == 303 and not moved[2], "empty redirect to the character")
        scope, cookie = party.session(moved[1])
        self.name = moved[1]["Location"].removeprefix(scope + "c/").removesuffix("/")
        self.client = party.Client(self.port, self.name, scope, cookie, None)
        self.client.csrf = re.search(rf'name="csrf" value="({party.HEX})"', self.get("/"))[1]

    def get(self, path, status=200, code=None):
        return expect(self.client.request(path), status, code).decode()

    def send(self, path, rev=None, **values):
        """A form with the revision of the page, unless another one is named."""
        rev = re.search(r"<span>Save (\d+)</span>", self.get("/"))[1] if rev is None else rev
        return self.client.request("/play/" + path, self.client.fields(rev, **values))

    def act(self, path, status=200, code=None, **values):
        return expect(self.send(path, **values), status, code).decode()

    def turn(self, path, **values):
        self.follow(self.send(path, **values))


def changed(before, save):
    after = files(save)
    return {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}


def planned(story):
    """The life of a season up to its first day. The steps have one order."""
    book, host = story.book, story.host
    story.refuse(NOW, *((step, 1, "There is no such season or reward") for step in ("prepare", "activate", "end", "evaluate", "merge")))
    with root(story.state) as save, guard(save):
        require(run(story.app, save, NOW, "list") == (0, "No seasons yet.\n", "", []), "a group without seasons")
    wrong = "Use a name of 1 to 64 characters, not only spaces, and two dates such as 2026-01-05 or 2026-01-05T18:00"
    story.refuse(NOW, *(("create", name, start, "2023-12-14", wrong) for name, start in
                        (("", "2023-11-14"), ("x"*65, "2023-11-14"), ("Frost", "2023-11-31"), ("Frost", "14.11.2023"))))
    book.create("Frost", 1_699_920_000_000, 1_702_576_800_000, NOW)
    host(NOW, "create", "Frost", "2023-11-14", "2023-12-14T18:00", said="Season 1 created\n", wrote=[SEASONS])
    # The next step finds a group that has a season file, but no values of this week.
    s = book.seasons[0]
    for i, (tier, words_) in enumerate((((XP, 1, 1, "Frost Crown", (32, 13)), ("character_xp", 1, 1, "Frost Crown", 32, 13)),
                                        ((MINING, 2, 3, "", (13,)), ("skill_mining", 2, 3, "", 13)),
                                        ((XP, 1, 50, "Mistake", ()), ("character_xp", 1, 50, "Mistake")))):
        if i == 0:
            book.new_week(story.state, NOW)
        s.tiers.append(tier)
        book.write(NOW)
        host(NOW, "reward", 1, *words_, said="Reward added\n", wrote=[SEASONS]*(2 if i == 0 else 1))
    s.tiers.pop()
    book.write(NOW)
    host(NOW, "unreward", 1, 3, said="Reward removed\n", wrote=[SEASONS])
    wrong = "Use a category, first and last place, a title of up to 64 characters and up to 8 different achievements"
    story.refuse(NOW, ("activate", 1, "Prepare the season before you activate it"), ("end", 1, "Season is not active"),
                 ("evaluate", 1, "Season must be ended first"), ("merge", 1, "Season must be ended first"),
                 ("unreward", 1, 3, "There is no such season or reward"), ("reward", 2, "character_xp", 1, 1, "x", "There is no such season or reward"),
                 ("reward", 1, "gold", 1, 1, "x", wrong), ("reward", 1, "character_xp", 2, 1, "x", wrong),
                 ("reward", 1, "character_xp", 0, 1, "x", wrong), ("reward", 1, "character_xp", 1, 1, "x", 13, 13, wrong))
    # Once the realm is made in one go, and once in a folder whose first file was cut off.
    s.prepared = NOW
    book.write(NOW)
    before = story.state
    births = {inside(1, name): before[name] for name in (GROUP, *MEMBERS)}
    host(NOW, "prepare", 1, said="Season prepared\n", wrote=["season-1", SEASONS])
    require(story.state == before | {SEASONS: book.encode()} | births, "an empty realm with the same members")
    after, story.state = story.state, before | {inside(1, "notes"): b"kept"}
    story.refuse(NOW, ("prepare", 1, "DIRECTORY_NOT_EMPTY"))
    story.state = before | {inside(1, ".realm.save.tmp.7.0"): b"PR"}
    host(NOW, "prepare", 1, said="Season prepared\n", wrote=[*births, inside(1, GROUP), SEASONS])
    require(story.state == after, "the same realm in a folder that was there")
    story.refuse(NOW, ("prepare", 1, "The season is already prepared"))
    s.status, s.activated = ACTIVE, NOW
    book.write(NOW)
    host(NOW, "activate", 1, said="Season activated\n", wrote=[SEASONS])
    story.refuse(NOW, ("activate", 1, "Season must be upcoming"), ("prepare", 1, "Season must be upcoming"),
                 ("reward", 1, "character_xp", 1, 1, "x", "Season must be upcoming"), ("unreward", 1, 1, "Season must be upcoming"),
                 ("merge", 1, "Season must be ended first"))


def joined(story):
    """Two members join. Names, forms and sessions follow the character that they play."""
    book, s, at = story.book, story.book.seasons[0], NOW + HOUR
    with story.server(at) as (live, save):
        a, b, c = (Seat(live, name) for name in NAMES)
        other = Seat(live, A)
        require([seat.name for seat in (a, b, c)] == list(NAMES), "permanent characters first")
        require("Seasonal Realm: Frost is live." in a.get("/") and "Frost is live" in a.get("/seasons"), "invitation")
        # A long template makes it possible to fill this file later.
        b.act("template-new", name="Long", **rotations.slot(2, 3, effect="x", then=1))
        with guard(save):
            for name, message in (("ab", "Seasonal name must be at least 3 characters."), ("Mo ss", "Use 3–32 letters"), ("x"*33, "Use 3–32 letters")):
                require(message in a.act("season-join", 400, rev=1, name=name), "refused name")
            for rev in (0, 2):
                a.act("season-join", 409, "STALE_FORM", rev=rev, name="Moss")
            a.act("season-switch", 409, "STALE_FORM", rev=1, season=0)
            for number in (1, 2):
                a.act("season-switch", 404, rev=0, season=number)
            require(run(story.app, save, at, "list")[1:3] == ("", stopped("save directory is already locked by another owner")),
                    "no step beside a running game")
        before = files(save)
        for i, (seat, name) in enumerate(((a, "Moss"), (b, "Fern"))):
            alone = files(save)
            if i:
                with guard(save):
                    require("Username already taken" in seat.act("season-join", 409, rev=1, name="Moss"), "taken name")
            old = seat.client
            seat.turn("season-join", rev=1, name=name)
            s.seats[i], book.active[i] = (name, at), 1
            book.write(at)
            require(seat.name == name and changed(alone, save) == {SEASONS, inside(1, MEMBERS[i])}, "a character of its own")
            require(files(save)[SEASONS] == book.encode(), "seat in the season file")
            expect(old.request("/"), 403)
        with guard(save):
            expect(other.client.request("/"), 403)
            a.act("season-join", 409, "SEASON_CHARACTER_EXISTS", rev=1, name="Other")
            # The address of the character before leads on, but its forms do not count.
            scope = a.client.base.removesuffix("/c/Moss")
            for old in ("/c/Alder/", "/c/Alder/map"):
                moved = frame(live.port, scope + old, cookie=a.client.cookie)
                require(moved[0] == 303 and moved[1]["Location"] == a.client.base + "/", "way to the new character")
            form = dict(a.client.fields(1), player=A, node=0, turns=30)
            for path in (scope + "/c/Alder/play/gather", scope + "/c/Fern/play/gather"):
                expect(frame(live.port, path, form, cookie=a.client.cookie), 403)
        for seat, i in ((a, 0), (b, 1), (c, 2)):
            alone = files(save)
            seat.act("gather", node=0, turns=30*(i+1))
            require(changed(alone, save) == {inside(1, MEMBERS[i]) if i < 2 else MEMBERS[i]}, "only the character in play")
        # Back and forth. Every change signs out the pages of the other character.
        for number, name in ((0, A), (1, "Moss")):
            old = a.client
            a.turn("season-switch", rev=1-number, season=number)
            book.active[0] = number
            book.write(at)
            require(a.name == name, "chosen character")
            expect(old.request("/"), 403)
        board = a.get("/leaderboard")
        require('id="rank-metric">PvP Rating<' in board and "/leaderboard/pvp_rating/party/top/realm/1" in board,
                "member entry in the current realm")
        level = a.get("/leaderboard/character_level/party/top")
        require("Alder" not in level and "Moss" in level, "boards of the own realm first")
    # A stop between the seat and the birth of its character.
    with root(before) as twin:
        with clock(at), party.server(story.app, twin, RESUME, known=NAMES) as live:
            Seat(live, A).turn("season-join", rev=1, name="Moss")
        whole = files(twin)
    for _ in range(50):
        with root(before) as save:
            with clock(at), watched(save) as read, party.server(story.app, save, RESUME, known=NAMES) as live:
                a = Seat(live, A)
                require(read() == ["copies"], "only the copy of the day before the seat")
                a.client.request("/play/season-join", a.client.fields(1, name="Moss"), abandon=True)
                end = monotonic() + party.SLOW
                while len(read(0.02)) == 1:
                    require(live.proc.poll() is None and monotonic() < end, "a running game that writes the seat")
                live.proc.kill()
                live.proc.wait(timeout=5)
                wrote = read()[1:]
            require(wrote[0] == SEASONS, "the seat is the first file")
            if len(wrote) == 1:
                story.finish(save, at, whole)
                break
    else:
        raise AssertionError("no stop between two files")


def contested(story):
    """Two weeks with crowns in both realms."""
    book, state = story.book, story.state
    fern, moss = inside(1, MEMBERS[1]), inside(1, MEMBERS[0])
    # Two equal gains share the second place. The season has no values of the week before.
    state |= {MEMBERS[0]: supplied(state[MEMBERS[0]], 300, 100, 1_000), MEMBERS[1]: supplied(state[MEMBERS[1]], 300, 0, 0),
              MEMBERS[2]: supplied(state[MEMBERS[2]], 500, 640, 0)}
    book.new_week(state, MONDAY)
    require(book.crowned == 10 and [book.home.groups(i) for i in range(3)] ==
            [[0, 0, 1, 0, 0, 3, 0], [0, 0, 0, 0, 0, 2, 0], [0, 0, 1, 0, 0, 3, 0]], "crowns of the first week")
    story.host(MONDAY, "list", said=listed(story), wrote=[SEASONS, *MEMBERS])
    state = story.state
    for i, name in enumerate(MEMBERS):
        require(held(book, i) in state[name], "crowns of a character")
    state |= {moss: supplied(state[moss], 9_000, 90, 41), fern: supplied(state[fern], 4_000, 60, 7),
              MEMBERS[2]: supplied(state[MEMBERS[2]], 700, 640, 0)}
    book.new_week(state, MONDAY + WEEK)
    story.host(MONDAY + WEEK, "list", said=listed(story), wrote=[SEASONS, moss, fern, MEMBERS[2]])


def listed(story):
    s = story.book.seasons[0]
    state = ("upcoming", "active", "ended", "archived")[s.status]
    count = sum(map(bool, s.seats))
    return (f"Season 1: Frost · {state}, prepared · 2023-11-14 00:00:00 UTC to 2023-12-14 18:00:00 UTC · {count} character{'' if count == 1 else 's'}\n"
            "  Reward 1: character_xp · places 1 to 1 · Frost Crown · achievements [32, 13]\n"
            "  Reward 2: skill_mining · places 2 to 3 ·  · achievements [13]\n")


def watching(story):
    """What members and visitors see of crowns and boards. Looking writes nothing."""
    book, s = story.book, story.book.seasons[0]
    holders = [(name, book.home.crowns[i]) for i, name in enumerate(NAMES)]
    holders += [(seat[0], s.tally.crowns[i]) for i, seat in enumerate(s.seats) if seat]
    expected = []
    for name, crowns in holders:
        medals = [sum(n for (_, place), n in crowns.items() if place == medal) for medal in range(3)]
        expected.append((-sum(medals), *(-n for n in medals), name))
    expected = [(name, *map(str, (-gold, -silver, -bronze))) for _, gold, silver, bronze, name in sorted(expected)]
    with story.server(MONDAY + WEEK + 1) as (live, save), guard(save):
        a, c = Seat(live, A), Seat(live, C)
        scope = a.client.base.removesuffix("c/Moss")
        for page in (c.get("/crowns"), expect(frame(live.port, "/rankings/crowns"), 200).decode()):
            require(re.findall(r"<bdi>(\w+)</bdi>.*?<b>G (\d+)</b><b>S (\d+)</b><b>B (\d+)</b>", page, re.S) == expected, "order of the collectors")
        boards = {0: ("Cedar", "Briar", "Alder"), 1: ("Moss", "Fern")}
        for number, names in boards.items():
            path = f"leaderboard/character_xp/party/top/realm/{number}"
            for page in (a.get("/" + path), c.get("/" + path), expect(frame(live.port, "/rankings/" + path), 200).decode()):
                require(tuple(re.findall(r"<article data-place.*?<bdi>(\w+)</bdi>", page, re.S)) == names, "board of one realm")
        for path in (scope, "/rankings", "/rankings/weekly", "/rankings/hall-of-fame"):
            reply = frame(live.port, path)
            require("Set-Cookie" not in reply[1] and b"/play/" not in expect(reply, 200), "a page for visitors")
        for path in ("/rankings/crowns/me", "/rankings/leaderboard/character_xp/friends/top", "/rankings/leaderboard/character_xp/party/top/realm/2"):
            expect(frame(live.port, path), 404)
        expect(frame(live.port, a.client.base + "/"), 403)


def fought(story):
    """The Arena of a season leaves the permanent realm alone. This part ends beside the story."""
    keys = [inside(1, name) for name in MEMBERS]
    before = story.state | {key: supplied(story.state[key], 14_400, 60, 0) for key in keys[:2]}
    aside = Story(story.app)
    aside.book, aside.state = story.book, before
    with aside.server(MONDAY + WEEK) as (live, save):
        a, b, c = (Seat(live, name) for name in NAMES)
        a.act("travel", destination=0)
        with guard(save):
            for path in ("arena-fight", "arena-scout"):
                a.act(path, 404, target=3)
            for path in ("/arena/spar/2", "/arena/spar/3"):
                a.get(path, 404)
        a.act("arena-fight", target=2)
        require(changed(before, save) == {inside(1, ARENA), *keys[:2]}, "a fight inside the season")
        after = files(save)
        require("Alerts (1)" in b.get("/arena") and "Alerts (1)" not in c.get("/arena"), "news of the season")
    with aside.server(MONDAY + WEEK) as (live, save), guard(save):
        require("Alerts (1)" in Seat(live, B).get("/arena"), "news after a restart")
    require(aside.state == after, "a fight after a restart")


def ended(story):
    """The boards of the last moment stay. The characters are frozen."""
    book, s = story.book, story.book.seasons[0]
    s.status, s.ended = ENDED, END
    s.finals = [scores(story.state[inside(1, name)], final=True) if seat else {} for name, seat in zip(MEMBERS, s.seats)]
    book.write(END)
    story.host(END, "end", 1, said="Season ended. Run evaluate first to give out its rewards, then merge.\n", wrote=[SEASONS])
    story.refuse(END, ("end", 1, "Season is not active"), ("activate", 1, "Season must be upcoming"))
    with story.server(END) as (live, save):
        a, b = Seat(live, A), Seat(live, B)
        with guard(save):
            require("frozen pending merge" in a.get("/seasons"), "frozen character")
            for path, values in (("gather", dict(node=0, turns=30)), ("travel", dict(destination=0)), ("arena-fight", dict(target=2)),
                                 ("craft", dict(recipe=0, quantity=1))):
                a.act(path, 403, "SEASON_ENDED", **values)
            require("Final boards" in b.get("/seasons/1") and "No hall of fame entries" in b.get("/hall-of-fame/1"), "final boards")
        # The way home stays open. There is none back.
        a.turn("season-switch", rev=1, season=0)
        book.active[0] = 0
        book.write(END)
        with guard(save):
            a.act("season-switch", 400, "SEASON_CHARACTER_UNPLAYABLE", rev=0, season=1)


def hasty(story):
    """A merge before the evaluation is possible after a warning. Then nobody can get the rewards any more."""
    with root(story.state) as save:
        require(run(story.app, save, END, "merge", 1, lost=True)[:3] == (0, "Merge complete. Merged: 2\n", ""), "a merge without rewards")
        with guard(save):
            require(run(story.app, save, END, "evaluate", 1) == (1, "", stopped("This season is already archived"), []), "too late for rewards")


def rewarded(story):
    """The hall of fame and its rewards. A full file gets them once it has room again."""
    book, s, state = story.book, story.book.seasons[0], story.state
    said = "Rewards evaluated. Hall of fame entries: 2\n"
    s.evaluated = END
    book.write(END)
    full = filled(state[MEMBERS[1]])
    with root(state | {MEMBERS[1]: full}) as save:
        require(run(story.app, save, END, "evaluate", 1) == (0, said, "", [SEASONS, MEMBERS[0]]), "a full file waits")
        require(files(save)[MEMBERS[1]] == full, "an unchanged full file")
        save.with_name(MEMBERS[1]).write_bytes(state[MEMBERS[1]])
        require(run(story.app, save, END, "list")[3] == [MEMBERS[1]], "its reward comes later")
        late = files(save)
    story.host(END, "evaluate", 1, said=said, wrote=[SEASONS, MEMBERS[0], MEMBERS[1]])
    require(story.state == late, "the same reward later")
    # A second evaluation gives nothing twice.
    book.write(END)
    story.host(END, "evaluate", 1, said=said, wrote=[SEASONS])
    with story.server(END) as (live, save):
        a = Seat(live, A)
        hall = re.findall(r'data-category="(\w+)".*?data-place="(\d)" data-value="(\d+)".*?<bdi>(\w+)</bdi>', a.get("/hall-of-fame"), re.S)
        require(hall == [("character_xp", "1", "9000", "Moss"), ("skill_mining", "2", "1", "Fern")], "hall of fame")
        points = words(files(save)[MEMBERS[0]])[23]
        a.act("achievement-claim", achievement=32)
        require(words(files(save)[MEMBERS[0]])[23] == points + 1, "claimed reward")
        with guard(save):
            require(a.send("achievement-claim", achievement=32)[0] >= 400, "one claim")


def filled(raw):
    """The same campaign with less than three free bytes. Each letter of its template takes two."""
    head, tail = raw.split(b" 2 3 0 0 78 1 ")
    full = head + b" 2 3 0 0 78" + b"78"*((LIMIT-len(raw))//2) + b" 1 " + tail
    require(LIMIT - 2 < len(full) <= LIMIT, "full file")
    return full


def merged(story):
    """Everything that was earned comes home once. One full purse and one full file hold up nobody else."""
    book, s, state = story.book, story.book.seasons[0], story.state
    failed = "Merged: 1. Not merged: 1. Run merge again.\nBriar: {}\n"
    home, away = words(state[MEMBERS[0]]), words(state[inside(1, MEMBERS[0])])
    book.merge(1, 0, state, END)
    with root(state | {MEMBERS[1]: filled(state[MEMBERS[1]])}) as save:
        require(run(story.app, save, END, "merge", 1)[:3] == (0, failed.format("The character save is full."), ""), "a full file stays")
        require(files(save)[SEASONS] == book.encode(), "the others come home")
    xp, mined, gold = words(state[MEMBERS[1]])[22], words(state[MEMBERS[1]])[30], words(state[MEMBERS[1]])[21]
    state[MEMBERS[1]] = supplied(state[MEMBERS[1]], xp, mined, PURSE)
    story.host(END, "merge", 1, said=failed.format("The combined gold exceeds the limit."), wrote=[MEMBERS[0], SEASONS])
    for actor, state in ((0, story.state), (1, None)):
        if actor:
            home, away = words(story.state[MEMBERS[1]]), words(story.state[inside(1, MEMBERS[1])])
            home[21] = gold
            story.state[MEMBERS[1]] = supplied(story.state[MEMBERS[1]], xp, mined, gold)
            book.merge(1, 1, story.state, END)
            s.status, s.archived, s.tally = ARCHIVED, END, Tally()
            book.write(END)
            story.host(END, "merge", 1, said="Merge complete. Merged: 1\n", wrote=[MEMBERS[1], SEASONS, SEASONS])
        now = words(story.state[MEMBERS[actor]])
        require([now[i] for i in (21, 22, 30)] == [home[i] + away[i] for i in (21, 22, 30)], "sums of gold and experience")
        require(now[23] - home[23] == level(now[22]) - level(home[22]) and now[33] == level(now[30]) - 1, "levels follow")
        require(held(book, actor) in story.state[MEMBERS[actor]], "crowns come home")
    story.refuse(END, *((step, 1, "This season is already archived") for step in ("merge", "evaluate", "end")))
    with story.server(END) as (live, save), guard(save):
        a, b = Seat(live, A), Seat(live, B)
        require((a.name, b.name) == (A, B), "permanent characters again")
        require("Archived" in a.get("/seasons") and "Moss" in a.get("/seasons"), "season archive")
        moved = frame(live.port, a.client.base.replace("Alder", "Moss") + "/", cookie=a.client.cookie)
        require(moved[0] == 303 and moved[1]["Location"] == a.client.base + "/", "the old name leads home")


def missed(story):
    """Values count for less than fourteen days. Later the gains since then are lost, as in the original."""
    book, state = story.book, story.state
    book.new_week(state, LATE)
    story.host(LATE, "list", said=listed(story), wrote=[SEASONS, MEMBERS[0], MEMBERS[1]])
    state = story.state
    state[MEMBERS[2]] = supplied(state[MEMBERS[2]], 900, 700, 0)
    kept, raw = book.encode(), dict(state)
    with root(state) as save:
        require(run(story.app, save, LATE + 2*WEEK - 1, "list")[3] == [SEASONS, MEMBERS[2], CHAT], "crowns after nearly two weeks")
    require(book.encode() == kept and state == raw, "a look aside")
    book.new_week(state, LATE + 2*WEEK)
    require(book.crowned == 0, "nothing after two weeks")
    story.host(LATE + 2*WEEK, "list", said=listed(story), wrote=[SEASONS])


def again(story):
    """A later season has new names and a folder of its own."""
    book, at = story.book, LATE + 2*WEEK
    book.create("Thaw", 1_704_067_200_000, 1_706_745_600_000, at)
    story.host(at, "create", "Thaw", "2024-01-01", "2024-02-01", said="Season 2 created\n", wrote=[SEASONS])
    s = book.seasons[1]
    s.prepared = at
    book.write(at)
    story.host(at, "prepare", 2, said="Season prepared\n", wrote=["season-2", SEASONS])
    s.status, s.activated = ACTIVE, at
    book.write(at)
    story.host(at, "activate", 2, said="Season activated\n", wrote=[SEASONS])
    book.create("Next", 1_704_067_200_000, 1_706_745_600_000, at)
    story.host(at, "create", "Next", "2024-01-01", "2024-02-01", said="Season 3 created\n", wrote=[SEASONS])
    book.seasons[2].prepared = at
    book.write(at)
    story.host(at, "prepare", 3, said="Season prepared\n", wrote=["season-3", SEASONS])
    story.refuse(at, ("activate", 3, "Another season is already active"))
    with story.server(at) as (live, save):
        c = Seat(live, C)
        c.turn("season-join", rev=2, name="Moss")
        s.seats[2], book.active[2] = ("Moss", at), 2
        book.write(at)
        c.act("gather", node=0, turns=30)


def damaged(story):
    """Changed, lost and foreign files. The game says why it does not start and writes nothing."""
    app, state, at = story.app, story.state, LATE + 2*WEEK
    raw = state[SEASONS]
    names = 4 + 8 + 1 + sum(1 + len(name) for name in NAMES)
    broken = [raw[:cut] for cut in (3, 12, names, names + 23, len(raw) - 1)] + [raw + b"\0", b"X" + raw[1:]]
    # The birth of the group, a name, no revision, no Monday, a season that nobody can play and a wrong state.
    for offset, new in ((4, b"\1"), (14, b"B"), (names, bytes(4)), (names + 12, b"\1")):
        broken.append(raw[:offset] + new + raw[offset+len(new):])
    for old, new in ((b"\0\0\2\3\5\0Frost\3", b"\0\0\3\3\5\0Frost\3"), (b"\5\0Frost\3", b"\5\0Frost\4"), (b"\5\0Frost\3", b"\5\0Frost\2")):
        require(raw.count(old) == 1, "one place to change")
        broken.append(raw.replace(old, new))
    cases = [(state | {SEASONS: bad}, at, "INVALID_SAVE") for bad in broken]
    cases += [(state, at - 1, "CLOCK_RANGE"), (state | {SEASONS: bytes(8_000_001)}, at, "save file exceeds maximum size"),
              (state | {SEASONS: b""}, at, "save file is empty"),
              ({k: v for k, v in state.items() if k != SEASONS}, at, "SAVE_CONFLICT"),
              (state | {MEMBERS[0]: supplied(campaign(A), 300, 100, 0)}, at, "SAVE_CONFLICT"),
              ({k: v for k, v in state.items() if not k.startswith("season-2/")}, at, "season directory does not exist"),
              ({k: v for k, v in state.items() if k != inside(2, MEMBERS[0])}, at, "ROSTER_MISMATCH"),
              (state | {inside(2, "mail.save"): b"x"}, at, "INVALID_SAVE")]
    for files_, now, reason in cases:
        with root(files_) as save, guard(save):
            require(run(app, save, now, "list") == (1, "", stopped(reason), []), "refused start")
    # Nobody needs the folder of a season that is over.
    with root({k: v for k, v in state.items() if not k.startswith("season-1/")}) as save, guard(save):
        require(run(app, save, at, "list")[0] == 0, "a season that is over")
    return len(cases)


def untouched(app):
    """A group without a season keeps its files, also in a new week."""
    story = Story(app)
    with root(story.state) as save, guard(save):
        for at in (NOW, MONDAY, MONDAY + WEEK):
            with clock(at), party.server(app, save, RESUME, known=NAMES) as live:
                a = Seat(live, A)
                require("The host has not planned a season yet." in a.get("/seasons"), "no season")
                a.act("season-join", 400, "NO_ACTIVE_SEASON", rev=0, name="Moss")


def play(app):
    untouched(app)
    story = Story(app)
    planned(story)
    joined(story)
    contested(story)
    watching(story)
    fought(story)
    ended(story)
    hasty(story)
    rewarded(story)
    merged(story)
    missed(story)
    again(story)
    broken = damaged(story)
    digest = sha256()
    for name, raw in sorted(story.state.items()):
        digest.update(pack("<I", len(name)) + name.encode() + pack("<I", len(raw)) + raw)
    return dict(seasons=len(story.book.seasons), steps=story.steps, stops=story.stops, lostNotices=story.lost,
                refusedSteps=story.refusals, damaged=broken, merged=2, revisions=story.book.revision,
                crowns=sum(sum(c.values()) for c in story.book.home.crowns), saves_sha256=digest.hexdigest())


if __name__ == "__main__":
    main(play, __file__)
