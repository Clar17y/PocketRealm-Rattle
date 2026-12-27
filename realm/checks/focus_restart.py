"""Focused journeys on private fixed-clock servers. Never print a page or a save."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html import unescape
from http.client import HTTPException
from pathlib import Path
import re
import sys
from threading import Barrier

from compare import canonical, instance, request
from controlled import controlled
import event_restart as events
import friend_restart as party
from friend_restart import A, B, C, expect, require
from gear_compare import encode
from lifecycle import NOW, fixture, frame, ok, preserved, refused_start, reject
import season_restart as season
from upgrade import resume
from world_compare import prefix
from world_restart import EXPLORE, TRAVEL, veteran


def check_last_page(port, listing, pages):
    # Refresh keeps the requested URL even when the list clamps its page.
    refresh = f'href="{listing}{len(pages)}">Refresh</a>'
    beyond = f'href="{listing}999">Refresh</a>'
    require(pages[-1].count(refresh) == 1, "refresh last page")
    require(pages[-1].replace(refresh, beyond) == ok(request(port, listing+"999")), "last page")


def scout(app, counts, digest, remote, tracking):
    s = veteran()
    # Earlier finds in Forest Edge span three mining pages. Preserve
    # the most recent site's link to the exploration that found it.
    history = s["journey"]
    history["nodes"] = [[i, 0, NOW, 40, 0] for i in range(3, 20)]
    for site in history["sites"]:
        site["id"] += 17
    history["events"][-1][2] += 17
    history["next_id"] += 17
    # Supply one confirmed kill in each region. Bandits live in the first
    # tier of Deep Forest but not in its second.
    s["records"][1].update(mask=1, kills=[1] + [0]*10)
    outer = prefix(2, 1, 0, 15, progress=[12000] + [0]*7,
                   entries=[[15, 0, 0, 0, 1, 1] + [0]*10]) if remote else b""
    focus = (5 if remote else 1) if tracking else (35 if remote else 32)
    tier = 2 if remote else 4
    form = dict(rev=37, turns=100, tier=tier, focus=focus)
    estimate = "/play/estimate-explore"
    with fixture(outer + encode(s)) as save:
        with resume(*app, save, NOW) as port:
            with preserved(save):
                form_page = ok(request(port, "/explore"))
                require('formaction="' + estimate + '"' in form_page, "preview button")
                for path in [EXPLORE, estimate]:
                    for changes, code in [({"focus": 19}, "INVALID_TRACKING_FAMILY"),
                                          ({"focus": 56}, "INVALID_PROSPECTING_RESOURCE"),
                                          ({"focus": 56, "tier": 5}, "INVALID_TIER"),
                                          ({"turns": 99, "tier": 5}, "INVALID_TURNS")]:
                        reject(port, save, path, form | changes, 400, code)
                        counts[code] += 1
                preview = ok(request(port, estimate, form))
                require("Expected Results" in preview and f'value="{focus}" selected' in preview, "preview")
                if not remote:
                    gathered = ok(request(port, "/play/estimate-gather", dict(rev=37, node=0, turns=90)))
                    require("Estimated Yield" in gathered and "3 actions" in gathered, "gather preview")
                    counts["gather"] += 1
                for skill in ("mining", "woodcutting", "foraging"):
                    listing = f"/gathering/{skill}/all/"
                    first = ok(request(port, listing+"1"))
                    require("travel here to gather" in first if remote else "/play/estimate-gather" in first, "distance")
                    ok(request(port, f"/gathering/{skill}/1/1"))
                    if skill == "mining":
                        pages = [first] + [ok(request(port, listing+str(i))) for i in (2, 3)]
                        require([p.count('<article class="panel site find">') for p in pages] == [8, 8, 2], "mining pages")
                        check_last_page(port, listing, pages)
                        if not remote:
                            ids = [int(x) for p in pages for x in re.findall(r'name="node" value="(\d+)"', p)]
                            require(ids == [*range(19, 2, -1), 0], "each place once, newest first")
                        counts["place_pages"] += len(pages)
                require("No encounter sites match" in ok(request(port, "/sites/1/18/recent/1")), "empty family")
                for order in ("danger", "recent"):
                    listing = f"/sites/all/0/{order}/"
                    first = ok(request(port, listing+"1"))
                    n = int(re.search(r"Discovered sites · (\d+)", first)[1])
                    require(n > 8, "more than one page")
                    pages = [first] + [ok(request(port, listing+str(i))) for i in range(2, (n+7)//8+1)]
                    check_last_page(port, listing, pages)
                    require(sum(p.count('<article class="panel site') for p in pages) == n, "all sites")
                    if remote:
                        require(all("Travel to Forest Edge" in p and "/play/room" not in p for p in pages), "only travel")
                    else:
                        ids = [int(x) for p in pages for x in re.findall(r'id="site-(\d+)"', p)]
                        require(ids == list(range(19+n, 19, -1)), "each site once, newest first")
                    counts["pages"] += len(pages)
            answer = ok(request(port, EXPLORE, form))
            require(("Tracking " if tracking else "Prospecting for ") in answer, "focus in journal")
            if remote and tracking:
                require("progress is paused" in answer and "12,000 → 12,000" in answer, "lower tier")
            raw = save.read_bytes()
            header = f"PR53 {tier + 256*focus} 0 ".encode()
            require(raw.count(b"PR53 ") == 1 and header in raw, "remembered")
            counts["tracked" if tracking else "prospected"] += 1
            digest.update(raw)
            reject(port, save, estimate, form, 409, "STALE_FORM")
        with resume(*app, save, NOW, (EXPLORE, form)) as port, preserved(save):
            require(ok(request(port, "/journey")) == answer, "reopened journal")
            counts["stale"] += 2
        for broken in (b"PR53 0 0 ", b"PR53 4294967295 0 ", header[:-2] + b"7 "):
            save.write_bytes(raw.replace(header, broken))
            refused_start(*app, save, NOW, "INVALID_SAVE")
            counts["damaged"] += 1


def interrupt_route(app, counts, before, after, form):
    """Interrupt the single replacement before and after it becomes visible."""
    with controlled(app[0]) as (command, hand):
        hand.clock(NOW)
        for wrote in (0, 1):
            with fixture(before) as save:
                with instance(command, app[1], save.parent, NOW) as (port, proc):
                    # The first request makes the daily backup. Interrupt only
                    # the replacement for travel, after that copy is complete.
                    ok(request(port, "/map"))
                    require(save.read_bytes() == before, "map preserves departure")
                    with hand.replacing(proc, wrote):
                        frame(port, TRAVEL, form, abandon=True)
                require(save.read_bytes() == (after if wrote else before), "whole route or no route")
                copies = list(save.parent.glob(".realm.save.tmp.*"))
                require([p.read_bytes() for p in copies] == ([] if wrote else [after]), "exact pending route")
                with resume(*app, save, NOW) as port:
                    if not wrote:
                        ok(request(port, TRAVEL, form))
                    reject(port, save, TRAVEL, form, 409, "STALE_FORM")
                    require(save.read_bytes() == after, "the exact route once")
                counts["route_kills"] += 1
                counts["stale"] += 1


def ways(app, counts, digest):
    form = dict(rev=37, route=0)
    # The breadcrumb makes hop one free. Its next fare is exactly 50.
    for turns in (49, 50):
        s = veteran()
        s["turns"] = turns
        raw = prefix(2, 1, 0, 15) + encode(s)
        with fixture(raw) as save:
            with resume(*app, save, NOW) as port:
                page = ok(request(port, "/map"))
                require('name="route" value="0"' in page and "Auto-travel to Millbrook (2 hops)" in page, "map")
                reject(port, save, TRAVEL, dict(rev=37, destination=0), 400, "NO_CONNECTION")
                reject(port, save, TRAVEL, form | {"destination": 1}, 400, "INVALID_FORM")
                reject(port, save, TRAVEL, form | {"route": 9}, 400, "ZONE_NOT_DISCOVERED")
                page = ok(request(port, TRAVEL, form))
                together = save.read_bytes()
                if turns == 49:
                    require("The way to Millbrook ended here." in page, "partial journey")
                    counts["partial"] += 1
                else:
                    require("Your way" in page and "Free travel" in page and "Arrived at Millbrook" in page, "free hop")
                    counts["arrived"] += 1
            with resume(*app, save, NOW, (TRAVEL, form)) as port:
                require("Travel log" in ok(request(port, "/travel-log")), "log")
                counts["stale"] += 1
            digest.update(together)
        interrupt_route(app, counts, raw, together, form)
        with fixture(raw) as save, resume(*app, save, NOW) as port:
            ok(request(port, TRAVEL, dict(rev=37, destination=1)))
            if turns == 50:
                ok(request(port, TRAVEL, dict(rev=38, destination=0)))
                # Remove only the free first hop, leaving all other records intact.
                together, removed = re.subn(rb"\bPR53 0 1 2 0 [0-9]+ 0 0 0 0 ", b"", together)
                require(removed == 1, "one completed free hop")
            require(save.read_bytes() == together, "same as separate hops")

    # A paid departure with one HP must stop even if a knockout returns
    # the player to the very town that the whole route aimed for.
    for seed in range(1, 81):
        s = veteran(False, seed)
        s.update(hp=1)
        with fixture(prefix(2, 4, 0, 31) + encode(s)) as save:
            with resume(*app, save, NOW) as port:
                page = ok(request(port, TRAVEL, form))
                end = re.search(r"<h1>(Knocked out|Wounded escape|Clean escape)</h1>", page)
                if not end:
                    continue
                require("Save 38</span>" in page and "Your way" not in page, "stopped on first hop")
                counts["knockout" if end[1] == "Knocked out" else "escape"] += 1
                digest.update(save.read_bytes())
            with resume(*app, save, NOW) as port, preserved(save):
                require(end[0] in ok(request(port, "/travel-log")), "stopped trip")
                if "escape" in end[1]:
                    require("HP Restored" in ok(request(port, "/play/estimate-rest", dict(rev=38, pool=0, turns=10))), "rest")
        if counts["escape"] and counts["knockout"]:
            return
    raise AssertionError("both interrupted outcomes")


def together(app, counts):
    folder = events.campaigns()
    # The first member has seen and defeated a Field Mouse (PR4 row 1).
    head, base = events.player(events.revised(folder[events.FINDER], 3))
    folder[events.FINDER] = head + events.patch(base, {90: 1, 91: 1})
    # As in the Arena campaign, the third member finished Forest Edge
    # and walked to Deep Forest. Seed 5 gives a quiet last hop home.
    third = season.MEMBERS[2]
    head, base = events.player(events.revised(folder[third], 37))
    base = events.patch(base, {20: 5, 249: 30_000, 250: 3})
    last = [NOW, 2500, 2500, 4, 27_500, 0, 0, 0, 0, 100, 100, *[0]*12, 1, 2500, 5, 3, 1, 0, 0, 0, 0]
    folder[third] = head + prefix(2, 1, 0, 15) + base.rstrip().rsplit(b" ", 1)[0] + b" " + " ".join(map(str, last)).encode() + b"\n"
    with events.camp(folder) as save:
        with party.server(app, save, ("party",)) as live:
            members = [live.login(A, 3), live.login(B)]
            gate = Barrier(2)

            def play(pair):
                client, focus = pair
                form = client.fields(client.rev, tier=1, focus=focus, turns=100)
                gate.wait(timeout=10)
                client.rev += 1
                page = client.page(client.request(EXPLORE, form))
                require(("Tracking " if focus == 1 else "Prospecting for ") in page.html, "shared journey")
                expect(client.request(EXPLORE, form), 409, "STALE_FORM")

            with ThreadPoolExecutor(2) as pool:
                list(pool.map(play, zip(members, [1, 33])))
            traveller = live.login(C, 37)
            routes = traveller.page(traveller.request("/map")).values(traveller.base + TRAVEL, "route")
            require("0" in routes, "scoped way home")
            form = traveller.fields(37, route=0)
            traveller.rev = 39
            page = traveller.page(traveller.request(TRAVEL, form)).html
            require("Your way" in page and "Arrived at Millbrook" in page, "party travel")
            expect(traveller.request(TRAVEL, form), 409, "STALE_FORM")
            counts["stale"] += 1
        with party.server(app, save, ("party",)) as live:
            traveller = live.login(C, 39)
            require("Your way" in traveller.page(traveller.request("/travel-log")).html, "reopened party travel")
            counts["party_travel"] += 1
            for name, focus, rev in [(A, 1, 4), (B, 33, 2)]:
                client = live.login(name, rev)
                page = client.page(client.request("/explore")).html
                require(f'value="{focus}" selected' in page, "member's own focus")
                require(f'formaction="{client.base}/play/estimate-explore"' in page, "scoped estimate")
                with party.guard(save):
                    form = client.fields(rev, turns=100, tier=1, focus=focus)
                    preview = client.page(client.request("/play/estimate-explore", form)).html
                    require("Expected Results" in preview, "member's estimate")
                counts["members"] += 1
                counts["stale"] += 1


def interruption(app, counts, digest):
    # Run the find once to establish the complete directory, then kill
    # immediately after the shared decision or after writing the member.
    folder = events.finder()
    with events.camp(folder) as save:
        with party.server(app, save, ("party",)) as live:
            a = live.login(A, 3)
            form = a.fields(3, tier=1, turns=2500, focus=32)
            a.rev = 4
            page = a.page(a.request(EXPLORE, form)).html
            require("You triggered a world event" in page and "Prospecting for" in page, "focused find")
        after = {p.name: row[2] for p, row in party.saves(save).items()}
    # The notice is published after the shared decision. Interrupted journeys
    # resume that decision without repeating the announcement.
    title, about = re.search(r"You triggered a world event: <b>([^<]+)</b> — ([^<]+) <a", page).groups()
    message = f"New event in Forest Edge: {unescape(title)} — {unescape(about)}"
    require(after.pop(events.CHAT) == events.announcements([(NOW, 0, message)])[events.CHAT], "one announcement")
    require({p for p in after.keys() | folder.keys() if folder.get(p) != after.get(p)}
            == {events.EVENTS, events.FINDER}, "only two files before the announcement")
    pending = events.events_file(events.QUIET, (1, 2500 | (32 << 16), 1, NOW, folder[events.FINDER]))
    with controlled(app[0]) as (command, hand):
        hand.clock(NOW)
        for wrote in (1, 2):
            with events.camp(folder) as save:
                with party.server((command, app[1]), save, ("party",)) as live:
                    a = live.login(A, 3)
                    with hand.replacing(live.proc, wrote):
                        try:
                            a.request(EXPLORE, a.fields(3, tier=1, turns=2500, focus=32))
                        except (OSError, HTTPException):
                            pass
                        else:
                            raise AssertionError("answer before interruption")
                expected = folder if wrote == 1 else after
                events.killed(save, expected | {events.EVENTS: pending}, False)
                events.again(app, save, after)
                with party.server(app, save, ("party",)) as live:
                    a = live.login(A, 4)
                    expect(a.request(EXPLORE, a.fields(3, tier=1, turns=2500, focus=32)), 409, "STALE_FORM")
                    events.verify(save, after)
                counts["kills"] += 1
                counts["stale"] += 1
    digest.update(after[events.FINDER])
    digest.update(after[events.EVENTS])


def seasonal(app, counts):
    story = season.Story(app)
    with season.root(story.state) as save:
        for step in (("create", "Frost", "2023-11-14", "2023-12-14T18:00"), ("prepare", 1), ("activate", 1)):
            require(season.run(app, save, NOW, *step)[0] == 0, "prepare season")
        with party.server(app, save, season.RESUME, known=season.NAMES) as live:
            seat = season.Seat(live, A)
            seat.turn("season-join", rev=1, name="Moss")
            before = season.files(save)
            require("Expected Results" in seat.act("estimate-explore", tier=1, focus=32, turns=100), "season preview")
            require(not season.changed(before, save), "read-only estimate")
            require("Prospecting for" in seat.act("explore", tier=1, focus=32, turns=100), "season journey")
            key = season.inside(1, season.MEMBERS[0])
            require(season.changed(before, save) == {key}, "permanent character untouched")
        with party.server(app, save, season.RESUME, known=season.NAMES) as live:
            seat = season.Seat(live, A)
            require("Prospecting for" in seat.get("/journey"), "reopened season")
            counts["season"] += 1


def run(binary, assets):
    app = binary.resolve(), assets.resolve()
    counts, digest = Counter(), sha256()
    failures = []

    def play(case, *args):
        # Each case owns a fresh directory. Diagnose independent failures
        # together without ever echoing a response or an exception's text.
        try:
            case(app, counts, *args)
        except Exception as exc:
            frames = []
            tb = exc.__traceback__
            while tb:
                frames.append(f"{Path(tb.tb_frame.f_code.co_filename).name}:{tb.tb_lineno}")
                tb = tb.tb_next
            failures.append(f"{case.__name__} {type(exc).__name__} in " + " ".join(frames))

    for remote in (False, True):
        for tracking in (False, True):
            play(scout, digest, remote, tracking)
    play(ways, digest)
    play(together)
    play(interruption, digest)
    play(seasonal)
    if failures:
        sys.exit("\n".join(failures))
    return dict(counts=dict(counts), saves_sha256=digest.hexdigest())


if __name__ == "__main__":
    print(canonical(run(*map(Path, sys.argv[1:]))))
