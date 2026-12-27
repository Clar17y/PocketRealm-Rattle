"""Play shop purchases in disposable solo and party folders. No live accounts."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
import signal
import sys
from threading import Barrier
from unittest.mock import patch as replace

import arrival_restart as named
import friend_restart as party
import guild_restart as guild
import journey_restart as journey
import outfit_restart as outfit
import token_restart as tokens
from build_restart import player
from compare import canonical, check, instance, request
from controlled import controlled
from hunt_restart import patch
from lifecycle import error, fixture, ok, preserved, refused_start, reject
from talents_restart import race
from token_restart import BUY, SHOP
from work_bench import town

# Use the earlier driver's claimed quest awards. Supply a level and enough
# revisions for those awards, and a fresh named character's other records.
REV = 2000
COST = {0: 40, 1: 40, 2: 35, 3: 35, 4: 75, 5: 25, 6: 25, 7: 30, 8: 30,
        9: 30, 10: 20, 11: 15, 12: 10, 13: 35, 14: 30}


def funded(state, name):
    head, base = player(party.campaign(name))
    body = head + patch(base, {0: REV, 22: 1000000, 23: 104})
    return tokens.envelope(state, body)


def form(page, item, target=None):
    found = []
    for path, controls in page.forms:
        fields = {a["name"]: a.get("value") for a in controls}
        if path.endswith(BUY) and fields.get("item") == str(item):
            if target is not None:
                check("chooser", list(fields)[-1], "target")
                fields["target"] = str(target)
            found.append((path, fields))
    check("one confirmation", len(found), 1)
    return found[0]


def read(port, name, rev, balance):
    page = named.scoped(request(port, "/c/" + name + SHOP), name, rev)
    check("balance", f"Quest tokens · {balance:,} available" in page.html, True)
    for item in COST:
        check("product card", f'id="scroll-{item}"' in page.html, True)
    return page


def stock(raw):
    words = raw.split()
    first = words.index(b"PR52")
    return list(map(int, words[first+1:first+39]))


def travel_after_poison(app, state):
    # Replay the outfit campaign's win at zero HP with enough quest tokens
    # to buy either trip. Only a saved heal can make the two offers usable.
    at = state["board"]["updated"]
    with replace.object(outfit, "NOW", at):
        outer, base = player(outfit.spiders())
    with fixture(tokens.envelope(state, outer + patch(base, {0: REV}))) as save:
        with tokens.resume(*app, save, at) as port:
            room = outfit.submit(port, outfit.WORLD_ROOM, REV, site=3)
            check("poison victory", "poison took your last HP" in room, True)
        for elapsed, hp in [(1666, 0), (1667, 1)]:
            with preserved(save), tokens.resume(*app, save, at + elapsed) as port:
                check("passive health", outfit.hp(port), (hp, 125, None))
                for order in [dict(item=11, target=3), dict(item=12)]:
                    reject(port, save, BUY, dict(rev=REV+1, **order), 400, "IS_RECOVERING")


def exhaust(app, state, digest):
    # Replay the earlier multi-ambush journey. Supply one remaining shield
    # charge and use Combat Power as a counter for all the fights in the trip.
    at = state["board"]["updated"]
    base = patch(journey.field(48), {0: REV, 22: 1000000, 23: 99})
    with fixture(tokens.envelope(state, base)) as save:
        with tokens.resume(*app, save, at) as port:
            for i, item in enumerate((8, 10)):
                ok(request(port, BUY, dict(rev=REV+i, item=item)))
        fields = save.read_bytes().split()
        shield = fields.index(b"PR52") + 5 + 3*7
        check("fresh shield", fields[shield], b"50")
        fields[shield] = b"1"
        save.write_bytes(b" ".join(fields) + b"\n")
        post = journey.EXPLORE, dict(journey.OFFER, rev=REV+2)
        with tokens.resume(*app, save, at) as port:
            ok(request(port, *post))
            data = stock(save.read_bytes())
            fights = 50 - data[4+3*5]
            check("several ambushes", fights > 1, True)
            check("shield exhausted", data[4+3*7], 0)
            digest.update(save.read_bytes())
        with tokens.resume(*app, save, at, post) as port, preserved(save):
            report = ok(request(port, "/journey"))
            check("whole journey", f"Combat Power Scroll · first {fights} fights" in report, True)
            check("first fight only", "Durability Shield Scroll · first fight" in report, True)
            ok(request(port, SHOP))
        return fights


def solo(app, state, orders, digest):
    name = party.A
    at = state["board"]["updated"]
    balance = state["balance"]
    rev = REV
    old = funded(state, name)
    check("old record", b"PR52 " in old, False)
    retry = None
    path = "/c/" + name + BUY
    with fixture(named.ROOT) as save:
        target = named.sibling(save, name)
        target.write_bytes(old)
        for item in orders:
            with instance(*app, save.parent, at) as (port, proc):
                with preserved(target):
                    page = read(port, name, rev, balance)
                    if retry:
                        error(request(port, *retry), 409, "STALE_FORM")
                    else:
                        for code, values, status in [
                            ("MISSING_TARGET_ZONE", dict(item=11), 400),
                            ("MISSING_TARGET_MOB", dict(item=13), 400),
                            ("MOB_NOT_FOUND", dict(item=13, target=107), 404),
                            ("ZONE_NOT_FOUND", dict(item=11, target=11), 404),
                            ("ZONE_NOT_DISCOVERED", dict(item=11, target=7), 400),
                            ("INVALID_FORM", dict(item=5, target=0), 400),
                        ]:
                            error(request(port, path, dict(player=name, rev=rev, **values)), status, code)
                    if item == 13:
                        # A direct request accepts even a creature with no prior victory.
                        retry = (path, dict(player=name, rev=rev, item=item, target=0))
                    else:
                        retry = form(page, item, 0 if item == 11 else None)
                before = target.read_bytes()
                try:
                    reply = ok(request(port, *retry))
                except AssertionError as exc:
                    exc.add_note(f"product {item}, revision {rev}")
                    raise
                rev += 1
                balance -= COST[item]
                check("price", f"Spent {COST[item]} tokens" in reply, True)
                check("revision", f"<span>Save {rev}</span>" in reply, True)
                raw = target.read_bytes()
                check("published", raw != before, True)
                digest.update(raw)
                with preserved(target):
                    error(request(port, *retry), 409, "STALE_FORM")
                    if item in (0, 5):
                        code = "WEEKLY_LIMIT_REACHED" if item == 0 else "BUFF_ALREADY_ACTIVE"
                        error(request(port, path, dict(player=name, rev=rev, item=item)), 400, code)
                    read(port, name, rev, balance)
                # The debit and effect share one replacement. Kill the server
                # between that durable write and the next purchase.
                if item == orders[0]:
                    proc.kill()
                    check("killed", proc.wait(timeout=5), -9)
        with instance(*app, save.parent, at) as (port, _):
            with preserved(target):
                read(port, name, rev, balance)
                error(request(port, *retry), 409, "STALE_FORM")
                check("same bytes after restart", target.read_bytes() == raw, True)
            if 8 in orders:
                reply = ok(request(port, "/c/"+name+"/play/fight", dict(player=name, rev=rev, mob=0)))
                check("report", "Iron Skin Scroll" in reply, True)
                data = stock(target.read_bytes())
                check("one use per fight", [data[4+3*i] for i in (5,6,7)], [49]*3)
                digest.update(target.read_bytes())
                rev += 1
        with instance(*app, save.parent, at) as (port, _), preserved(target):
            read(port, name, rev, balance)


def batches(app, state, digest):
    # A named hero's six starter units have decayed by the fifth day of
    # earning tokens. Take a legacy character to a fresh deposit instead.
    base = town(tokens.HERO, REV)
    base.update(character_xp=1000000, attributes=99)
    at = state["board"]["updated"]
    monday = state["board"]["week"] + 7 * 86400000
    with fixture(tokens.envelope(state, tokens.packed(base))) as save:
        with tokens.resume(*app, save, at) as port:
            for i, item in enumerate((5, 6, 7)):
                ok(request(port, BUY, dict(rev=REV+i, item=item)))
            ok(request(port, "/play/travel", dict(rev=REV+3, destination=1)))
            ok(request(port, "/play/gather", dict(rev=REV+4, node=0, turns=300)))
            data = stock(save.read_bytes())
            check("one gathering order", [data[4+3*i] for i in (2,3,4)], [99,49,30])
            reject(port, save, BUY, dict(rev=REV+5, item=2), 400, "WINDOW_NOT_EXPIRED")
            ok(request(port, "/play/travel", dict(rev=REV+5, destination=0)))
            ok(request(port, "/play/craft", dict(rev=REV+6, recipe=0, quantity=2)))
            data = stock(save.read_bytes())
            check("one crafting order", [data[4+3*i] for i in (2,3,4)], [98,49,29])
            digest.update(save.read_bytes())
        with tokens.resume(*app, save, monday) as port:
            with preserved(save):
                page = ok(request(port, SHOP))
                check("new week", page.count("0 / 2 this week"), 9)
                check("older charges", "98 uses left" in page, True)
            reject(port, save, BUY, dict(rev=REV+7, item=5), 400, "BUFF_ALREADY_ACTIVE")
            # The Monday purchase limit has reset, but the last craft was
            # just before midnight on Sunday. Its skill window stays active.
            reject(port, save, BUY, dict(rev=REV+7, item=2), 400, "WINDOW_NOT_EXPIRED")
        boundary = at + 12 * 3600000
        with tokens.resume(*app, save, boundary-1) as port:
            reject(port, save, BUY, dict(rev=REV+7, item=2), 400, "WINDOW_NOT_EXPIRED")
        with tokens.resume(*app, save, boundary) as port:
            ok(request(port, BUY, dict(rev=REV+7, item=2)))
            data = stock(save.read_bytes())
            check("paid after reset", [data[0], data[1], data[6], data[9]], [monday,115,1,0])
            digest.update(save.read_bytes())


def interrupted(app, raw, paid, at, post):
    # The price and the effect share one replacement. Stop on each side of
    # it before any reply, then try the very same form with a fresh process.
    for replaced in (0, 1):
        with fixture(raw) as save, controlled(app[0]) as (program, hand):
            hand.clock(at)
            with instance(program, app[1], save.parent, at) as (port, proc):
                # The first request of a day also puts a copy of the folder in place.
                with preserved(save):
                    ok(request(port, SHOP))
                hand.stop(replaced)
                try:
                    request(port, *post)
                except (OSError, HTTPException):
                    check("stopped at replacement", proc.wait(timeout=10), -signal.SIGKILL & 255)
                else:
                    raise AssertionError("reply before interruption")
            check("published purchase", save.read_bytes() == (paid if replaced else raw), True)
            parts = list(save.parent.glob(".realm.save.tmp.*"))
            check("unpublished purchase", len(parts), 1 - replaced)
            if parts:
                check("complete temporary file", parts[0].read_bytes() == paid, True)
            with tokens.resume(*app, save, at) as port:
                if not replaced:
                    ok(request(port, *post))
                reject(port, save, *post, 409, "STALE_FORM")
                check("one debit after interruption", save.read_bytes() == paid, True)


def limits(app, plan, digest):
    # The older quest fixture has a full set of unexpired dens. A new PR52
    # would exceed the file limit, even though the character can pay.
    event = plan["events"][-1]
    at = event["at"]
    with fixture(tokens.crowded_board(event["before"], at)) as save, tokens.resume(*app, save, at) as port:
        reject(port, save, BUY, dict(rev=2000, item=5), 400, "CAMPAIGN_LIMIT")
    # Also try the exact price on a short legacy save without a name.
    state = plan["initial"]
    raw = tokens.envelope(state, patch(tokens.packed(tokens.town()), {0: REV, 22: 67600, 23: 25}))
    post = BUY, dict(rev=REV, item=5)
    with fixture(raw) as save:
        with tokens.resume(*app, save, at) as port:
            reject(port, save, BUY, dict(rev=REV, item=7), 400, "INSUFFICIENT_TOKENS")
            ok(request(port, *post))
            paid = save.read_bytes()
            data = stock(paid)
            check("exact balance and uses", (data[1], data[8:11]), (25, [1, 1, 100]))
            digest.update(paid)
        good = paid.split()
        offset = good.index(b"PR52")
        for index, value in [(2, b"24"), (11, b"101")]:
            bad = good.copy()
            bad[offset+index] = value
            save.write_bytes(b" ".join(bad)+b"\n")
            refused_start(*app, save, at, "INVALID_SAVE")
    interrupted(app, raw, paid, at, post)
    # Compare the whole file with one ordinary purchase, including after
    # losing the response or submitting the last 25 tokens from two tabs.
    for lose_reply in (False, True):
        with fixture(raw) as save:
            with tokens.resume(*app, save, at) as port:
                if lose_reply:
                    named.unread(port, *post, save)
                else:
                    race(port, [post, post])
            with tokens.resume(*app, save, at, post):
                check("one durable debit and effect", save.read_bytes() == paid, True)


def together(app, state, digest):
    members = [(party.A, guild.ALDER), (party.B, guild.BRIAR)]
    records = guild.group()
    for name, file in members:
        records[file] = funded(state, name)
    with guild.root(records) as save, replace.object(party, "NOW", state["board"]["updated"]):
        with party.server(app, save) as live:
            clients = [live.login(name, REV) for name, _ in members]
            barrier = Barrier(2)
            def buy(client):
                page = client.page(client.request(SHOP))
                _, fields = form(page, 5)
                barrier.wait(timeout=10)
                party.expect(client.request(BUY, fields), 200)
                party.expect(client.request(BUY, fields), 409, "STALE_FORM")
            with guild.writes(save, guild.ALDER, guild.BRIAR), ThreadPoolExecutor(2) as workers:
                list(workers.map(buy, clients))
        with party.server(app, save, ("party",)) as live:
            for name, file in members:
                client = live.login(name, REV+1)
                page = client.page(client.request(SHOP))
                check("member charge", "100 uses left" in page.html, True)
                raw = save.with_name(file).read_bytes()
                check("one purchase", stock(raw)[1], 25)
                digest.update(raw)


def run(app):
    plans = tokens.reference(None)
    state = plans["pair"]["initial"]
    digest = sha256()
    groups = [[5, 8, 9, 10, 6, 7], [2, 0, 1, 11, 12], [13, 14, 4, 3]]
    # Each fixture has its own folder. Report independent failures together.
    failures = []
    def play(case, *args):
        try:
            return case(app, *args)
        except Exception as exc:
            failures.append(exc)
    play(limits, plans["exact"], digest)
    for orders in groups:
        play(solo, state, orders, digest)
    play(batches, state, digest)
    play(travel_after_poison, state)
    fights = play(exhaust, state, digest)
    play(together, state, digest)
    if failures:
        raise ExceptionGroup("shop campaigns", failures)
    # Five exact-price purchases, four in batches, two before exploring
    # and one for each member, in addition to the catalogue.
    products = sorted(item for group in groups for item in group)
    check("catalogue", products, sorted(COST))
    return dict(purchases=len(products)+5+4+2+2, products=products, kills=len(groups)+2, simultaneousMembers=2,
                stoppedBeforeReplace=True, stoppedAfterReplace=True,
                ambushes=fights, shielded=1,
                repeated=True, staleAfterRestart=True, lostReply=True, simultaneousRetry=True,
                saves_sha256=digest.hexdigest())


if __name__ == "__main__":
    print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
