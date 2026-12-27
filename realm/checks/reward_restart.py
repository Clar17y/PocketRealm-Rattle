"""Forecast complete private campaigns, then optionally check Linux loopback HTTP.

python3 -B realm/checks/reward_restart.py --reference-only --game ../turns-lab
python3 -B realm/checks/reward_restart.py BINARY ASSETS [--game PATH]

Initial levels, prior kills, turn counter and old journals are supplied.
No request, server output or native save feeds the projections.
"""
import argparse
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess

import arrival_restart as named
from artisan_restart import PIN, birth
from build_compare import NAMES, STARTER
from build_restart import journal, player
from compare import ROOT, canonical, check, instance, request
from hunt_bench import schedule
from hunt_compare import compare_bytes
from hunt_restart import FIGHT, patch
import journey_bench as journey
from journey_compare import LIMIT
from lifecycle import MAX_REV, NOW, REST, error, fixture, ok, preserved, refused_start
from quest_restart import miner, scope
from talents_restart import race, revised
from upgrade import resume

PAGE = "/achievements"
START = "/play/achievement-start"
CLAIM = "/play/achievement-claim"
ALLOC = "/play/allocate"


def reference(game):
    cmd = ["node", Path(__file__).with_name("reward-plans.mjs"), "--game", game]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("original revision", data["revision"], PIN)
    return data


def update(raw, edits):
    head, base = player(raw)
    return head + patch(base, edits)


def fields(raw):
    return list(map(int, player(raw)[1].split()[1:]))


def header(version, words):
    return (version + " " + " ".join(map(str, words)) + " ").encode("ascii")


@dataclass(frozen=True)
class State:
    raw: bytes
    at: int
    view: dict
    rounds: tuple = ()

    @property
    def rev(self):
        return fields(self.raw)[0]


@dataclass(frozen=True)
class Step:
    before: State
    after: State
    page: str
    path: str
    args: dict


class Campaign:
    """PR24 awards sort by ID. PR25 payments sort by commit revision."""

    def __init__(self, data, body, view, *, name="", rounds=(), masks=()):
        self.data, self.body, self.name = data, body, name
        self.steps, self.awards, self.payments = [], {}, []
        self.masks = masks
        self.first = None
        self.state = State(body, NOW, data["views"][view], rounds)

    def record(self, view, at, turns, gathers, rounds):
        rev = fields(self.body)[0]
        for i in view["fresh"]:
            check("first unlock", i in self.awards, False)
            self.awards[i] = (at, 0)
        if "claim" in view:
            i = view["claim"]
            when, flag = self.awards[i]
            check("unpaid", flag, 0)
            self.awards[i] = (when, 1)
            if self.data["rewards"][i][0]:
                self.payments.append((i, rev, at))
        check("unlocks", sorted(self.awards), view["owned"])
        commands = sum(flag for _, flag in self.awards.values())
        words = [NOW, at, self.first, commands, 155, 0, 0, 0, 0, gathers, turns, 0,
                 len(self.masks), *(n for pair in self.masks for n in pair), len(self.awards)]
        for i, row in sorted(self.awards.items()):
            words.extend((i, *row))
        raw = header("PR24", words) + self.body
        if self.payments:
            raw = header("PR25", [len(self.payments), *(n for row in self.payments for n in row)]) + raw
        self.state = State(raw, at, view, rounds)

    def play(self, key, page, path, *, at=NOW, body=None, spent=0, gathers=0, rounds=None, **args):
        old = self.state
        view = self.data["views"][key]
        if path == START:
            self.first = old.rev + 1
        elif path == CLAIM:
            args = dict(achievement=view["claim"])
        elif path == ALLOC:
            attr, amount = view["spend"]
            args = dict(attribute=attr, points=amount)
        self.body = update(body or self.body, {0: old.rev + 1, 23: view["balance"]})
        if path == ALLOC:
            head, base = player(self.body)
            self.body = head + header("PR11", [*view["stats"], 0]) + base
        self.record(view, at, spent, gathers, old.rounds if rounds is None else rounds)
        self.steps.append(Step(old, self.state, page, path, args))


def hunter(data, *, recovering=False):
    # PR4 with one old mouse and 4,998 supplied prefixed kills. There is
    # no credit on activation even for the already qualifying Slayer tier.
    _, fights = schedule()
    history = {0: 10000, 2: 51, 22: 1000000, 23: 99, 75: 6, 77: 4997, 78: 1}
    g = Campaign(data, patch(fights[0].rest_save, history), "tracking",
                 rounds=fights[0].history, masks=[(0, 6)])
    g.play("tracking", PAGE, START)
    second = history | {22: 1000001}
    g.play("victory", "/hunt", FIGHT, mob=1, body=patch(fights[1].fight_save, second),
           spent=50, rounds=fights[1].history)
    # Rest is not a subscribed event. Do not repeat the victory unlocks.
    g.play("rested", "/rest", REST, pool=0, turns=50, body=patch(fights[1].rest_save, second), spent=50)
    if recovering:
        # Supply a knockout on the unlocked PR24 checkpoint. Replay only
        # the payments and spend, leaving the stored 125-turn debt intact.
        g.body = update(g.body, {5: 0, 11: 125})
        g.record(g.state.view, NOW, 50, 0, g.state.rounds)
        g.steps = []
    tick = NOW + 1000
    g.play("two", PAGE+"/detail/3", CLAIM, at=tick, spent=50)
    g.play("three", PAGE, CLAIM, at=tick, spent=50)
    g.play("vitality", "/character", ALLOC, at=tick, spent=50)
    if recovering:
        return g
    # The third tape starts with full stamina and one second of passive
    # healing at the new Vitality. The extra HP survives every round.
    delta = data["departure"] - 125
    rounds = tuple((n, hp+delta, enemy) for n, hp, enemy in fights[2].history)
    before = fields(g.body)
    edits = history | {1: before[1]+1-50, 3: tick, 5: rounds[-1][1], 6: tick, 8: tick, 10: tick,
                       22: 1000002, 237: tick, 240: data["departure"]}
    stats = g.state.view["stats"]
    body = header("PR11", [*stats, 1, *stats]) + patch(fights[2].fight_save, edits)
    g.play("later", "/hunt", FIGHT, mob=1, body=body, at=tick, spent=100, rounds=rounds)
    return g


def veteran(data):
    # Supplied PR14 level 99. Six copper actions pay 30 mining XP and
    # nine character XP, reaching level 100 and checking all level tiers.
    initial = update(birth(), {0: 20000, 1: 64800, 22: 999991, 23: 103})
    g = Campaign(data, initial, "optin", name=named.FIRST)
    g.play("optin", PAGE, START)
    made = update(initial, miner("gather", 6) | {3: NOW+1, 22: 1000000})
    g.play("level", "/", "/play/gather", node=0, turns=180, body=made, at=NOW+1, spent=180, gathers=6)
    g.play("veteran", PAGE, CLAIM, at=NOW+1, spent=180, gathers=6)
    g.play("legend", PAGE+"/detail/33", CLAIM, at=NOW+2, spent=180, gathers=6)
    g.play("strength", "/character", ALLOC, at=NOW+3, spent=180, gathers=6)
    return g


def expedition(data):
    # Supplied PR24 close to two thresholds. The old turn award changes
    # only the bank. The next claim must record just the point payment.
    x = journey.unpack(journey.initial())
    x[0], x[1], x[20], x[249], x[277], x[278] = 30000, 63000, 0, 29900, 4, 29800
    g = Campaign(data, journey.pack(x), "forest")
    g.first = 10
    g.record(g.state.view, NOW, 999900, 0, ())
    hits, x[20] = journey.tape(x[20], x[249], 0, 100)
    check("quiet journey", hits, [])
    x[1] -= 100
    x[249:251] = [30000, 3]
    x[278] = 29900
    x[-1:] = [1, 100, 5, 3, 1, 0, 0, 0, 0]
    g.play("exits", "/explore", "/play/explore", body=journey.pack(x), tier=4, focus=0, turns=100, spent=1000000)
    refund = update(g.body, {1: x[1]+data["rewards"][13][1]})
    g.play("refund", PAGE, CLAIM, body=refund, spent=1000000)
    g.play("mixed", PAGE, CLAIM, at=NOW+1500, spent=1000000)
    return g


def form(name, rev, path, **args):
    params = dict(player=name, rev=rev) if name else dict(rev=rev)
    return scope(name)+path, dict(params, **args)


def post(name, step):
    return form(name, step.before.rev, step.path, **step.args)


def rendered(response, name, rev):
    return named.scoped(response, name, rev) if name else named.Page(ok(response))


def button(page, expected):
    """Require an exact form, including its own editable options and label."""
    path, args = expected
    achievement = args.get("achievement")
    args = named.priced(args, explore=path.endswith("/play/explore"))
    forms = re.findall(r"<form\b.*?</form>", page.html, re.S)
    check("form count", len(forms), len(page.forms))
    matches = []
    for html, (action, controls) in zip(forms, page.forms):
        if action != path or [a["name"] for a in controls] != list(args):
            continue
        inputs = {}
        for control in controls:
            key = control["name"]
            value = str(args[key])
            if key in ("points", "pool", "tier", "focus"):
                if f'<option value="{value}"' not in html:
                    break
            elif key == "focus":
                if f'<option value="{value}" selected>None</option>' not in html:
                    break
            elif key == "turns":
                if not int(control["min"]) <= int(value) <= int(control["max"]):
                    break
            elif control.get("type") != "hidden" or control.get("value") != value:
                break
            inputs[key] = value
        else:
            if path.endswith(CLAIM) and achievement != 13:
                prize = "gear" if achievement == 54 else "point"
                check("reward button", bool(re.search(r"<button\b[^>]*>[^<]*claim[^<]*" + prize, html, re.I)), True)
            matches.append(inputs)
    check("one offered action " + str(expected), len(matches), 1)
    return path, matches[0]


def receipt(html, grant):
    expected = f"Reward claimed · +{grant} attribute point" + ("s" if grant != 1 else "")
    check("point receipt", re.findall(r"Reward claimed · \+\d+ attribute points?\b", unescape(html)), [expected])


def inspect(port, name, state, logs):
    v = state.view
    x = fields(state.raw)

    def get(path):
        return rendered(request(port, scope(name)+path), name, state.rev)

    def api(path):
        return json.loads(ok(request(port, scope(name)+"/api/v1/"+path)))

    check("player balance", api("player/attributes"),
          dict(characterXp=x[22], characterLevel=journey.level(x[22]), attributePoints=v["balance"],
               attributes=dict(zip(NAMES, v["stats"]))))
    hp = api("hp")
    check("HP ceiling and debt", (hp["maxHp"], hp["isRecovering"], hp["recoveryCost"]),
          (v["maxHp"], bool(x[11]), x[11] or None))
    if x[11]:
        check("paused regeneration", hp["currentHp"], 0)
    sheet = get("/character")
    check("stat totals", re.findall(r"<h3>(\w+)</h3><strong>(\d+)</strong>", sheet.html),
          [(key.title(), str(n)) for key, n in zip(NAMES, v["stats"])])
    check("allocation controls", sorted(sheet.values(scope(name)+ALLOC, "attribute")),
          list("012345") if v["balance"] else [])
    if v["balance"]:
        for attr in range(6):
            button(sheet, form(name, state.rev, ALLOC, attribute=attr, points=v["balance"]))
    page = get(PAGE)
    if b"PR24 " in state.raw:
        check("unclaimed", re.findall(r"(\d+) unclaimed\b", page.html), [str(v["unclaimed"])])
    check("payable selected tiers", sorted(map(int, page.values(scope(name)+CLAIM, "achievement"))),
          sorted(v["buttons"]))
    for i in v["payable"]:
        expected = form(name, state.rev, CLAIM, achievement=i)
        button(get(f"{PAGE}/detail/{i}"), expected)
        if i in v["buttons"]:
            button(page, expected)
    if state.rounds:
        log = journal(get("/encounter").html)
        rows = re.findall(r"<summary>Round (\d+) <span>(\d+) HP · (\d+) HP</span>", log)
        check("mouse rounds", tuple(tuple(map(int, row)) for row in rows), state.rounds)
        check("retained encounter", log, logs.setdefault(x[245], log))
    return page, sheet


def denials(port, name, state):
    def reject(path, code, status=400, **args):
        error(request(port, *form(name, state.rev, path, **args)), status, code)

    v = state.view
    reject(ALLOC, "INSUFFICIENT_ATTRIBUTE_POINTS", attribute=0, points=v["balance"]+1)
    if b"PR24 " not in state.raw:
        reject(CLAIM, "TRACKING_REQUIRED", achievement=32 if name else 3)
        return
    reject(CLAIM, "NOT_FOUND", 404, achievement=155)
    reject(CLAIM, "INVALID_FORM", achievement="03")
    reject(CLAIM, "NOT_UNLOCKED", achievement=6)  # No local boss producer.
    if not v["owned"]:
        reject(CLAIM, "NOT_UNLOCKED", achievement=32 if name else 3)
    if 54 in v["owned"]:
        reject(CLAIM, "NO_REWARD", achievement=0)
    for i in v["owned"]:
        if i in (2, 3, 13, 32, 33, 46) and i not in v["payable"]:
            reject(CLAIM, "ALREADY_CLAIMED", achievement=i)


def replay(binary, assets, g):
    name = g.name
    initial = g.steps[0].before.raw
    logs = {}
    retry = stale_spend = None
    with fixture(named.ROOT if name else initial) as save:
        target = named.sibling(save, name) if name else save
        if name:
            target.write_bytes(initial)
            named.sibling(save, named.SECOND).write_bytes(initial.replace(name.encode(), named.SECOND.encode()))
        for step in g.steps:
            old, new = step.before, step.after
            with resume(binary, assets, save, new.at) as port:
                with named.untouched(save):
                    compare_bytes(target.read_bytes(), old.raw)
                    if retry:
                        error(request(port, *retry), 409, "STALE_FORM")
                    if stale_spend:
                        error(request(port, *stale_spend), 409, "STALE_FORM")
                        stale_spend = None
                    page, sheet = inspect(port, name, old, logs)
                    denials(port, name, old)
                    if step.path == CLAIM and old.view["balance"]:
                        stale_spend = button(sheet, form(name, old.rev, ALLOC, attribute=0, points=1))
                    if step.page == "/character":
                        page = sheet
                    elif step.page != PAGE:
                        page = rendered(request(port, scope(name)+step.page), name, old.rev)
                    action, params = button(page, post(name, step))
                    error(request(port, action, dict(params, rev=new.rev)), 409, "STALE_FORM")
                    if name:
                        error(request(port, scope(named.SECOND)+step.path, params), 400, "WRONG_CHARACTER")
                with named.untouched(save, name) if name else nullcontext():
                    reply = rendered(request(port, action, params), name, new.rev)
                    compare_bytes(target.read_bytes(), new.raw)
                    if step.path == CLAIM:
                        points = new.view["earned"] - old.view["earned"]
                        if points:
                            receipt(reply.html, points)
                        else:
                            check("turn receipt", "Reward claimed · +1,000 turns" in reply.html, True)
                    elif step.path == ALLOC:
                        attr, qty = new.view["spend"]
                        marker = f"+{qty} {NAMES[attr].title()} · New total {new.view['stats'][attr]} · 0 unspent"
                        check("spent receipt", marker in reply.html, True)
                retry = action, params
        with named.untouched(save), resume(binary, assets, save, g.state.at) as port:
            compare_bytes(target.read_bytes(), g.state.raw)
            error(request(port, *retry), 409, "STALE_FORM")
            if stale_spend:
                error(request(port, *stale_spend), 409, "STALE_FORM")
            inspect(port, name, g.state, logs)
            denials(port, name, g.state)
            if name:
                check("other balance", named.api(port, named.SECOND, "player/attributes")["attributePoints"], 103)


def delivery(binary, assets, step):
    attempt = post("", step)
    for lost in (False, True):
        with fixture(step.before.raw) as save:
            with resume(binary, assets, save, step.after.at) as port:
                if lost:
                    named.unread(port, *attempt, save)
                else:
                    _, page = race(port, [attempt, attempt])
                    if step.path == CLAIM:
                        receipt(page.html, step.after.view["earned"]-step.before.view["earned"])
                compare_bytes(save.read_bytes(), step.after.raw)
            with preserved(save), resume(binary, assets, save, step.after.at, attempt) as port:
                inspect(port, "", step.after, {})
                denials(port, "", step.after)


def barriers(binary, assets, step):
    attempt = post("", step)
    with fixture(revised(step.before.raw, MAX_REV)) as save, preserved(save):
        with resume(binary, assets, save, step.after.at) as port:
            check("exhausted", named.Page(ok(request(port, PAGE))).forms, [])
            error(request(port, CLAIM, dict(attempt[1], rev=MAX_REV)), 409, "REVISION_LIMIT")
    with fixture(step.after.raw) as save:
        refused_start(binary, assets, save, step.after.at-1, "CLOCK_RANGE")
    # Interpose an external replacement just before the winning write.
    with fixture(step.before.raw) as save:
        with instance(binary, assets, save.parent, step.after.at) as (port, proc):
            save.write_bytes(named.ROOT)
            with preserved(save):
                response = request(port, *attempt)
                error(response, 409, "SAVE_CONFLICT")
                check("no premature receipt", b"Reward claimed" in response[1], False)
                check("stopped after conflict", proc.wait(timeout=3), 1)


def replace_fields(raw, tag, edits):
    prefix, sep, tail = raw.partition(tag+b" ")
    check("record " + tag.decode(), bool(sep), True)
    return prefix + patch(sep + tail, edits)


def corruptions(games):
    # Each baseline is also reopened in the positive campaigns.
    hunt = games["hunt"]
    first, second = [s.after for s in hunt.steps if s.path == CLAIM]
    for label, edit in {
        "empty prefix": {0: 0}, "too many payments": {0: 33}, "foreign id": {1: 155},
        "item payout": {1: 54}, "duplicate": {4: 3}, "activation": {2: 10001},
        "no event": {2: 10002}, "future revision": {5: second.rev+1},
        "same serial": {5: first.rev}, "reversed serials": {2: second.rev, 5: first.rev},
        "time regression": {6: NOW+999}, "future time": {6: NOW+1001},
        "overflow": {2: 2**32},
    }.items():
        yield label, second, patch(second.raw, edit)
    yield "missing payments", second, second.raw[second.raw.index(b"PR24 "):]
    yield "inflated balance", second, update(second.raw, {23: 103})
    yield "missing command", second, replace_fields(second.raw, b"PR24", {3: 1})
    # One mask pair, then triples for IDs 0,1,2,3,52,53,54.
    yield "unmarked payout", second, replace_fields(second.raw, b"PR24", {24: 0})
    unpaid = hunt.steps[1].after
    yield "free grant", unpaid, update(unpaid.raw, {23: 100})
    spent = next(s.after for s in hunt.steps if s.path == ALLOC)
    yield "low vitality", spent, replace_fields(spent.raw, b"PR11", {0: 4, 1: 103})
    yield "overspent", spent, replace_fields(spent.raw, b"PR11", {0: 108})
    # A 105-point history fits today's stats and can reproduce the fight.
    # Both payments came strictly after the retained departure.
    fake = header("PR11", [107, 0, 0, 0, 0, 0, 1, 105, 0, 0, 0, 0, 0])
    yield "retroactive history", spent, spent.raw[:spent.raw.index(b"PR11 ")] + fake + player(spent.raw)[1]
    mixed = games["trip"].state
    yield "turn as points", mixed, patch(mixed.raw, {1: 13})
    veteran = games["named"]
    paid = next(s.after for s in veteran.steps if s.path == CLAIM)
    yield "before unlock", paid, patch(paid.raw, {3: NOW})
    yield "named deficit", paid, update(paid.raw, {23: 104})
    yield "named excess", veteran.state, replace_fields(veteran.state.raw, b"PR11", {1: 109})


def accounting(raw, rewards):
    """Cross-check just the record shapes exercised here, independent of the writer."""
    x = fields(raw)
    paid, _, tail = raw.partition(b"PR24 ")
    book = tail.split()
    started, latest, first, commands = map(int, book[:4])
    offset = 13 + 2*int(book[12])
    awards = {}
    for j in range(int(book[offset])):
        pos = offset + 1 + 3*j
        i, when, flag = map(int, book[pos:pos+3])
        awards[i] = (when, flag)
    claimed = {i for i, (_, flag) in awards.items() if flag}
    check("claim commands", commands, len(claimed))
    serial, stamp = first+1, started
    points = {}
    if paid:
        tag, count, *rows = paid.split()
        check("payment layout", (tag, int(count), bool(rows)), (b"PR25", len(rows)//3, True))
        for pos in range(0, len(rows), 3):
            i, rev, at = map(int, rows[pos:pos+3])
            check("unique point award", i in claimed and i not in points and rewards[i][0] > 0, True)
            check("payment order", serial < rev <= x[0] and max(stamp, awards[i][0]) <= at <= latest, True)
            points[i] = at
            serial, stamp = rev, at
    check("all point payments", set(points), claimed-{13})
    named_save = b"PR14 " in raw
    stats = [0]*6 if named_save else STARTER
    if b"PR11 " in raw:
        profile = raw.partition(b"PR11 ")[2].split()
        stats = list(map(int, profile[:6]))
        if int(profile[6]):
            check("only direct hunt", int(profile[6]), 1)
            available = sum(rewards[i][0] for i, at in points.items() if at <= x[237])
            check("departure budget", sum(map(int, profile[7:13])) <= 104+available, True)
    credit = sum(rewards[i][0] for i in points)
    total = sum(stats)+x[23]
    if named_save:
        check("named budget", total, 4+journey.level(x[22])+credit)
    else:
        check("legacy budget", stats[0] >= 5 and total <= 104+credit, True)


def controls(data, games, bad):
    digest = sha256()
    saves = set()
    for key, g in games.items():
        old = g.steps[0].before
        payments = []
        saves.add(old.raw)
        digest.update(old.raw)
        for step in g.steps:
            check("continuous " + key, step.before, old)
            state = step.after
            previous = fields(old.raw)
            check("single revision", state.rev, previous[0]+1)
            check("clock", state.at >= old.at, True)
            x = fields(state.raw)
            v = state.view
            if step.path == CLAIM:
                i = step.args["achievement"]
                points = data["rewards"][i][0]
                if points:
                    payments.extend([i, state.rev, state.at])
                    check("only balance and revision", x, [state.rev, *previous[1:23],
                          previous[23]+points, *previous[24:]])
            prefix, tag, book = state.raw.partition(b"PR24 ")
            check("book", tag, b"PR24 ")
            check("payment history", prefix, header("PR25", [len(payments)//3, *payments]) if payments else b"")
            check("last change", int(book.split()[1]), state.at)
            check("budget", sum(v["stats"])+x[23], 4+journey.level(x[22])+v["earned"])
            accounting(state.raw, data["rewards"])
            digest.update(state.raw)
            saves.add(state.raw)
            old = state
        check("final " + key, old, g.state)
    check("distinct mutations", len({raw for _, _, raw in bad}), len(bad))

    def detect(label, fn, *args):
        try:
            fn(*args)
        except AssertionError:
            return
        raise AssertionError("missed negative control " + label)

    for label, source, raw in bad:
        check("known positive " + label, source.raw in saves, True)
        check("distinct negative " + label, raw in saves, False)
        detect(label, compare_bytes, raw, source.raw)
        detect(label, accounting, raw, data["rewards"])
        digest.update(raw)
    for raw in saves | {raw for _, _, raw in bad}:
        check("one bounded line", raw.count(b"\n") == 1 and raw.endswith(b"\n") and len(raw) <= LIMIT, True)
    html = ('<form method="post" action="/play/achievement-claim"><input type="hidden" name="rev" value="7">'
            '<input type="hidden" name="terms" value="0-0-0">'
            '<input type="hidden" name="achievement" value="3"><button>Claim points</button></form>')
    expected = form("", 7, CLAIM, achievement=3)
    button(named.Page(html), expected)
    for wrong in (html*2, html.replace('"7"', '"6"'), html.replace("0-0-0", "5-0-0"),
                  html.replace('"3"', '"2"'), html.replace("points", "turns")):
        detect("claim control", button, named.Page(wrong), expected)
    receipt("Reward claimed · +2 attribute points", 2)
    detect("plural", receipt, "Reward claimed · +2 attribute point", 2)
    detect("amount", receipt, "Reward claimed · +1 attribute point", 2)
    return digest.hexdigest()


def run(game, binary=None, assets=None):
    data = reference(game)
    games = dict(hunt=hunter(data), named=veteran(data), trip=expedition(data),
                 recovery=hunter(data, recovering=True))
    bad = list(corruptions(games))
    digest = controls(data, games, bad)
    steps = [s for g in games.values() for s in g.steps]
    summary = dict(revision=PIN, saves_sha256=digest, http=False, forecast_posts=len(steps),
                   negative_saves=len(bad), supplied=list(games),
                   projected_points={k: g.state.view["earned"] for k, g in games.items()})
    if binary is None:
        return summary
    for g in games.values():
        replay(binary, assets, g)
    claim = next(s for s in games["hunt"].steps if s.path == CLAIM)
    delivery(binary, assets, claim)
    delivery(binary, assets, next(s for s in games["hunt"].steps if s.path == ALLOC))
    barriers(binary, assets, claim)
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
            raise AssertionError("malformed reward history " + label) from exc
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
