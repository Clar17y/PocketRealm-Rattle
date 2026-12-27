"""Forecast two synthetic campaigns before any optional Linux loopback checks.

python3 -B realm/checks/gift_restart.py --reference-only --game game
python3 -B realm/checks/gift_restart.py BINARY ASSETS [--game PATH]

The root has 4,999 supplied kills. The named owner already has an earned
award, a paid point reward, a starter buckler and 24 spare legacy gloves.
Neither history is a projection of play from creation.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess

import arrival_restart as named
from artisan_restart import PIN, birth
from badge_restart import must_detect
from build_restart import journal, player
from compare import ROOT, canonical, check, request
from forge_restart import ROLL, UP
from gear_restart import EQUIP, FIGHT, REMOVE
from hunt_bench import mouse
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_compare import LIMIT
from lifecycle import NOW, REST, error, fixture, ok, preserved, receipt as rest_receipt, refused_start
from outfit_restart import DISCARD, SELL, rack, tracked, worn
from quest_restart import scope
import reward_restart as reward
from reward_restart import (CLAIM, PAGE, State, Step, fields, form, header, post,
                            rendered, replace_fields, update)
from talents_restart import race
from upgrade import resume
from world_restart import TRAVEL

AWARD, KIND = 54, 144
DETAIL = PAGE + "/detail/54"
DEPOSIT, WITHDRAW = "/play/deposit", "/play/withdraw"
EQUIPMENT, STORAGE = "/equipment", "/storage"


def reference(game, seed):
    cmd = ["node", Path(__file__).with_name("gift-plans.mjs"), "--game", game, "--seed", str(seed)]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("pinned fixture", data["revision"], PIN)
    check("family mapping", data["gifts"], [[54+3*i, 144+i] for i in range(19)])
    plain = data["plain"]
    check("unarmed control", (plain["initiative"], tuple(map(tuple, plain["rounds"])),
                              plain["drops"], plain["word"]), mouse(seed))
    check("changed tape", plain["rounds"] != data["fight"]["rounds"], True)
    return data


def full_bag(paid, capacity):
    # Copy the vermin records and the paid achievement book. A named
    # PR5 with its untouched starting site cannot already have cache gear.
    # Supply a PR6 after abandoning that site, with no recorded room fight.
    old = fields(paid.raw)
    edits = {0: paid.rev, 1: 64800, 22: old[22], 23: old[23]+5, 252: capacity}
    edits.update({i: old[i] for i in range(72, 102)})
    head, _ = player(birth())
    base = fields(update(birth(), edits))
    check("starting discovery", base[249:252], [0, 0, 4])
    # Two empty room fields before the journey. Then zero nodes, sites,
    # site changes and retained exploration report.
    values = base[:249] + [0, 0] + base[249:272] + [0, 0, 0, 0]
    raw = player(paid.raw)[0] + head + header("PR6", values).rstrip() + b"\n"
    return State(raw, paid.at, paid.view)


def lifecycle(start, plan, *, name=""):
    """Write each snapshot from a fixed earned book and explicit inventory."""
    serial = 2 if name else 1
    item = tracked(serial, KIND, 5)
    prefix, base = player(start.raw)
    if name:
        check("starter rack", prefix.endswith(rack(2, [named.BUCKLER])), True)
        prefix = prefix.removesuffix(rack(2, [named.BUCKLER]))
    issue_rev, issue_at = start.rev+1, start.at+1
    at, current, history, rounds = issue_at, 20000, {}, start.rounds
    previous = start
    cargo = dict(item=item+18, quantity=1)

    def move(page, path, place, **args):
        nonlocal previous
        rev = previous.rev+1
        retired = place == "retired"
        delivery = [1, AWARD, serial, issue_rev, issue_at, rev if retired else 0, at if retired else 0]
        rows = [named.BUCKLER] if name else []
        if not retired:
            rows.append((item, current, 200, int(place == "worn")))
        stash = header("PR8", [1, 0, 1, item, 0]) if place == "stash" else b""
        # The inherited book has one mask pair and seven sorted award triples.
        book = {1: at, 3: 1+int(bool(name)), 10: 100 if history else 50, 36: 1}
        raw = header("PR26", delivery) + replace_fields(prefix + base, b"PR24", book)
        head, inner = player(raw)
        raw = head + rack(serial+1, rows, history) + stash + patch(inner, {0: rev})
        view = dict(start.view, place=place, current=current, unclaimed=start.view["unclaimed"]-1)
        state = State(raw, at, view, rounds)
        step = Step(previous, state, page, path, args)
        previous = state
        return step

    yield move(DETAIL, CLAIM, "bag", achievement=AWARD)
    yield move(EQUIPMENT, EQUIP, "worn", item=item)
    if not name:
        # A second direct victory, now with working gloves. Bank and pools
        # advance one second from the rested save, as in reward_restart.hunter.
        at = NOW+1000
        x = fields(base)
        fight = plan["fight"]
        rounds = tuple(map(tuple, fight["rounds"]))
        history = {1: worn(gloves=KIND)}
        current = plan["current"]
        base = patch(base, {1: x[1]+1-50, 3: at, 5: rounds[-1][1], 6: at, 7: 93, 8: at, 10: at,
                            20: fight["word"], 22: x[22]+1, 63: x[63]+4, 64: x[64]+4,
                            67: x[67]+fight["drops"][0], 68: x[68]+fight["drops"][1],
                            91: x[91]+1, 237: at, 245: fight["initiative"]})
        yield move("/hunt", FIGHT, "worn", mob=1)
    yield move(EQUIPMENT, REMOVE, "bag", slot=100+plan["slot"])
    if not name:
        base = patch(base, {17: 0, 18: 1})
        yield move("/map", TRAVEL, "bag", destination=0)
        yield move(STORAGE, DEPOSIT, "stash", **cargo)
        yield move(STORAGE, WITHDRAW, "bag", **cargo)
    discard = move(STORAGE, DISCARD, "retired", **cargo, stash=0)
    yield discard
    if not name:
        # The next action must preserve the old retirement revision.
        gone = discard.after
        back = update(gone.raw, {0: gone.rev+1, 17: 1, 18: 0})
        yield Step(gone, State(back, at, gone.view, rounds), "/map", TRAVEL, dict(destination=1))


def corruptions(games):
    hunt = games["hunt"]
    grant = next(s.after for s in hunt if s.path == CLAIM)
    stored = next(s.after for s in hunt if s.path == DEPOSIT)
    retired = next(s.after for s in hunt if s.path == DISCARD)
    owner = games["full"][0].after
    item = tracked(1, KIND, 5)
    row = (item, 20000, 200, 0)
    for label, edit in {
        "empty": {0: 0}, "too many": {0: 20}, "foreign award": {1: 57},
        "point award": {1: 3}, "zero serial": {2: 0}, "unissued": {2: 2},
        "full number": {2: item}, "activation": {3: 10001}, "future revision": {3: grant.rev+1},
        "before unlock": {4: NOW-1}, "future issue": {4: grant.at+1},
        "partial retirement": {5: grant.rev}, "orphan time": {6: grant.at},
    }.items():
        yield label, grant, patch(grant.raw, edit)
    missing = grant.raw[grant.raw.index(b"PR24 "):]
    yield "no delivery", grant, missing
    yield "unsourced gear", grant, patch(missing, {3: 0, 36: 0})
    yield "unclaimed delivery", grant, replace_fields(grant.raw, b"PR24", {3: 0, 36: 0})
    yield "bonus credit", grant, update(grant.raw, {23: 100})
    for label, edit in {
        "early allocator": {0: 1}, "rare": {2: item-2}, "wrong family": {2: item+5},
        "drop for gift": {2: tracked(1, 7, 5)}, "overfull": {3: 20001},
        "oversized": {4: 201}, "bad worn flag": {5: 2},
    }.items():
        yield label, grant, replace_fields(grant.raw, b"PR12", edit)
    for label, replacement in [
        ("missing live", rack(2)),
        ("extra copy", rack(3, [row, (item+1000, *row[1:])])),
        ("duplicate serial", rack(2, [row, (tracked(1, 7), 8000, 80, 0)])),
    ]:
        yield label, grant, grant.raw.replace(rack(2, [row]), replacement)
    yield "dangling stash", stored, replace_fields(stored.raw, b"PR8", {3: item+1000})
    yield "retired but present", stored, patch(stored.raw, {5: stored.rev, 6: stored.at})
    for label, edit in {
        "active but gone": {5: 0, 6: 0}, "same revision": {5: grant.rev},
        "future retirement": {5: retired.rev+1}, "backdated retirement": {6: NOW},
        "postdated retirement": {6: retired.at+1},
    }.items():
        yield label, retired, patch(retired.raw, edit)
    yield "reused after retirement", retired, retired.raw.replace(
        rack(2, past={1: worn(gloves=KIND)}), rack(2, [(tracked(1, 7), 8000, 80, 0)], {1: worn(gloves=KIND)}))
    # Keep the entire tape, player stats and award times. Only the recorded
    # departure moves back, strictly before issuance (equal ms are ambiguous).
    yield "late issue", retired, update(retired.raw, {237: NOW})
    yield "starter serial", owner, patch(owner.raw, {2: 1})
    yield "paid twice", owner, patch(owner.raw, {3: owner.rev-1})
    yield "gift as points", owner, replace_fields(owner.raw, b"PR25", {1: AWARD})
    yield "named deficit", owner, update(owner.raw, {23: fields(owner.raw)[23]-1})


def audit(raw, at):
    """Read back the specific book, rack and source invariants used here."""
    x = fields(raw)
    head, _ = player(raw)
    records = {}
    for part in re.split(rb" (?=PR\d+ )", head):
        tag, *values = part.split()
        records[tag] = values
    owner = b"PR14" in records
    book = list(map(int, records[b"PR24"]))
    check("award layout", book[12:16], [1, 0, 6, 7])
    awards = {i: (when, flag) for i, when, flag in zip(book[16::3], book[17::3], book[18::3])}
    check("issued", b"PR26" in records, True)
    check("claimed", {i for i, (_, flag) in awards.items() if flag}, {3, AWARD} if owner else {AWARD})
    check("claim count", book[3], 1+int(owner))
    check("point credit", x[23], 106 if owner else 99)
    count, award, serial, rev, issued, end, retired = map(int, records[b"PR26"])
    check("one grant", (count, award, serial), (1, AWARD, 2 if owner else 1))
    check("issue ordering", book[2]+1 < rev <= x[0] and awards[award][0] <= issued <= book[1] <= at, True)
    if owner:
        n, i, paid, when = map(int, records[b"PR25"])
        check("point record", (n, i, paid < rev, when <= issued), (1, 3, True, True))
    else:
        check("no payment", b"PR25" in records, False)
    if end or retired:
        check("retirement order", rev < end <= x[0] and issued <= retired <= at, True)
    next_id, size, *rest = map(int, records[b"PR12"])
    check("allocator and stock", (next_id, size), (serial+1, serial-bool(end)))
    if owner:
        check("starter", tuple(rest[:4]), named.BUCKLER)
        rest = rest[4:]
    item = 1_000_000_000 + 1000*(serial-1) + 5*(144+(award-54)//3)
    if not end:
        identity, current, maximum, equipped, *rest = rest
        check("live item", (identity, maximum, 0 < current <= maximum*100, equipped in (0, 1)),
              (item, 200, True, True))
    if b"PR8" in records:
        check("stashed live gear", (list(map(int, records[b"PR8"])), end), ([1, 0, 1, item, 0], 0))
    if rest != [0]:
        check("direct history", rest, [1, *worn(gloves=KIND)])
        check("departure", issued <= x[237] <= (retired or at), True)


def offered(page, attempt):
    path, args = attempt
    args = named.priced(args)
    forms = re.findall(r"<form\b.*?</form>", page.html, re.S)
    check("parsed forms", len(forms), len(page.forms))
    matches = []
    for html, (action, controls) in zip(forms, page.forms):
        if path != action or sorted(c["name"] for c in controls) != sorted(args):
            continue
        values = {}
        for c in controls:
            key = c["name"]
            value = str(args[key])
            if key == "quantity" and c.get("type") == "number":
                if not int(c["min"]) <= int(value) <= int(c["max"]):
                    break
            elif c.get("type") != "hidden" or c.get("value") != value:
                break
            values[key] = value
        else:
            if path.endswith(CLAIM):
                check("gear button", len(re.findall(r"<button\b[^>]*>\s*Claim gear\s*</button>", html)), 1)
            matches.append((path, values))
    check("one action " + str(attempt), len(matches), 1)
    return matches[0]


def receipt(html, title, item):
    expected = f"Reward claimed · Legendary {title} #{item}"
    text = unescape(re.sub(r"<[^>]+>", "", html))
    check("one receipt", text.count("Reward claimed ·"), 1)
    check("delivered identity", bool(re.search(re.escape(expected)+r"(?!\d)", text)), True)


def controls(games, bad, plan):
    digest = sha256()
    positives = set()
    for key, steps in games.items():
        old = steps[0].before
        positives.add(old.raw)
        digest.update(old.raw)
        grant = None
        for step in steps:
            state = step.after
            check("continuous " + key, step.before, old)
            check("revision", state.rev, old.rev+1)
            check("clock", state.at >= old.at, True)
            x, y = fields(old.raw), fields(state.raw)
            if step.path == FIGHT:
                check("victory", (x[91]+1, state.rounds[-1][-1]), (y[91], 0))
                check("family kills", sum(y[76:87])+sum(y[91:102]), 5001 if grant else 5000)
            if step.path == CLAIM:
                check("earned", AWARD in old.view["owned"], True)
                check("first claim", grant, None)
                grant = state
                check("new delivery", b"PR26 " in old.raw, False)
                check("pristine", state.view["current"], 20000)
            if grant:
                audit(state.raw, state.at)
                check("permanent issue", state.raw.split()[:6], grant.raw.split()[:6])
                if old.view.get("place") == "retired":
                    check("permanent retirement", state.raw.split()[:8], old.raw.split()[:8])
                elif step.path == DISCARD:
                    check("retired now", list(map(int, state.raw.split()[6:8])), [state.rev, state.at])
                else:
                    item = tracked(2 if key == "full" else 1, KIND, 5)
                    row = (item, state.view["current"], 200, int(state.view["place"] == "worn"))
                    check("live row", b" ".join(str(n).encode() for n in row) in state.raw, True)
                if step.path not in (FIGHT, TRAVEL):
                    check("unchanged resources", y[1:], x[1:])
            digest.update(state.raw)
            positives.add(state.raw)
            old = state
        check("terminal state", old.view["place"], "retired")
    check("unique corruptions", len(set(raw for _, _, raw in bad)), len(bad))
    for label, state, raw in bad:
        check("known source " + label, state.raw in positives and raw not in positives, True)
        must_detect(label, compare_bytes, raw, state.raw)
        must_detect(label, audit, raw, state.at)
        digest.update(raw)
    for raw in positives | {raw for _, _, raw in bad}:
        check("bounded save", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)

    html = ('<form method="post" action="/play/achievement-claim"><input type="hidden" name="rev" value="9">'
            '<input type="hidden" name="terms" value="0-0-0">'
            '<input type="hidden" name="achievement" value="54"><button>Claim gear</button></form>')
    attempt = form("", 9, CLAIM, achievement=AWARD)
    offered(named.Page(html), attempt)
    for wrong in (html*2, html.replace('"9"', '"8"'), html.replace("0-0-0", "5-0-0"),
                  html.replace("54", "57"), html.replace("gear", "points")):
        must_detect("wrong form", offered, named.Page(wrong), attempt)
    title, item = plan["name"], tracked(1, KIND, 5)
    message = f"Reward claimed · Legendary {title} #{item}"
    receipt(message.replace("'", "&#39;"), title, item)
    for wrong in (message*2, message+"0", message.replace("Legendary", "Rare"), message.replace(title, "Boots")):
        must_detect("wrong grant", receipt, wrong, title, item)
    return digest.hexdigest()


def check_rounds(html, state):
    rows = re.findall(r"<summary>Round (\d+) <span>(\d+) HP · (\d+) HP</span>", html)
    check("mouse rounds", tuple(tuple(map(int, row)) for row in rows), state.rounds)


def inspect(port, name, state, plan, logs):
    """Check the original forms, working stats, history and fresh-revision refusals."""
    rev, view, x = state.rev, state.view, fields(state.raw)
    prefix = scope(name)
    item = tracked(2 if name else 1, KIND, 5)
    place = view.get("place")
    pages = {}

    def get(path):
        if path not in pages:
            pages[path] = rendered(request(port, prefix+path), name, rev)
        return pages[path]

    def deny(path, code, status=400, **args):
        response = request(port, *form(name, rev, path, **args))
        error(response, status, code)
        check("no false receipt", b"Reward claimed" in response[1], False)

    page = get(PAGE)
    if b"PR24 " not in state.raw:
        deny(CLAIM, "TRACKING_REQUIRED", achievement=AWARD)
    else:
        check("unclaimed", re.findall(r"(\d+) unclaimed\b", page.html), [str(view["unclaimed"])])
        deny(CLAIM, "NOT_UNLOCKED", achievement=57)
        available = AWARD in view["owned"] and not place
        for p in (page, get(DETAIL)):
            check("collectible", p.values(prefix+CLAIM, "achievement").count(str(AWARD)), int(available))
            if available:
                offered(p, form(name, rev, CLAIM, achievement=AWARD))
        if not available:
            deny(CLAIM, "ALREADY_CLAIMED" if place else "NOT_UNLOCKED", achievement=AWARD)
    if state.rounds:
        log = journal(get("/encounter").html)
        check_rounds(log, state)
        check("retained encounter", log, logs.setdefault(x[245], log))

    gear = get(EQUIPMENT)
    live = place in ("bag", "worn", "stash")
    used = (plan["capacity"] if name else sum(bool(n) for n in x[67:72])) + int(place == "bag")
    check("slots", re.findall(r"(\d+) / (\d+) slots used", gear.html), [(str(used), str(plan["capacity"]))])
    check("working attack", f"Attack combines Melee 1 + Strength 0 + gear {5 if place == 'worn' else 0}."
          in gear.html, True)
    cards = re.findall(fr'<article class="piece" id="gear-{item}">(.*?)</article>', unescape(gear.html), re.S)
    check("gift count", len(cards), int(live))
    if live:
        card = cards[0]
        current = view["current"]
        for marker in (f"Gloves · Legendary</small><h3>{plan['name']} #{item}</h3>",
                       f"Durability <b>{current//100}.{current%100:02} / 200</b>",
                       "<span>+5 attack</span>", "<span>+3 dodge</span>"):
            check(marker, marker in card, True)
        check("storage location", "In stash" in card, place == "stash")
        if place == "worn":
            offered(named.Page(card), form(name, rev, REMOVE, slot=100+plan["slot"]))
            deny(DISCARD, "ITEM_EQUIPPED", item=item+18, quantity=1, stash=0)
        else:
            offered(named.Page(card), form(name, rev, EQUIP, item=item))
            if x[17] == 0 and place == "bag":
                deny(SELL, "NOT_SELLABLE", item=item)
                deny(UP, "MAX_RARITY", item=item, sacrifice=999)
                deny(ROLL, "FORGE_INVALID_SACRIFICE", item=item, sacrifice=item)
            elif x[17]:
                deny(DEPOSIT, "NOT_IN_TOWN", 403, item=item+18, quantity=1)
            if used > plan["capacity"]:
                deny(TRAVEL, "OVER_ENCUMBERED", destination=0)
    elif place == "retired":
        deny(EQUIP, "NOT_FOUND", 404, item=item)
    return get


def replay(binary, assets, steps, plan, name=""):
    initial = steps[0].before.raw
    logs, retry = {}, None
    with fixture(named.ROOT if name else initial) as save:
        target = named.sibling(save, name) if name else save
        if name:
            target.write_bytes(initial)
            named.sibling(save, named.SECOND).write_bytes(initial.replace(name.encode(), named.SECOND.encode()))
        for step in steps:
            old, new = step.before, step.after
            with resume(binary, assets, save, new.at) as port:
                with named.untouched(save):
                    compare_bytes(target.read_bytes(), old.raw)
                    if retry:
                        error(request(port, *retry), 409, "STALE_FORM")
                    get = inspect(port, name, old, plan, logs)
                    action = reward.button if step.path == REST else offered
                    path, args = action(get(step.page), post(name, step))
                    error(request(port, path, dict(args, rev=new.rev)), 409, "STALE_FORM")
                    if name:
                        error(request(port, scope(named.SECOND)+step.path, args), 400, "WRONG_CHARACTER")
                with named.untouched(save, name) if name else nullcontext():
                    response = request(port, path, args)
                    compare_bytes(target.read_bytes(), new.raw)
                    page = rendered(response, name, new.rev)
                    html = page.html
                    check("committed revision", f"<span>Save {new.rev}</span>" in html, True)
                    if step.path == CLAIM:
                        receipt(html, plan["name"], tracked(2 if name else 1, KIND, 5))
                    elif step.path == FIGHT:
                        check("victory", bool(re.search(r"<h1>Victory</h1>\s*<h2>Field Mouse</h2>", html)), True)
                        check_rounds(html, new)
                        notices = re.findall(r'<div [^>]*role="status"[^>]*>(.*?)</div>', html, re.S)
                        check("earned once", plan["title"] in unescape("".join(notices)), AWARD in new.view["fresh"])
                    elif step.path == REST:
                        turns = fields(new.raw)[1]
                        rest_receipt(response, new.rev, fields(old.raw)[1]-turns, turns)
                    elif step.path == EQUIP:
                        check("equip receipt", f"Equipped Legendary {plan['name']} #{args['item']}" in unescape(html), True)
                    elif step.path == REMOVE:
                        check("removed", str(tracked(2 if name else 1, KIND, 5)) in
                              page.values(scope(name)+EQUIP, "item"), True)
                retry = path, args
        with named.untouched(save), resume(binary, assets, save, new.at+1) as port:
            compare_bytes(target.read_bytes(), new.raw)
            error(request(port, *retry), 409, "STALE_FORM")
            inspect(port, name, new, plan, logs)


def retries(binary, assets, step, plan):
    attempt = post("", step)
    for lost in (False, True):
        with fixture(step.before.raw) as save:
            with resume(binary, assets, save, step.after.at) as port:
                if lost:
                    named.unread(port, *attempt, save)
                else:
                    _, page = race(port, [attempt, attempt])
                    if step.path == CLAIM:
                        receipt(page.html, plan["name"], tracked(1, KIND, 5))
                compare_bytes(save.read_bytes(), step.after.raw)
            with preserved(save), resume(binary, assets, save, step.after.at, attempt) as port:
                compare_bytes(save.read_bytes(), step.after.raw)
                inspect(port, "", step.after, plan, {})


def invalid(binary, assets, bad):
    for label, state, raw in bad:
        try:
            if b"PR14 " in raw:
                with fixture(named.ROOT) as save:
                    named.sibling(save, named.FIRST).write_bytes(raw)
                    with named.untouched(save), resume(binary, assets, save, state.at) as port:
                        error(request(port, scope(named.FIRST)+PAGE), 503, "CHARACTER_UNAVAILABLE")
                        ok(request(port, "/character"))
            else:
                with fixture(raw) as save:
                    refused_start(binary, assets, save, state.at, "INVALID_SAVE")
        except (AssertionError, subprocess.TimeoutExpired) as exc:
            raise AssertionError("malformed gift history " + label) from exc


def run(game, binary=None, assets=None):
    hunter = reward.hunter(reward.reference(game)).steps
    start = hunter[2].after
    plan = reference(game, fields(start.raw)[20])
    full = full_bag(hunter[3].after, plan["capacity"])
    hunt = hunter[:3] + list(lifecycle(start, plan))
    games = dict(hunt=hunt, full=list(lifecycle(full, plan, name=named.FIRST)))
    bad = list(corruptions(games))
    digest = controls(games, bad, plan)
    summary = dict(revision=PIN, saves_sha256=digest, http=False, supplied=list(games),
                   forecast_posts=sum(map(len, games.values())), negative_saves=len(bad),
                   families=len(plan["gifts"]), award=AWARD, item=plan["name"],
                   hits_taken=plan["fight"]["taken"], durability_hundredths=plan["current"])
    if binary is None:
        return summary
    replay(binary, assets, hunt, plan)
    replay(binary, assets, games["full"], plan, named.FIRST)
    claim = next(s for s in hunt if s.path == CLAIM)
    retries(binary, assets, claim, plan)
    retries(binary, assets, next(s for s in hunt if s.path == DISCARD), plan)
    reward.barriers(binary, assets, claim)
    # The named player has a pre-existing rack and training history.
    # The root without any prior serial source would be an invalid save.
    with fixture(named.ROOT) as save:
        edge = games["full"][0]
        target = named.sibling(save, named.FIRST)
        target.write_bytes(replace_fields(edge.before.raw, b"PR12", {0: 3_000_001}))
        with named.untouched(save), resume(binary, assets, save, edge.after.at) as port:
            ok(request(port, scope(named.FIRST) + PAGE))
            error(request(port, *post(named.FIRST, edge)), 400, "CAMPAIGN_LIMIT")
    invalid(binary, assets, bad)
    return dict(summary, http=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--game", type=Path, default=ROOT / "game")
    parser.add_argument("binary", type=Path, nargs="?")
    parser.add_argument("assets", type=Path, nargs="?")
    args = parser.parse_args()
    if args.reference_only:
        if args.binary or args.assets:
            parser.error("--reference-only takes no binary or assets")
        print(canonical(run(args.game)))
    else:
        if not args.binary or not args.assets:
            parser.error("supply BINARY ASSETS or --reference-only")
        print(canonical(run(args.game, args.binary.resolve(), args.assets.resolve())))
