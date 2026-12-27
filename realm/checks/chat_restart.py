"""Private fixed-clock campaigns. Never print a response, a form or a save."""
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
import sys
from threading import Barrier
from unittest.mock import patch

import friend_restart as party
import guild_restart as guild
from account_restart import DEFAULTS
from arrival_restart import Page, sibling
from boss_restart import start
from boss_saves import BOSS_FILE, decode as encounters, hunter, news, section
from chat_records import CHAT as FILE, announcements
from world_compare import TRACKS, prefix
from compare import canonical, instance, request
from controlled import controlled
from friend_restart import A, B, C, NAMES, NOW, expect, guard, require
from lifecycle import fixture, ok
from pvp_restart import refused
from season_restart import Seat, run

SEND = "/play/chat-send"
KINDS = ("world", "zone", "guild", "casino")


def view(client, kind=0, watch=False):
    path = "/chat/" + KINDS[kind] + ("/watch" if watch else "")
    page = Page(expect(client.request(path), 200).decode())
    require('aria-label="Channels"' in page.html, "channel tabs")
    require(('http-equiv="refresh" content="5"' in page.html) == watch, "only watch reloads")
    require((client.base + SEND in [p for p, _ in page.forms]) != watch, "write or watch")
    return page


def form(client, kind, text, look=0):
    page = view(client, kind)
    controls, = [fields for path, fields in page.forms if path == client.base + SEND]
    require([c["name"] for c in controls] == ["csrf", "player", "rev", "channel", "scope", "text", "look", "look"],
            "browser order")
    fixed = {c["name"]: c["value"] for c in controls[:5]}
    require(fixed["csrf"] == client.csrf and fixed["player"] == client.name and int(fixed["channel"]) == kind,
            "member and channel")
    return dict(fixed, text=text, look=look)


def send(client, fields, status=200):
    html = expect(client.request(SEND, fields), status).decode()
    require('http-equiv="refresh"' not in html, "a reply never reloads")
    draft = fields["text"] if status != 200 or fields["look"] else ""
    require(Page(html).values(client.base + SEND, "text") == [draft], "draft")
    return html


def conversation(app):
    with guild.root(guild.group()) as save:
        file = save.with_name(FILE)
        with party.server(app, save) as live:
            a, b = (live.login(n, 2) for n in (A, B))
            with guard(save):
                require(not file.exists() and "No messages yet" in view(a).html, "older group")
                view(a, watch=True)
                expect(a.request("/chat/guild"), 403, "CHANNEL_CLOSED")
                raw = '<b title="text">&'
                first = form(a, 0, raw)
                send(a, {**first, "look": 1})
                for text in ("  ", "x"*201, "\U0001f4ec"*101):
                    send(a, {**first, "text": text}, 400)
                expect(a.request(SEND, {**first, "csrf": b.csrf}), 403)
                send(a, {**first, "channel": 2, "scope": 1}, 403)
            with guild.writes(save, FILE):
                html = send(a, first)
                require(raw not in html and escape(raw) in html, "escaped text")
            with guard(save):
                require("Chat (1)" in expect(b.request("/"), 200).decode(), "unread mark")
                require(escape(raw) in view(b, watch=True).html, "watch sees the message")
                require("Chat (1)" not in expect(b.request("/"), 200).decode(), "read mark")
                send(a, first)
                send(a, {**first, "text": "different"}, 409)
                send(a, form(a, 0, "early"), 429)
            old = form(a, 1, "forest-only")
            send(a, old)
            require("forest-only" in view(b, 1).html and "forest-only" not in view(b).html, "zone privacy")
            stale_zone = form(a, 1, "no longer here")
            expect(a.request("/play/travel", a.fields(2, destination=0)), 200)
            with guard(save):
                require("forest-only" not in view(a, 1).html, "travel closes the old channel")
                send(a, {**stale_zone, "look": 1}, 403)
                send(a, stale_zone, 403)
            require("Captain Fen Darrow" in expect(a.request("/map"), 200).decode(), "town visit")
            expect(a.request("/play/settings", a.fields(3, **{**DEFAULTS, "people": 0})), 200)
            require("Captain Fen Darrow" not in expect(a.request("/map"), 200).decode(), "quiet")
            # No tie in the result depends on which request the server takes first.
            gate = Barrier(2)
            def simultaneous(client):
                fields = form(client, 3, "at-table-" + client.name)
                gate.wait(timeout=10)
                send(client, fields)
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(simultaneous, (a, b)))
            saved = file.read_bytes()
        for delta, status in ((0, 429), (2000, 429), (2001, 200)):
            with patch.object(party, "NOW", NOW + delta), party.server(app, save) as live:
                # This restart draws a boss before the first request. Both
                # notices belong to startup, independently of the refused send.
                if delta == 2000:
                    fight, = encounters(save.with_name(BOSS_FILE).read_bytes())[0]["fights"]
                    require(fight["start"] == NOW + delta and not fight["past"], "scheduled boss")
                    saved = file.read_bytes()
                    for _, _, notice in news(NOW + delta, fight):
                        require(saved.count(notice.encode()) == 1, "one boss notice per channel")
                a = live.login(A, 4)
                require(view(a, 3).html.count("at-table-") == 2, "both members once")
                require("Captain Fen Darrow" not in expect(a.request("/map"), 200).decode(), "preference on restart")
                require(file.read_bytes() == saved, "restart preserves chat")
                fields = form(a, 0, "\U0001f4ec"*100)
                with (guard(save) if status == 429 else guild.writes(save, FILE)):
                    html = send(a, fields, status)
                if status == 200:
                    require(fields["text"] in html and file.read_bytes() != saved, "durable send")
        # The boss file is as late as the last restart, so an earlier clock would refuse a sound chat file too.
        sound, at = file.read_bytes(), NOW + 2001
        with guard(save):
            start(app, save, at)
        for bad in (b"", sound[:12], sound[:-1], b"X"+sound[1:], sound+b"x"):
            file.write_bytes(bad)
            refused(app, save, at, "INVALID_SAVE" if bad else "save file is empty")
    return dict(channels=3, simultaneous=2, wait_ms=[0, 2000, 2001], damaged=5)


def full():
    # An independent older file with a full page of system notices.
    rows = [(NOW, 0, f"notice-{i:02}") for i in range(1, 51)]
    return announcements(rows + [(NOW, 2, (3, 1, 0, 0))])[FILE]


def retry(app):
    """Lose the connection on each side of the rename, then retry the very same revision."""
    with controlled(app[0]) as (command, hand):
        hand.clock(NOW)
        for written in (0, 1):
            with guild.root(guild.group()) as save:
                with party.server((command, app[1]), save) as live:
                    a = live.login(A, 2)
                    first = form(a, 0, "one-copy")
                    with hand.replacing(live.proc, written):
                        a.request(SEND, first, abandon=True)
                require(save.with_name(FILE).exists() == bool(written), "atomic publication")
                # A stopped writer can leave an unfinished file until the next start.
                with party.server(app, save, known=NAMES) as live:
                    a = live.login(A, 2)
                    require(view(a).html.count("one-copy") == written, "before retry")
                    with (guard(save) if written else guild.writes(save, FILE)):
                        html = send(a, {**first, "csrf": a.csrf})
                    require(html.count("one-copy") == 1, "exactly once")
                    with guard(save):
                        send(a, form(a, 0, "too-soon"), 429)
    return dict(retries=2)


def interrupted(app):
    initial = guild.group(guild.hall()) | {FILE: full()}
    with guild.root(initial) as save:
        with party.server(app, save) as live:
            a, b, c = (live.login(n, 2) for n in NAMES)
            with guard(save):
                deed = "Alder earned the achievement Monster Hunter."
                require(deed in view(b, 1).html and deed not in view(b).html, "activity in its own zone")
                for reader in (a, b):
                    line = "Alder earned Monster Hunter? Good. I will update the ledger."
                    for _ in range(2):
                        require(line in expect(reader.request("/quests"), 200).decode(), "one remark per visitor")
                    view(reader)
                    require(line in expect(reader.request("/quests"), 200).decode(), "return within ten seconds")
            html = send(b, form(b, 0, "after-fifty"))
            require(html.count("notice-") == 49 and "notice-01" not in html and
                    html.index("after-fifty") < html.index("notice-50"), "newest fifty")
            send(b, form(b, 2, "members-only"))
            require("members-only" in view(a, 2).html, "guild history")
            left = form(b, 2, "after leaving")
            for client in (b, c):
                guild.press(client, "/guild/members", "leave", "You left the guild", guild=1)
            with guard(save):
                expect(b.request("/chat/guild"), 403, "CHANNEL_CLOSED")
                for look in (1, 0):
                    require("members-only" not in send(b, {**left, "look": look}, 403), "lost membership")
            before = guild.contents(save)
            order = guild.fields(a, guild.look(a, "/guild/settings"), "disband", guild=1)
            expect(a.request("/play/guild-disband", order), 200)
            after = guild.contents(save)
            require(before[FILE] != after[FILE] and b"members-only" not in after[FILE], "cleanup")
        # Stop at the first successful replacement, before chat cleanup.
        with guild.root(before) as copy, controlled(app[0]) as (command, hand):
            hand.clock(NOW)
            with party.server((command, app[1]), copy) as live:
                a = live.login(A, 2)
                order = guild.fields(a, guild.look(a, "/guild/settings"), "disband", guild=1)
                with hand.replacing(live.proc, 1):
                    a.request("/play/guild-disband", order, abandon=True)
            require(guild.contents(copy) == before | {guild.HALL: after[guild.HALL]}, "only the guild write")
            with party.server(app, copy) as live:
                expect(live.login(A, 2).request("/chat/guild"), 403, "CHANNEL_CLOSED")
                require(guild.contents(copy) == after, "same files after recovery")
    return dict(history=50, departed=2, interrupted=1)


def seasonal(app):
    with guild.root(guild.group()) as save:
        for command in (("create", "Frost", "2023-11-14", "2023-12-14"), ("prepare", 1), ("activate", 1)):
            require(run(app, save, NOW, *command)[0] == 0, "season ready")
        with party.server(app, save, known=NAMES) as live:
            a, b = Seat(live, A), Seat(live, B)
            send(b.client, form(b.client, 1, "permanent-only"))
            a.turn("season-join", rev=1, name="Moss")
            require("permanent-only" not in view(a.client, 1).html, "season privacy")
            send(a.client, form(a.client, 1, "season-only"))
            send(a.client, form(a.client, 0, "shared-world"))
            send(b.client, form(b.client, 3, "shared-casino"))
            require("shared-world" in view(b.client).html and "shared-casino" in view(a.client, 3).html, "both realms")
            require("season-only" not in view(b.client, 1).html, "permanent privacy")
        with party.server(app, save, known=NAMES) as live:
            a = Seat(live, A)
            require("season-only" in view(a.client, 1).html, "season restart")
            a.turn("season-switch", rev=1, season=0)
            require("permanent-only" in view(a.client, 1).html, "back home")
        local = (save.parent / "season-1" / FILE).read_bytes()
        require(b"season-only" in local and b"shared-world" not in local, "season file")
    return dict(realms=2)


def thornwall():
    # The same journey to Thornwall as in world_bench, with a named character.
    progress = tuple({2: 45_000, 6: 60_000}.get(i, 0) for i in TRACKS)
    known = sum(1 << i for i in (0, 1, 2, 3, 4, 6, 7, 8, 9))
    hero = hunter(C, 0)
    hero.base[18] = 1
    hero.parts["PR9"] = section(prefix(7, 6, 7, known, progress=progress))
    return hero.encode()


def visit(get, second):
    smith, herb, artisan, gem, guard_name = (
        ("Dorren Ashforge", "Callum Dross", "Sera Voss", "Maren Glint", "Sergeant Hale") if second else
        ("Kessa Ironweld", "Vesper Tain", "Nella Sable", "Orin Facet", "Captain Fen Darrow"))
    hosts = {"/forge": smith, "/workshop": smith, "/map": guard_name, "/inventory": "Bram Holloway",
             "/casino": "Silas Vane", "/quests": "Aldric Voss", "/vex": "Vex"}
    for i, who in enumerate((smith, herb, artisan, artisan, smith, smith, artisan, artisan, gem)):
        hosts["/recipes/"+str(i)] = who
    for path, who in hosts.items():
        require(f'<p class="remark"><strong>{who}</strong>' in get(path), "person at "+path)
    return len(hosts)


def towns(app):
    with guild.root(guild.group() | {guild.CEDAR: thornwall()}) as save:
        with party.server(app, save) as live:
            a, c = live.login(A, 2), live.login(C, 100)
            require("Rowan Delk" in expect(a.request("/"), 200).decode(), "gatherer")
            require("Gavrik Stoneshoulder" in guild.look(a).html, "guild recruiter")
            guild.play(a, "gather", node=0, turns=150)
            guild.play(a, "travel", destination=0)
            with guard(save):
                pages = sum(visit(lambda path: expect(client.request(path), 200).decode(), client == c) for client in (a, c))
            greeting = expect(a.request("/workshop"), 200).decode().split('class="remark">')[1].split("</p>")[0]
            reply = expect(a.request("/play/craft", a.fields(a.rev, recipe=0, quantity=1)), 200).decode()
            require("Kessa Ironweld" in reply and greeting not in reply, "answer after refining")
    return dict(group_pages=pages)


def alone(app):
    with fixture() as save:
        with instance(*app, save.parent, NOW) as (port, _):
            require(request(port, "/chat")[0] == 404, "solo chat closed")
            first = ok(request(port, "/quests"))
            require("Aldric Voss" in first and first == ok(request(port, "/quests")), "one greeting")
        for name, raw in ((A, hunter(A, 0).encode()), (C, thornwall())):
            sibling(save, name).write_bytes(raw)
        with instance(*app, save.parent, NOW) as (port, _):
            require(ok(request(port, "/quests")) == first, "same clock after restart")
            pages = sum(visit(lambda path: ok(request(port, "/c/"+name+path)), name == C) for name in (A, C))
        require(not save.with_name(FILE).exists(), "no solo chat file")
    return dict(solo=True, solo_pages=pages)


def timed(app):
    """One visit on a moving clock. Compare only the banner, never the changing page clock."""
    with fixture() as save, controlled(app[0]) as (command, hand):
        hand.clock(NOW)
        with instance(command, app[1], save.parent, "live") as (port, _):
            def line(delta):
                hand.clock(NOW + delta)
                page = ok(request(port, "/quests"))
                return page.split('class="remark">')[1].split("</p>")[0]

            greeting = line(0)
            with guard(save):
                require(line(9_999) == greeting, "greeting stays")
                idle = line(10_000)
                require(idle != greeting and line(29_999) == idle, "idle starts")
                require(line(30_000) != idle, "new idle line")
                farewell = line(60_000)
                require(farewell != idle and line(179_999) == farewell, "farewell stays")
                require(line(299_999) not in (greeting, farewell), "new visit after two minutes")
    return dict(timed=True)


if __name__ == "__main__":
    try:
        app = tuple(Path(p).resolve() for p in sys.argv[1:])
        print(canonical({**conversation(app), **retry(app), **interrupted(app), **seasonal(app),
                         **towns(app), **alone(app), **timed(app)}))
    except Exception as exc:
        tb, lines = exc.__traceback__, []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("chat_restart failed at lines " + ", ".join(lines))
