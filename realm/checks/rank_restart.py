"""Independent private standings. Run python3 -B rank_restart.py --reference-only
or, on Linux, supply BINARY ASSETS. Only newly created temporary games are used.

The small party starts at birth. Three players at different levels and the larger
roster, including old kills, earned honors and training, are supplied. Neither HTTP
nor decoded saves feed the forecast.
"""
from collections import Counter
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
import sys
from typing import NamedTuple

import friend_restart as party
import mail_restart as mail
from artisan_restart import ledger, starter_path
from badge_restart import NONE, TITLE, envelope
from compare import server as solo
from friend_restart import NOW, expect, require
from journey_bench import level
from outfit_restart import base_fields
from styles_restart import practice


ROOT = "/leaderboard"
SKILLS = ("melee ranged magic mining foraging woodcutting refining tanning weaving "
          "weaponsmithing armorsmithing leatherworking tailoring alchemy").split()
SLUGS = ["character_level", "character_xp", "total_skill_level",
         *("skill_" + s for s in SKILLS), "total_kills", "pvp_rating"]
LABELS = ["Character Level", "Total XP", "Total Skill Level",
          *(s.capitalize() for s in SKILLS), "Total Kills", "PvP Rating"]
# World bosses, the casino and the Arena added categories later. Their own checks cover the other scores.
LINKS = dict(zip(SLUGS, LABELS)) | {
    "boss_damage": "Boss Damage",
    "casino_profit": "Casino Profit",
    "casino_wagered": "Total Wagered",
    "pvp_wins": "PvP Wins",
    "pvp_best_rating": "Best Rating",
    "pvp_win_streak": "Win Streak",
}
# The lists of guilds have neither friends nor an own place.
GUILDS = {"guild_level": "Guild Level", "guild_renown": "Renown", "guild_members": "Member Count"}
LEVEL, XP, SUM, KILLS, RATING = 0, 1, 2, 17, 18
# The rankings open with this board.
ENTRY = ROOT + "/pvp_rating/party/top"
A, B, C = 1, 2, 3
LARGE = tuple(f"Ember_{i:02}" for i in range(26, 0, -1))
LEADER = len(LARGE)
HONOR = "The Warrior"
GOLD = 87_654_321
REVISION = 2_000_000
TALLY = 2**32 + 148
GATHER, FIGHT = "/play/gather", "/play/fight"


class Profile(NamedTuple):
    name: str
    xp: int = 0
    skills: tuple = (1,) * 15
    kills: int | None = None
    title: str = ""

    def scores(self):
        # Nobody here has fought in the Arena. Level 10 opens it with a rating of 1000.
        rating = 1000 if level(self.xp) >= 10 else None
        return (level(self.xp), self.xp, sum(self.skills), *self.skills[:-1], self.kills, rating)


class Row(NamedTuple):
    place: int
    name: str
    title: str
    level: int
    score: int


class View(NamedTuple):
    actor: int
    metric: int
    scope: str
    window: str
    total: int
    rank: int
    score: int
    rows: tuple
    hidden: tuple

    def path(self):
        return f"{ROOT}/{SLUGS[self.metric]}/{self.scope}/{self.window}"


def forecast(players, edges, actor, metric, scope="party", window="top"):
    friends, blocked = {actor}, set()
    for _, sender, recipient, kind in edges:
        pair = {sender, recipient}
        if actor in pair and kind in (2, 3):
            (friends if kind == 2 else blocked).update(pair - {actor})
    scores = []
    for i, player in enumerate(players, 1):
        value = player.scores()[metric]
        if value is not None and i not in blocked and (scope == "party" or i in friends):
            scores.append((value, i))
    rows = []
    rank = score = 0
    for place, (value, i) in enumerate(sorted(scores, reverse=True), 1):
        player = players[i-1]
        rows.append(Row(place, player.name, player.title, level(player.xp), value))
        if i == actor:
            rank, score = place, value
    # Choose the first one-based position, then retain the original positions.
    first = max(1, min(rank - 12, len(rows) - 24)) if window == "me" else 1
    shown = tuple(rows[first-1:first+24])
    allowed = {players[actor-1].name, *(r.name for r in shown)}
    hidden = tuple(p.name for p in players if p.name not in allowed)
    return View(actor, metric, scope, window, len(rows), rank, score, shown, hidden)


PENDING = ((1, A, B, 1),)
ACCEPTED = ((1, A, B, 2),)
BLOCK = ((3, B, A, 3),)
REVERSE = ((4, A, B, 3),)
HIDE = ((1, LEADER, A, 3),)
FRIENDS = ((1, A, B, 2), (3, A, C, 2))

# Levels 1, 10 and 100. Three more XP take the first player to level 2.
APART = tuple(map(Profile, party.NAMES, (79, 10_000, 1_000_000)))
CLOSER = (APART[0]._replace(xp=82), *APART[1:])
# Who acts on which letter, then the unread letters of A and B. The order is that of mail.ROWS.
LETTERS = ((A, mail.SEND, mail.FIRST, 0, 1), (B, mail.OPEN, mail.FIRST, 0, 0),
           (B, mail.SEND, mail.REPLY, 1, 0), (A, mail.OPEN, mail.REPLY, 0, 0),
           (A, mail.DELETE, mail.FIRST, 0, 0), (B, mail.DELETE, mail.FIRST, 0, 0),
           (A, mail.DELETE, mail.REPLY, 0, 0), (B, mail.DELETE, mail.REPLY, 0, 0))


def plans():
    start = tuple(map(Profile, party.NAMES))
    mined = (start[0]._replace(xp=3), *start[1:])
    fought = (mined[0], mined[1]._replace(xp=1, kills=1), mined[2]._replace(kills=0))
    supplied = tuple(Profile(name, 7 if i == A else 10_000 + i % 3)
                     for i, name in enumerate(LARGE[:-1], 1))
    leader = Profile(LARGE[-1], 1_000_000, tuple(range(2, 17)), TALLY)
    titled = (*supplied, leader._replace(title=HONOR))
    phases = {}

    def add(key, players, edges, actors, metrics, scopes=("party",), windows=("top",)):
        phases[key] = [forecast(players, edges, actor, metric, scope, window)
                       for actor in actors for metric in metrics
                       for scope in scopes for window in windows]

    both = ("party", "friends")
    windows = ("top", "me")
    add("birth", start, (), (A, B), (LEVEL, XP, SUM, KILLS, RATING), both)
    add("gather", mined, (), (A, B), (XP, 6))
    add("refused", mined, (), (A, B), (XP,))
    add("combat", fought, (), (A, B, C), (XP, KILLS), windows=windows)
    for key, edges in (("pending", PENDING), ("accepted", ACCEPTED), ("blocked", BLOCK),
                       ("mutual", BLOCK + REVERSE), ("reverse", REVERSE), ("clear", ())):
        add(key, fought, edges, (A, B), (XP, KILLS), both)
    add("restart", fought, (), (A, B, C), (LEVEL, XP, KILLS, RATING), both)
    add("supplied", (*supplied, leader), (), (A,), (LEVEL, XP, SUM, KILLS, RATING), windows=windows)
    add("title", titled, (), (A,), range(len(SLUGS)), windows=windows)
    add("owner", titled, (), (LEADER,), (XP, KILLS), both, windows)
    add("hidden", titled, HIDE, (A,), (LEVEL, XP, SUM, KILLS, RATING), both, windows)
    add("restored", titled, (), (A,), (XP, KILLS), windows=windows)
    add("title_restart", titled, (), (A,), (XP, KILLS), windows=windows)
    add("apart", APART, FRIENDS, (A, B), (LEVEL, XP, RATING), both)
    for key in ("closer", "closer_restart"):
        add(key, CLOSER, FRIENDS, (A, B), (LEVEL, XP, RATING), both)
    for rev in range(1, len(LETTERS)+1):
        add(f"letter_{rev}", CLOSER, FRIENDS, (A, B), (XP,), ("friends",))
    return phases


def supplied_member(i, active=False):
    """Encode the supplied inputs separately, in save order (PR13, PR5, PR18)."""
    head, body = party.player(party.campaign(LARGE[i-1]))
    if i != LEADER:
        # XP in [10000,10002] is level ten. Keep a nonzero off-screen score.
        return head + party.patch(body, {0: 2, 21: GOLD, 22: 7 if i == A else 10_000 + i % 3,
                                         23: 5 if i == A else 14})

    def trained(n):
        return min(n * 10, 100) * n**2, 0, NOW, n-1

    head = head.replace(practice(), practice(trained(3), trained(4)))
    trades = ledger([(j, *trained(n)) for j, n in enumerate((9, 10, 11, 12, 13, 14, 16), 2)])
    # Two species and two prefixes, no direct log to count a second time.
    edits = {0: REVISION + int(active), 21: GOLD, 22: 1_000_000, 23: 104,
             75: 3, 76: 2**32-1, 77: 100, 90: 1, 91: 49}
    for offset, n in ((30, 5), (34, 7), (38, 6), (55, 8), (59, 15), (63, 2)):
        edits.update(enumerate(trained(n), offset))
    raw = trades + head + party.patch(body, edits)
    return envelope(raw, NOW, NOW, 2, int(active), 1 if active else NONE,
                    dict(owned=[0, 1], values={}), {0: 2}, {0: (NOW, 0), 1: (NOW, 0)})


def numbers(text):
    return Counter(re.findall(r"(?<![\d,])\d+(?:,\d{3})*(?!\d)", text))


class RankingPage(party.named.Page):
    def __init__(self, html):
        self.summary, self.rows, self.outside = [], [], []
        self.headings, self.anchors = [], []
        self.open_tags = {}
        super().__init__(html)
        require(not self.open_tags, "unclosed ranking element")

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        a = dict(attrs)
        require(tag != "script" and not any(key.startswith("on") for key in a), "active markup")
        if tag == "section" and "data-total" in a:
            require(len(attrs) == len(a), "ambiguous summary")
            self.summary.append(tuple(a[k] for k in ("data-total", "data-rank", "data-score")))
        if tag in ("article", "h1", "a"):
            require(tag not in self.open_tags and len(a) == len(attrs) and "hidden" not in a,
                    "ambiguous markup")
            self.open_tags[tag] = (a, [])

    def handle_data(self, text):
        for _, parts in self.open_tags.values():
            parts.append(text)
        if "article" not in self.open_tags:
            self.outside.append(text)

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag in self.open_tags:
            attrs, parts = self.open_tags.pop(tag)
            text = " ".join(" ".join(parts).split())
            if tag == "article":
                self.rows.append((attrs["data-place"], attrs["data-value"], text))
            elif tag == "h1":
                self.headings.append(text)
            else:
                self.anchors.append((attrs["href"], text))


def categories(base, view):
    return ({f"{base}/{slug}/{view.scope}/{view.window}": label for slug, label in LINKS.items()} |
            {f"{base}/{slug}/party/top": label for slug, label in GUILDS.items()})


def check_page(client, view, html, unread=0):
    page = RankingPage(html)
    letters = f"Mail ({unread})" if unread else "Mail"
    require((client.base + "/mail", letters) in page.anchors, "unread letters")
    require(page.headings == ["Rankings"], "heading")
    require(html.count(f'<h2 id="rank-metric">{LABELS[view.metric]}</h2>') == 1, "name of the board")
    require(page.summary == [(str(view.total), str(view.rank), str(view.score))], "personal placement")
    require(len(page.forms) == 1 and page.forms[0][0] == client.base + "/logout", "logout only")
    fields = page.forms[0][1]
    require([(f["type"], f["name"], f["value"]) for f in fields] ==
            [("hidden", "csrf", client.csrf), ("hidden", "player", client.name)], "session form")
    require(html.count(client.csrf) == 1 and client.cookie.split("=")[1] not in html, "private session")
    private = (*view.hidden, str(GOLD), f"{GOLD:,}", str(NOW), "member-P", ".save")
    decoded = unescape(html)
    require(not any(s in decoded for s in private), "private or off-window text")
    if LARGE[-1] in view.hidden:
        require(all(s not in decoded for s in (str(TALLY), f"{TALLY:,}", "1,000,000")),
                "hidden leader score")
    require((HONOR in decoded) == any(r.title for r in view.rows), "title visibility")
    if HONOR in decoded:
        require(f'<span class="honor uncommon">{HONOR}</span>' in html, "equipped title tier")
    require(not re.search(r"\bP(?:0[1-9]|[1-5]\d|6[0-4])\b", decoded), "member identifier")
    base = client.base + ROOT
    require((base, "Rankings") in page.anchors, "ranking navigation")
    controls = categories(base, view)
    metric = base + "/" + SLUGS[view.metric]
    controls.update({f"{metric}/party/{view.window}": "Party",
                     f"{metric}/friends/{view.window}": "Friends",
                     f"{metric}/{view.scope}/top": "Top 25",
                     f"{metric}/{view.scope}/me": "View my rank"})
    current = client.base + view.path()
    for path in page.links:
        require(path.startswith((client.base + "/", "#")), "link scope")
        if path.startswith(base) and path != base:
            require(path in controls, "unexpected ranking destination")
    for path, label in controls.items():
        if path != current:
            require(any(href == path and label.lower() in text.lower() for href, text in page.anchors),
                    "missing or mislabeled selection")
    outside = " ".join(" ".join(page.outside).split()).lower()
    for label in (LABELS[view.metric], "Party", "Friends", "Top 25", "View my rank"):
        require(label.lower() in outside, "current selection")
    for text in ("top 25", client.name, letters):
        outside = outside.replace(text.lower(), "")
    amounts = numbers(outside)
    required = [str(view.total)]
    if view.rank:
        required.extend([str(view.rank), f"{view.score:,}"])
    else:
        require(re.search(r"unranked|not (?:yet )?ranked|no rank", outside), "unranked notice")
    require(not (Counter(required) - amounts), "visible count and placement")
    require(len(page.rows) == len(view.rows), "window length")
    for (place, value, text), row in zip(page.rows, view.rows):
        require((place, value) == (str(row.place), str(row.score)), "ordered ranking")
        require(re.search(r"\b" + re.escape(row.name) + r"\b", text) and
                (HONOR in text) == bool(row.title), "public identity")
        expected = Counter((str(row.place), str(row.level), f"{row.score:,}"))
        require(not (expected - numbers(text.replace(row.name, ""))), "visible row amounts")


class Driver:
    def __init__(self, phases):
        self.phases = phases.copy()
        self.pages = self.refused = self.writes = self.social_pages = self.letters = self.stops = 0
        self.unread = {}

    def login(self, save, server, names, revisions):
        self.save, self.server, self.names = save, server, names
        self.clients = {}
        for i, rev in revisions.items():
            with party.guard(save):
                client = server.login(names[i-1], rev)
                self.clients[i] = client
                home = client.page(client.request("/"))
                require(client.base + ROOT in home.links, "home navigation")
        for attr in ("csrf", "cookie"):
            require(len({getattr(c, attr) for c in self.clients.values()}) == len(revisions),
                    "independent accounts")
        return self.clients.values()

    def read(self, view, entry=False):
        client = self.clients[view.actor]
        with party.guard(self.save):
            reply = client.request(ROOT if entry else view.path())
            html = expect(reply, 200).decode()
            require(reply[1].get_content_type() == "text/html" and
                    "Set-Cookie" not in reply[1], "private read")
            require(all(code not in html for code in self.server.seen), "invitation exposure")
            for other in self.clients.values():
                if client is not other:
                    require(other.csrf not in html and other.cookie.split("=")[1] not in html,
                            "foreign session")
            check_page(client, view, html, self.unread.get(view.actor, 0))
            if entry:
                explicit = expect(client.request(view.path()), 200).decode()
                require(explicit == html, "the entry matches the explicit rating board")
        self.pages += 1

    def phase(self, key):
        for view in self.phases.pop(key):
            self.read(view)
            if view.path() == ENTRY:
                self.read(view, entry=True)

    def reject(self, status, request, *args, code=None, owner=None, **kwargs):
        with party.guard(self.save):
            reply = request(*args, **kwargs)
            html = unescape(expect(reply, status, code).decode())
            hidden = [n for n in self.names if n != owner]
            hidden.extend([HONOR, "data-place", "data-total", "data-score", "member-P",
                           str(GOLD), f"{GOLD:,}", str(TALLY), f"{TALLY:,}", *self.server.seen])
            for client in self.clients.values():
                hidden.append(client.cookie.split("=")[1])
                if client.name != owner:
                    hidden.append(client.csrf)
            require(not any(text in html for text in hidden), "refusal disclosure")
        self.refused += 1

    def access(self, a, b):
        for suffix in (ROOT, ROOT + "/character_xp/friends/me", ROOT + "/total_kills/party/top"):
            self.reject(403, party.frame, a.port, suffix, cookie=a.cookie)
            self.reject(403, party.frame, a.port, a.base + suffix)
            self.reject(403, party.frame, a.port, a.base + suffix, cookie=b.cookie)
            self.reject(403, party.frame, a.port, b.base + suffix, cookie=a.cookie)
        for suffix in ("/", "/party/top", "/character_xp", "/character_xp/party",
                       "/skill_jewelcrafting/party/top", "/boss_kills/party/top",
                       "/character_xp/all/top", "/character_xp/party/near",
                       "/character_xp/party/top/", "/character_xp/party/top?limit=1"):
            self.reject(404, a.request, ROOT + suffix, owner=a.name, code="NOT_FOUND")

    def commit(self, actor, path, fields, expected):
        client = self.clients[actor]
        target = party.member(self.save, client.name, self.names)
        with party.guard(self.save, target, expected):
            reply = client.request(path, fields)
            client.rev += 1
            client.page(reply)
        self.writes += 1

    def fight(self, actor, mob, victory):
        client = self.clients[actor]
        target = party.member(self.save, client.name)
        fields = client.fields(1, mob=mob)
        before = party.snapshot(self.save)
        reply = client.request(FIGHT, fields)
        client.rev += 1
        client.page(reply)
        # The ranking contract projects XP and bestiary, not equipment wear,
        # combat rolls or the exact replay. Freeze the entire file after commit.
        after = party.snapshot(self.save)
        inode, _, raw = after.pop(target)
        require(inode != before.pop(target)[0] and before == after, "single combat commit")
        x = base_fields(raw)
        require((x[0], x[1], x[22], x[63]) == (2, 64750, victory, 4 * victory),
                "fight payment and awards")
        require(x[237:240] == [NOW, mob, 0] and x[75+15*mob] == 1 and
                x[76+15*mob] == victory and
                sum(sum(x[j:j+11]) for j in range(76, 237, 15)) == victory, "direct bestiary")
        self.writes += 1
        self.reject(409, client.request, FIGHT, fields, owner=client.name, code="STALE_FORM")
        with party.guard(self.save):
            client.page(client.request("/encounter"))

    def social(self, actor, op, rev, target, edges, phase):
        client = self.clients[actor]
        raw = party.world(rev+1, *edges, names=self.names)
        with party.guard(self.save, self.save, raw):
            client.page(client.action(op, rev, target), rev+1, saved=True)
        self.writes += 1
        self.phase(phase)

    def friend_levels(self, rev, players):
        """The Friends page and search show the levels of the saved campaigns. B and C are strangers."""
        for actor, friends in ((A, players[1:]), (B, players[:1])):
            client = self.clients[actor]
            expected = [(p.name, str(level(p.xp))) for p in friends]
            with party.guard(self.save):
                rows = re.findall(r'<article class="friend-row"[^>]*><h3>(\w+) <span>Level (\d+)</span>',
                                  client.friends(rev).html)
                require(sorted(rows) == sorted(expected), "friend levels")
                for name, value in expected:
                    found = client.page(
                        client.request(party.FRIEND+"search", client.fields(rev, query=name)), rev)
                    require(f"<h3>{name} <span>Level {value}</span></h3>" in found.html, "level in search")
            self.social_pages += 1 + len(expected)

    def letter(self, rev):
        """Take one step in LETTERS, then read the rankings of both players."""
        actor, path, row, *unread = LETTERS[rev-1]
        client, sent = self.clients[actor], path == mail.SEND
        form = mail.send_form(client, row) if sent else mail.copy_form(client, rev-1, row.id)
        before = party.snapshot(self.save)
        reply = client.request(path, form)
        client.rev += sent
        mail.page(client, rev, reply)
        after = party.snapshot(self.save)
        box = self.save.with_name(mail.MAIL)
        changed = {p for p in after if before.get(p) != after[p]}
        require(changed == {box, *([party.member(self.save, client.name)] if sent else [])} and
                before.keys() | {box} == after.keys() and
                after[box][2] == mail.files(rev)[mail.MAIL], "one mailbox change and one sender write")
        self.letters += 1
        self.unread = dict(zip((A, B), unread))
        self.phase(f"letter_{rev}")


def fresh(app, run):
    with party.fixture() as save:
        with party.server(app, save) as first:
            party.records(save, party.world())
            a, b, _ = run.login(save, first, party.NAMES, {A: 1, B: 1, C: 1})
            run.access(a, b)
            run.phase("birth")
            fields = a.fields(1, node=0, turns=60)
            run.reject(403, party.frame, a.port, a.base + GATHER, fields, cookie=b.cookie)
            run.reject(403, a.request, GATHER, dict(fields, csrf=b.csrf))
            run.commit(A, GATHER, fields, starter_path(party.campaign(a.name))[0])
            run.phase("gather")
            run.reject(409, a.request, GATHER, fields, owner=a.name, code="STALE_FORM")
            run.reject(400, a.request, GATHER, a.fields(2, node=0, turns=29),
                       owner=a.name, code="INVALID_TURNS")
            run.phase("refused")
            run.fight(B, 1, 1)   # Normal Field Mouse, one kill.
            run.fight(C, 10, 0)  # A direct Great Boar defeat still earns a row.
            run.phase("combat")
            run.social(A, "send", 0, B, PENDING, "pending")
            run.reject(409, b.action, "accept", 0, 1, owner=b.name, code="STALE_FORM")
            run.social(B, "accept", 1, 1, ACCEPTED, "accepted")
            run.social(B, "block", 2, A, BLOCK, "blocked")
            run.social(A, "block", 3, B, BLOCK + REVERSE, "mutual")
            run.social(B, "unblock", 4, 3, REVERSE, "reverse")
            run.social(A, "unblock", 5, 4, (), "clear")
            saved = party.snapshot(save)
        with party.guard(save), party.server(app, save, ("party",)) as restarted:
            again, _, _ = run.login(save, restarted, party.NAMES, {A: 2, B: 2, C: 2})
            require(first.scope != restarted.scope, "world rotation")
            run.reject(403, party.frame, again.port, a.base + ROOT, cookie=again.cookie)
            run.reject(403, party.frame, again.port, again.base + ROOT, cookie=a.cookie)
            run.reject(403, again.request, GATHER, fields)
            run.phase("restart")
        require(party.snapshot(save) == saved, "restart preservation")


def large(app, run, members):
    with party.fixture(party.world(names=LARGE)) as save:
        for name, raw in zip(LARGE, members):
            with party.member(save, name, LARGE).open("xb") as stream:
                stream.write(raw)
        before = party.snapshot(save)
        with party.server(app, save, ("party",), LARGE) as server:
            require(party.snapshot(save) == before, "supplied records preserved")
            # All other members, including the highest score, are offline.
            run.login(save, server, LARGE, {A: 2})
            run.phase("supplied")
            with party.guard(save):
                leader = run.clients[LEADER] = server.login(LARGE[-1], REVISION)
                titles = leader.page(leader.request("/achievements"))
                require("1" in titles.values(leader.base + TITLE, "achievement"), "earned title")
            fields = leader.fields(REVISION, achievement=1)
            run.commit(LEADER, TITLE, fields, supplied_member(LEADER, active=True))
            run.reject(409, leader.request, TITLE, fields, owner=leader.name, code="STALE_FORM")
            run.phase("title")
            run.phase("owner")
            run.social(LEADER, "block", 0, A, HIDE, "hidden")
            run.social(LEADER, "unblock", 1, 1, (), "restored")
        with party.guard(save), party.server(app, save, ("party",), LARGE) as server:
            run.login(save, server, LARGE, {A: 2})
            run.phase("title_restart")


def together(app, run):
    """Three players at different levels. One gains a level, two exchange letters."""
    def supplied(player):
        # Two letters cost fifty gold. Every level after the first gave one point.
        head, body = party.player(mail.funded(player.name, 50))
        return head + party.patch(body, {22: player.xp, 23: 4 + level(player.xp)})

    with party.fixture(party.world(4, *FRIENDS)) as save:
        for player in APART:
            party.member(save, player.name).write_bytes(supplied(player))
        with party.server(app, save, ("party",)) as server:
            a, _ = run.login(save, server, party.NAMES, {A: 2, B: 2})
            run.friend_levels(4, APART)
            run.phase("apart")
            head, body = party.player(starter_path(supplied(APART[0]))[0])
            run.commit(A, GATHER, a.fields(2, node=0, turns=60),
                       head + party.patch(body, {0: 3, 22: CLOSER[0].xp, 23: 6}))
            run.friend_levels(4, CLOSER)
            run.phase("closer")
            for rev in (1, 2, 3):
                run.letter(rev)
        before = party.snapshot(save)
        with party.server(app, save, ("party",)) as server:
            # The reply is still unread when the game starts again.
            run.login(save, server, party.NAMES, {A: 4, B: 3})
            require(party.snapshot(save) == before, "restart preservation")
            run.friend_levels(4, CLOSER)
            run.phase("closer_restart")
            for rev in range(4, len(LETTERS)+1):
                run.letter(rev)


def conflicts(app, run):
    """Change one file behind a running game. It stops, and needs usable files to start again."""
    def put(path, raw):
        if raw is None:
            path.unlink()
        else:
            path.write_bytes(raw)

    view = forecast(tuple(map(Profile, party.NAMES)), ACCEPTED, A, XP)
    path = ROOT + "/character_xp/friends/me"
    social = "realm.save"
    for target, raw, usable in (
            (party.B, party.campaign(party.B, 2), True), (party.A, party.campaign(party.A, 2), True),
            (party.C, b"broken", False), (party.A, b"broken", False), (party.C, None, False),
            (social, party.world(2, (1, B, C, 2)), True), (social, party.world(1, *PENDING), True),
            (mail.MAIL, b"broken", False)):
        with party.fixture(party.world(2, *ACCEPTED)) as save:
            for name in party.NAMES:
                party.member(save, name).write_bytes(party.campaign(name, 1))
            changed = party.member(save, target) if target in party.NAMES else save.with_name(target)
            saved = changed.read_bytes() if changed.exists() else None
            with party.server(app, save, ("party",)) as server:
                a, = run.login(save, server, party.NAMES, {A: 2})
                run.read(view)
                put(changed, raw)
                run.reject(403, party.frame, a.port, a.base + path)
                run.reject(503, a.request, path, owner=a.name)
                require(server.proc.wait(timeout=5) == 1, "stop after a conflict")
                run.stops += 1
            if not usable:
                party.refused(app, save, ("party",))
                run.refused += 1
            put(changed, saved)
            with party.server(app, save, ("party",)) as server:
                run.login(save, server, party.NAMES, {A: 2})
                run.read(view)


def native(binary, assets, phases, members):
    require(sys.platform == "linux", "Linux only")
    app = Path(binary).resolve(strict=True), Path(assets).resolve(strict=True)
    require(app[0].is_file() and (app[1] / "style.css").is_file() and
            not (app[1] / "realm.save").exists(), "binary and assets only")
    run = Driver(phases)
    fresh(app, run)
    large(app, run, members)
    together(app, run)
    conflicts(app, run)
    with party.fixture(party.named.ROOT) as save:
        party.named.sibling(save, party.A).write_bytes(party.campaign(party.A))
        with party.guard(save), solo(*app, save.parent, NOW) as port:
            for prefix in ("", "/c/" + party.A):
                for suffix in (ROOT, ROOT + "/character_level/party/top"):
                    body = expect(party.frame(port, prefix + suffix), 404)
                    require(all(s.encode() not in body for s in (*party.NAMES, "data-place", "data-total")),
                            "solo disclosure")
                    run.refused += 1
    require(not run.phases, "missing checkpoint")
    return dict(pages=run.pages, writes=run.writes, refused=run.refused,
                socialPages=run.social_pages, letters=run.letters, stops=run.stops)


def self_test(phases, members):
    require(len(SLUGS) == len(set(SLUGS)) == 19 and SLUGS[RATING] in ENTRY, "categories")
    tied = tuple(Profile(f"Player{i}") for i in range(1, 65))
    for size in (2, 24, 25, 26, 64):
        for actor in range(1, size+1):
            view = forecast(tied[:size], (), actor, LEVEL, window="me")
            require(view.rank == size+1-actor and len(view.rows) == min(size, 25) and
                    view.rows[0].place == max(1, size+1-max(actor+12, 25)) and
                    view.rows[-1].place == min(size, max(25, size+13-actor)) and
                    view.rows[view.rank-view.rows[0].place].name == tied[actor-1].name, "window edges")
    top, around, xp, _, total = phases["title"][:5]
    require(top.total == top.rank == 26 and top.score == 1 and
            [r.name for r in top.rows] == list(reversed(LARGE[1:])) and
            around.rows[:-1] == top.rows[1:] and around.rows[-1] == Row(26, LARGE[0], "", 1, 1),
            "ties and last position")
    require(xp.score == 7 and xp.rows[0] == Row(1, LARGE[-1], HONOR, 100, 1_000_000)
            and total.rows[0].score == 135, "off-screen points and all skills")
    require([v.rows[0].score for v in phases["title"][6::2]] == [*range(2, 16), TALLY, 1000],
            "individual skills, kills and ratings")
    require(phases["hidden"][0].rank == 25 and phases["hidden"][0].rows[-1].name == LARGE[0],
            "filter before window")
    # The first player is below level 10. The leader has the highest number and wins every tie until the block.
    for key, first, ranked in (("title", LARGE[-1], 25), ("hidden", LARGE[-2], 24)):
        view, = (v for v in phases[key] if v.path() == ENTRY)
        require((view.rows[0].name, view.total, len(view.rows), view.rank) == (first, ranked, ranked, 0), "rating board")
    require(phases["pending"][1].total == 1 and phases["accepted"][1].total == 2 and
            all(phases[k] == phases["blocked"] for k in ("mutual", "reverse")) and
            phases["clear"] == phases["pending"], "directional privacy")
    absent, zero = phases["combat"][3], phases["combat"][-1]
    require(absent.rank == absent.score == 0 and absent.rows == zero.rows and
            zero.rank == 2 and zero.score == 0 and zero.rows[0].score == 1, "absence versus zero")
    require(all(base_fields(raw)[0] >= 2 for raw in members), "supplied revisions")
    x = base_fields(members[-1])
    require(x[76] + x[77] + x[91] == TALLY and x[22:24] == [1_000_000, 104] and
            [level(x[i]) for i in (63, 30, 38, 34, 55, 59)] == [2, 5, 6, 7, 8, 15],
            "supplied fields")

    # Small, hand-specified view. Exercise the actual HTML checker offline,
    # including false metadata with otherwise correct visible amounts.
    client = party.Client(0, "Birch", "/w/test/", "session=private-token", 2)
    client.csrf = "form-token"
    view = View(1, XP, "friends", "me", 2, 2, 3,
                (Row(1, "Fern", HONOR, 10, 10_005), Row(2, "Birch", "", 1, 3)), ("Larch",))
    base = client.base + ROOT
    links = "".join(f'<a href="{path}">{label}</a>' for path, label in categories(base, view).items())
    html = (f'<h1>Rankings</h1><a href="{base}">Rankings</a><a href="{client.base}/mail">Mail (1)</a>{links}'
            f'<a href="{base}/character_xp/party/me">Party</a> Friends '
            f'<a href="{base}/character_xp/friends/top">Top 25</a> View my rank '
            f'<form method="post" action="{client.base}/logout">'
            '<input type="hidden" name="csrf" value="form-token">'
            '<input type="hidden" name="player" value="Birch"></form>'
            '<section data-total="2" data-rank="2" data-score="3"><h2 id="rank-metric">Total XP</h2>2 players · #2 · 3 XP'
            '<article data-place="1" data-value="10005">1 Fern <span class="honor uncommon">The Warrior</span> Level 10 · 10,005</article>'
            '<article data-place="2" data-value="3">2 Birch Level 1 · 3</article></section>')
    check_page(client, view, html, 1)
    mutations = (("<h1>Rankings", "<h1>Other"), ("Total XP</h2>", "Total Kills</h2>"),
                 ("Mail (1)", "Mail (2)"), ('data-rank="2"', 'data-rank="1"'),
                 ('data-total="2"', 'data-total="3"'), ('data-score="3"', 'data-score="0"'),
                 ('data-place="1"', 'data-place="2"'), ("10005", "10004"), ("10,005", "10005"),
                 ("Level 10", "Level 11"), ("The Warrior", ""), ("honor uncommon", "honor common"), ("Fern", "Birch"),
                 ("/party/me", "/party/top"), ("/friends/top", "/party/top"),
                 (base + "/skill_mining", ROOT + "/skill_mining"),
                 ("</section>", "Larch</section>"), ("</section>", "private-token</section>"),
                 ("</section>", '<article data-place="2" data-value="3"></article></section>'))
    for old, new in mutations:
        try:
            check_page(client, view, html.replace(old, new, 1), 1)
        except AssertionError:
            continue
        raise AssertionError("corruption missed")
    return len(mutations)


def run(args):
    phases = plans()
    members = [supplied_member(i) for i in range(1, LEADER+1)]
    corruptions = self_test(phases, members)
    views = [view for group in phases.values() for view in group]
    result = dict(metrics=len(SLUGS), checkpoints=len(phases), forecasts=len(views),
                  rows=sum(len(v.rows) for v in views), corruptions=corruptions,
                  forecast_sha256=sha256(party.canonical(phases).encode()).hexdigest(),
                  members_sha256=sha256(b"".join(members)).hexdigest())
    if args == ["--reference-only"]:
        return dict(result, mode="reference")
    return dict(result, mode="http", **native(*args, phases, members))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args != ["--reference-only"] and (len(args) != 2 or any(s.startswith("-") for s in args)):
        sys.exit("usage: rank_restart.py --reference-only | BINARY ASSETS")
    try:
        print(party.canonical(run(args)))
    except BaseException as exc:
        # Exception text from parsers, file operations and helpers is private.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("rank_restart failed at lines " + ", ".join(lines))
