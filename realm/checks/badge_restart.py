"""Forecast private solo campaigns before opening a fixed-clock Linux game.

python3 -B realm/checks/badge_restart.py --reference-only --game ../turns-lab
python3 -B realm/checks/badge_restart.py BINARY ASSETS [--game PATH]

Only Rowan_01 and rowan_01 start through creation. All other starting
histories are supplied. No HTTP reads or native saves feed the forecast.
"""
import argparse
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess

import arrival_restart as named
from artisan_restart import PIN, birth, potions
from build_restart import player
from compare import ROOT, canonical, check, encode, request
from hunt_bench import schedule
from hunt_compare import compare_bytes
from hunt_restart import patch
import journey_bench as journey
from journey_compare import LIMIT
from lifecycle import HERO, MAX_REV, NOW, error, fixture, ok, preserved, refused_start
from quest_restart import envelope as board, miner, scope
from talents_restart import race, revised
from token_restart import BUY, SHOP, balances, envelope as scrolls
from upgrade import resume

PAGE = "/achievements"
START, TITLE, CLAIM = ("/play/achievement-" + verb for verb in ("start", "title", "claim"))
NONE = 155
STORED = (3, 4, 5, 6, 9, 12, 13)


def reference(game):
    cmd = ["node", Path(__file__).with_name("badge-plans.mjs"), "--game", game]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("pinned services", (data["revision"], data["start"]), (PIN, NOW))
    check("categories", len({d["category"] for d in data["catalogue"]}), 12)
    return data


def revision(raw):
    return int(player(raw)[1].split()[1])


def update(raw, edits):
    head, base = player(raw)
    return head + patch(base, edits)


def envelope(body, started, at, first, commands, active, view, masks, awards):
    check("owned exactly once", sorted(awards), view["owned"])
    fields = [started, at, first, commands, active, *(view["values"].get(str(k), 0) for k in STORED)]
    fields.append(len(masks))
    for mob, mask in sorted(masks.items()):
        fields.extend((mob, mask))
    fields.append(len(awards))
    for key, (when, claimed) in sorted(awards.items()):
        fields.extend((key, when, claimed))
    check("unsigned fields", all(type(n) is int and n >= 0 for n in fields), True)
    return b"PR24 " + " ".join(map(str, fields)).encode("ascii") + b" " + body


@dataclass(frozen=True)
class State:
    raw: bytes
    at: int
    view: dict | None = None
    active: int = NONE

    @property
    def rev(self):
        return revision(self.raw)


@dataclass(frozen=True)
class Step:
    before: State
    after: State
    page: str
    path: str
    fields: dict
    denials: list


def form(name, rev, path, **fields):
    params = dict(player=name, rev=rev) if name else dict(rev=rev)
    return scope(name) + path, dict(params, **fields)


def refusal(path, code, value=None, status=400):
    fields = {} if value is None else {"item" if path == BUY else "achievement": value}
    return path, fields, status, code


class Campaign:
    def __init__(self, data, body, at=NOW, name="", masks=None):
        self.views = data["views"]
        self.name, self.body = name, body
        self.steps, self.denials = [], []
        self.masks, self.awards = masks or {}, {}
        self.commands = 0
        self.state = State(body, at)
        if name == named.FIRST:
            self.state = self.record("empty", at, NONE)

    def record(self, key, at, active):
        view = self.views[key] if key else self.state.view
        if not self.state.view:
            self.first, self.started = revision(self.body), at
        if key:
            for i in view["fresh"]:
                check("duplicate award", i in self.awards, False)
                self.awards[i] = (at, 0)
        raw = envelope(self.body, self.started, at, self.first, self.commands,
                       active, view, self.masks, self.awards)
        return State(raw, at, view, active)

    def play(self, path, key=None, *, page=PAGE, body=None, at=None, **fields):
        old = self.state
        at = old.at if at is None else at
        self.body = revised(self.body if body is None else body, old.rev + 1)
        if path == CLAIM:
            i = fields["achievement"]
            when, flag = self.awards[i]
            check("one turn claim", (i, flag), (13, 0))
            self.awards[i] = (when, 1)
        if path in (CLAIM, TITLE) or (path == BUY and fields["item"] in (16, 17)):
            self.commands += 1
        active = fields["achievement"] if path == TITLE else old.active
        self.state = self.record(key, at, active)
        self.steps.append(Step(old, self.state, page, path, fields, self.denials))
        self.denials = []

    def activate(self, view, body=None):
        self.denials.extend([refusal(TITLE, "TRACKING_REQUIRED", NONE),
                             refusal(CLAIM, "TRACKING_REQUIRED", 13),
                             refusal(BUY, "SHOP_ITEM_NOT_FOUND", 16, 404),
                             refusal(BUY, "SHOP_ITEM_NOT_FOUND", 17, 404)])
        self.play(START, view, body=body)
        self.denials.append(refusal(START, "ALREADY_TRACKING"))


def starters(data):
    # Two new browser characters. The second omits the checkbox, then opts in.
    first = birth()
    g = Campaign(data, first, name=named.FIRST)
    g.denials.extend([refusal(START, "ALREADY_TRACKING"), refusal(TITLE, "NOT_UNLOCKED", 153),
                      refusal(TITLE, "NO_TITLE_REWARD", 156), refusal(CLAIM, "NOT_UNLOCKED", 13),
                      refusal(CLAIM, "NOT_FOUND", 155, 404), refusal(BUY, "INSUFFICIENT_TOKENS", 16),
                      refusal(BUY, "SHOP_ITEM_NOT_FOUND", 18, 404),
                      (TITLE, {"achievement": "01"}, 400, "INVALID_FORM"),
                      ("/play/gather", dict(node=0, turns=29), 400, "INVALID_TURNS")])
    g.play("/play/gather", "mined", page="/", body=update(first, miner("gather", 6)), node=0, turns=180)
    # Four oak actions reach ten, then two more must retain the first award.
    seed = int(player(g.body)[1].split()[21])
    gems = 0
    for n, total, view in [(4, 4, "threshold"), (2, 6, "later")]:
        for _ in range(n):
            seed = journey.word(seed)
            gems += seed / 2**32 < .03
        edits = {1: 64620-30*total, 20: seed, 22: 9+total*3//2, 26: 6-total,
                 34: 5*total, 35: 5*total, 43: total, 46: gems}
        g.play("/play/gather", view, page="/", body=update(g.body, edits), node=1, turns=n*30)
    g.play("/play/travel", page="/map", body=update(g.body, miner("travel", 0)), destination=0)
    bars = miner("craft", 3) | {1: 64425, 22: 25}
    g.play("/play/craft", "bars", page="/recipes/0", body=update(g.body, bars), recipe=0, quantity=3)
    other = Campaign(data, first.replace(named.FIRST.encode(), named.SECOND.encode()), name=named.SECOND)
    other.activate("empty")
    return g, other


def brewer(data):
    # Supplied Alchemy inventory, skills and site history. One actual brew
    # checks the existing highest skill too, unlike activation or GET.
    rows = potions()
    g = Campaign(data, next(rows)[0])
    g.activate("stocked")
    made, path, fields = next(rows)
    g.play(path, "potion", page="/recipes/1", body=made, recipe=fields["recipe"], quantity=1)
    g.denials.extend([refusal(CLAIM, "NO_REWARD", 19), refusal(CLAIM, "NOT_UNLOCKED", 2)])
    g.play(TITLE, achievement=30, at=NOW+1)
    # The service accepts a repeated title with a fresh revision. No button
    # is offered for the already selected title.
    g.play(TITLE, page=None, achievement=30, at=NOW+2)
    g.play(TITLE, achievement=NONE, at=NOW+3)
    return g


def hunter(data):
    # PR4 after one rested mouse. Supply 4,998 earlier prefixed vermin.
    # The next normal mouse checks kills and family together, preserving
    # the old direct sightings even though the new encounter has no prefix.
    _, fights = schedule()
    history = {0: 10000, 75: 6, 77: 4997, 78: 1}
    g = Campaign(data, patch(fights[0].rest_save, history), masks={0: 6})
    g.activate("hunter")
    g.play("/play/fight", "victory", page="/hunt", body=patch(fights[1].fight_save, history), mob=1)
    g.denials.append(refusal(CLAIM, "NOT_UNLOCKED", 4))
    return g


def discovery(data, turns, elapsed, credit):
    # Supply a quiet Forest history just short of completion. The actual
    # expedition discovers both exits and completes the zone in one save.
    x = journey.unpack(journey.initial())
    x[1], x[20], x[249], x[277], x[278] = turns, 0, 29900, 4, 29800
    g = Campaign(data, journey.pack(x))
    g.activate("forest")
    hits, x[20] = journey.tape(x[20], x[249], 0, 100)
    check("quiet expedition", hits, [])
    x[1] -= 100
    x[249:251] = [30000, 3]
    x[278] = 29900
    x[-1:] = [1, 100, 5, 3, 1, 0, 0, 0, 0]
    check("automatic exits", journey.report(x)[-1], [[100, 5, 3, 1, 0, 0, 0, 0]])
    g.play("/play/explore", "discovered", page="/explore", body=journey.pack(x), tier=4, focus=0, turns=100)
    g.denials.append(refusal(TITLE, "NO_TITLE_REWARD", 13))
    amount = data["catalogue"][13]["reward"][1]
    effective = min(64800, x[1] + elapsed//1000)
    paid = min(64800, effective + amount)
    check("effective turn refund", paid-effective, credit)
    raw = update(g.body, {1: paid, 2: 0 if paid == 64800 else x[2], 3: NOW+elapsed})
    g.play(CLAIM, "claimed", at=NOW+elapsed, body=raw, achievement=13)
    g.denials.append(refusal(CLAIM, "ALREADY_CLAIMED", 13))
    return g


def shop(data):
    # Supplied quest history. Every purchase, including the ordinary PR23
    # debit before both permanent PR24 debits, is a real form submission.
    ledger = data["ledger"]
    at = ledger["board"]["updated"]
    base = encode(1000, HERO, epoch=NOW)
    g = Campaign(data, board(ledger, base), at)
    g.activate("empty")
    g.play(BUY, page=SHOP, body=scrolls(ledger, base), item=3)
    g.play(BUY, "master", page=SHOP, item=16)
    g.denials.append(refusal(BUY, "LIFETIME_LIMIT_REACHED", 16))
    g.play(TITLE, achievement=153)
    g.play(BUY, "hoarder", page=SHOP, item=17)
    g.denials.extend([refusal(BUY, "INSUFFICIENT_TOKENS", 17), refusal(BUY, "INSUFFICIENT_TOKENS", 1),
                      refusal(CLAIM, "NO_REWARD", 154)])
    g.play(TITLE, achievement=154)
    g.play(TITLE, achievement=NONE)
    return g


def campaigns(data):
    fresh, late = starters(data)
    legacy = Campaign(data, encode(7, HERO))
    legacy.activate("empty", encode(7, HERO, epoch=NOW))
    return dict(birth=fresh, optin=late, legacy=legacy, potion=brewer(data), hunt=hunter(data),
                full=discovery(data, 63000, 1500, 1000), clipped=discovery(data, 64000, 0, 900),
                cap=discovery(data, 64000, 900000, 0), shop=shop(data))


def rendered(response, name, rev):
    return named.scoped(response, name, rev) if name else named.Page(ok(response))


def button(page, post):
    """Copy the browser's hidden inputs. Change only user-editable amounts."""
    path, params = post
    params = named.priced(params, explore=path.endswith("/play/explore"))
    matches = []
    for action, fields in page.forms:
        if action != path or [f["name"] for f in fields] != list(params):
            continue
        actual = {}
        for f in fields:
            key = f["name"]
            value = str(params[key])
            if f.get("type") == "number" and key in ("quantity", "turns"):
                check("editable limit", int(f["min"]) <= int(value) <= int(f["max"]), True)
            elif key == "focus":
                check("unfocused", '<select name="focus"><option value="0" selected>None</option>' in page.html, True)
            elif key == "tier":
                check("tier offered", f'<option value="{value}"' in page.html, True)
            elif key == "focus":
                check("ordinary exploration", f'<select name="focus"><option value="{value}" selected>None</option>' in page.html, True)
            elif f.get("value") != value:
                break
            actual[key] = value
        else:
            matches.append(actual)
    check("one matching button " + str(post), len(matches), 1)
    return path, matches[0]


def cards(html, view, catalogue, category=None):
    # Sort order between unrelated chains is presentation only. Compare
    # the chosen tier, status and progress together within each article.
    expected = Counter()
    for c in view["cards"]:
        d = catalogue[c["id"]]
        if category and d["category"] != category:
            continue
        bar = (c["progress"], c["goal"]) if c["goal"] else None
        expected[d["category"], c["title"], c["id"] in view["owned"], bar] += 1
    actual = Counter()
    for part in re.findall(r"<article\b[^>]*>(.*?)</article>", html, re.S):
        key = re.search(r"<small>(.*?)</small>", part)[1]
        title = unescape(re.search(r"<h3>(.*?)</h3>", part)[1])
        status = re.search(r"<strong>(Locked|Unlocked)</strong>", part)[1]
        bars = re.findall(r'<progress\b[^>]*value="(\d+)"[^>]*max="(\d+)"', part)
        check("single goal", len(bars) <= 1, True)
        actual[key, title, status == "Unlocked", tuple(map(int, bars[0])) if bars else None] += 1
    check("missing and unexpected chains", (expected-actual, actual-expected), (Counter(), Counter()))


def inspect(page, name, state, catalogue):
    view, prefix = state.view, scope(name)
    html = unescape(page.html)
    for d in catalogue:
        if d["secret"]:
            for text in (d["title"], d["description"], d.get("flavor")):
                if text:
                    check("masked " + d["title"], text in html, False)
    expected = []
    if not view:
        expected.append((START, {}))
    else:
        cards(page.html, view, catalogue)
        check("total", f'{len(view["owned"])} / 155' in html, True)
        check("pending count", re.findall(r"(\d+) unclaimed\b", html), [str(view["unclaimed"])])
        if state.active != NONE:
            expected.append((TITLE, dict(achievement=NONE)))
        for i in view["owned"]:
            if catalogue[i].get("honor") and i != state.active:
                expected.append((TITLE, dict(achievement=i)))
        expected.extend((CLAIM, dict(achievement=i)) for i in view["claimable"])
    posts = [form(name, state.rev, path, **args) for path, args in expected]
    controls = [path for path, _ in page.forms if path.startswith(prefix+"/play/achievement-")]
    check("only supported actions", sorted(controls), sorted(path for path, _ in posts))
    for post in posts:
        button(page, post)


def browse(port, name, state, data, *, categories=False):
    prefix = scope(name)
    catalogue = data["catalogue"]

    def get(path):
        return rendered(request(port, prefix+path), name, state.rev)

    page = get(PAGE)
    inspect(page, name, state, catalogue)
    home = get("/")
    check("achievement link", prefix+PAGE in home.links, True)
    # The menu counts rewards that wait, like the original's.
    count = state.view["unclaimed"] if state.view else 0
    check("menu count", re.findall(r">Achievements( \(\d+\))?</a>", home.html), [f" ({count})" if count else ""])
    honors = re.findall(r'<span class="honor [^"]+">([^<]+)</span>', unescape(home.html))
    check("equipped title", honors, [] if state.active == NONE else [catalogue[state.active]["honor"]])
    if categories:
        for category in sorted({d["category"] for d in catalogue}):
            path = PAGE+"/"+category
            check("category link", prefix+path in page.links, True)
            cards(get(path).html, state.view, catalogue, category)
        for i, d in enumerate(catalogue):
            if d["secret"]:
                detail = unescape(get(f"{PAGE}/detail/{i}").html)
                check("secret detail", "???" in detail and d["title"] not in detail
                      and d["description"] not in detail, True)
        for suffix in ("/all", "/detail/155", "/detail/01"):
            check("unknown achievement path", request(port, prefix+PAGE+suffix), (404, b"Not found"))
    if state.view and 34 in state.view["owned"]:
        detail = get(PAGE+"/detail/34")
        tiers = sorted((d for d in catalogue if d["metric"] == 9), key=lambda d: d["rank"])
        check("all gathering tiers", re.findall(r"<h3>(.*?)</h3>", detail.html), [d["title"] for d in tiers])
    if state.view and 54 in state.view["owned"]:
        check("earned gear", "Claim gear" in get(PAGE+"/detail/54").html, True)
    if state.view and 30 in state.view["owned"]:
        check("claimable points", "Claim points" in get(PAGE+"/detail/30").html, True)
    if b"PR22 " in state.raw:
        ledger = data["ledger"]
        gross = ledger["board"]["tokens"]
        left = gross if b"PR23 " not in state.raw else state.view.get("balance", ledger["balance"])
        stock = get(SHOP)
        for path in (stock, get("/quests")):
            balances(path.html, dict(board=ledger["board"], balance=left, spent=gross-left))
        owned = state.view["owned"] if state.view else []
        offered = [str(item) for item, title in ((16, 153), (17, 154)) if state.view and title not in owned]
        check("prestige buttons", sorted(v for v in stock.values(BUY, "item") if v in ("16", "17")), offered)
    return page


def denials(port, name, state, cases):
    for path, fields, status, code in cases:
        error(request(port, *form(name, state.rev, path, **fields)), status, code)


def replay(binary, assets, save, campaign, data):
    name = campaign.name
    target = named.sibling(save, name) if name else save
    previous = None
    for index, step in enumerate(campaign.steps):
        before, after = step.before, step.after
        with resume(binary, assets, save, after.at) as port:
            with named.untouched(save):
                compare_bytes(target.read_bytes(), before.raw)
                if previous:
                    error(request(port, *previous), 409, "STALE_FORM")
                page = browse(port, name, before, data, categories=name == named.FIRST and index == 0)
                denials(port, name, before, step.denials)
                post = form(name, before.rev, step.path, **step.fields)
                if step.page:
                    if step.page != PAGE:
                        page = rendered(request(port, scope(name)+step.page), name, before.rev)
                    post = button(page, post)
                if name:
                    other = named.SECOND if name == named.FIRST else named.FIRST
                    error(request(port, scope(other)+step.path, post[1]), 400, "WRONG_CHARACTER")
                error(request(port, post[0], dict(post[1], rev=before.rev+1)), 409, "STALE_FORM")
            with named.untouched(save, name) if name else nullcontext():
                result = rendered(request(port, *post), name, after.rev)
                compare_bytes(target.read_bytes(), after.raw)
                notices = re.findall(r'<div [^>]*role="status"[^>]*>(.*?)</div>', result.html, re.S)
                prior = before.view["owned"] if before.view else []
                fresh = [data["catalogue"][i]["title"] for i in after.view["owned"] if i not in prior]
                links = re.findall(r'<a href="' + scope(name) + PAGE + r'">([^<]+)</a>', "".join(notices))
                titles = {d["title"] for d in data["catalogue"]}
                shown = [t for link in links for t in unescape(link).split(" · ") if t in titles]
                check("new awards only", Counter(shown), Counter(fresh))
                if step.path in (START, TITLE, CLAIM):
                    inspect(result, name, after, data["catalogue"])
                if step.path == CLAIM:
                    bank = player(before.raw)[1].split()
                    effective = min(64800, int(bank[2]) + (after.at-int(bank[4]))//1000)
                    credited = int(player(after.raw)[1].split()[2])-effective
                    check("reported actual credit", re.search(
                        rf"(?<![\d,]){credited:,} turns\b", " ".join(notices)) is not None, True)
            previous = post
    with named.untouched(save), resume(binary, assets, save, campaign.state.at) as port:
        compare_bytes(target.read_bytes(), campaign.state.raw)
        error(request(port, *previous), 409, "STALE_FORM")
        denials(port, name, campaign.state, campaign.denials)
        browse(port, name, campaign.state, data)


def characters(binary, assets, games, data):
    with fixture(named.ROOT) as save, preserved(save):
        with resume(binary, assets, save, NOW) as port:
            with named.untouched(save):
                directory = named.Page(ok(request(port, "/characters")))
                fields, = [fields for action, fields in directory.forms if action == named.CREATE]
                check("creation fields", [f["name"] for f in fields], ["name", "tracking"])
                box = fields[1]
                check("tracking default", (box["type"], box["value"], "checked" in box), ("checkbox", "1", True))
                error(request(port, named.CREATE, dict(name=named.FIRST, tracking=0)), 400, "INVALID_FORM")
            for key in ("birth", "optin"):
                g = games[key]
                inputs = dict(name=g.name)
                if key == "birth":
                    inputs[box["name"]] = box["value"]
                with named.untouched(save, g.name):
                    named.scoped(request(port, named.CREATE, inputs), g.name, 1)
                    compare_bytes(named.sibling(save, g.name).read_bytes(), g.steps[0].before.raw)
        for key in ("birth", "optin"):
            replay(binary, assets, save, games[key], data)
        # A broken sibling must neither shadow nor rewrite the healthy file.
        bad = named.sibling(save, named.SECOND)
        bad.write_bytes(patch(bad.read_bytes(), {4: 153}))
        with named.untouched(save), resume(binary, assets, save, NOW) as port:
            error(request(port, scope(named.SECOND)+PAGE), 503, "CHARACTER_UNAVAILABLE")
            browse(port, named.FIRST, games["birth"].state, data)


def delivery(binary, assets, step, data, lost):
    post = form("", step.before.rev, step.path, **step.fields)
    with fixture(step.before.raw) as save:
        with resume(binary, assets, save, step.after.at) as port:
            if lost:
                named.unread(port, *post, save)
            else:
                race(port, [post, post])
            compare_bytes(save.read_bytes(), step.after.raw)
        with resume(binary, assets, save, step.after.at, post) as port, preserved(save):
            compare_bytes(save.read_bytes(), step.after.raw)
            browse(port, "", step.after, data)


def corruptions(games):
    # patch indexes the decimal words after PR24. Each mutation starts from
    # a projected checkpoint which is also exercised as a positive restart.
    paid = games["full"].state.raw
    check("two award layout", paid.split()[13:21],
          [b"0", b"2", b"13", str(NOW).encode(), b"1", b"16", str(NOW).encode(), b"0"])
    for name, edits in {
        "early start": {0: 1}, "backwards": {0: NOW+1501}, "no first": {2: 0},
        "future first": {2: revision(paid)+1}, "extra commands": {3: 3},
        "missing debit": {3: 0}, "locked title": {4: 153}, "untitled": {4: 13},
        "unknown title": {4: 156}, "overspent gathers": {9: 4}, "rare without craft": {6: 1},
        "mask count": {12: 108}, "award count": {13: 156}, "unknown award": {17: 155},
        "premature": {15: NOW-1}, "late": {18: NOW+1501}, "duplicate": {17: 13},
        "noncanonical order": {14: 16, 16: 0, 17: 13, 19: 1}, "bad flag": {16: 2},
        "rewardless claim": {16: 0, 19: 1}, "unearned tier": {17: 17},
        "reserved": {17: 152}, "prestige without board": {17: 153, 3: 2},
    }.items():
        yield name, paid, patch(paid, edits)
    hunt = games["hunt"].state.raw
    check("mask layout", hunt.split()[13:16], [b"1", b"0", b"6"])
    for name, edits in {"normal": {14: 7}, "unseen": {14: 14}, "missing": {14: 2},
                        "empty": {14: 0}, "unknown mob": {13: 107}}.items():
        yield name, hunt, patch(hunt, edits)
    yield "duplicate mask", hunt, hunt.replace(b" 1 0 6 7 ", b" 2 0 6 0 6 7 ", 1)
    shop = games["shop"].state.raw
    yield "prestige date", shop, patch(shop, {0: NOW-1, 15: NOW-1})
    yield "missing purchase", shop, patch(shop, {3: 1})
    yield "truncated", paid, b" ".join(paid.split()[:19]) + b"\n"


def must_detect(label, fn, *args):
    try:
        fn(*args)
    except AssertionError:
        return
    raise AssertionError("missed negative control " + label)


def controls(data, games, bad):
    saves = []
    digest = sha256()
    for key, campaign in games.items():
        old = campaign.steps[0].before
        saves.append(old.raw)
        for step in campaign.steps:
            check("continuous history " + key, step.before, old)
            check("single commit", step.after.rev, old.rev+1)
            check("timestamp", int(step.after.raw.split()[2]), step.after.at)
            saves.append(step.after.raw)
            old = step.after
        check("last checkpoint", old, campaign.state)
    check("different corruptions", len({raw for _, _, raw in bad}), len(bad))
    for label, original, raw in bad:
        check("known good source", original in saves, True)
        check("distinct negative " + label, raw in saves, False)
        must_detect(label, compare_bytes, raw, original)
    for raw in saves + [raw for _, _, raw in bad]:
        check("single bounded record", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
        digest.update(raw)
    check("real gathering", games["birth"].state.view["owned"], [34])
    check("potion and skill", games["potion"].state.view["owned"], [19, 28, 29, 30])
    check("multi-award", games["hunt"].state.view["owned"], [0, 1, 2, 3, 52, 53, 54])
    check("permanent debit", games["shop"].state.view["balance"], 1)
    # Exercise the HTML comparator with a minimal offline secret card.
    card, = [c for c in data["views"]["empty"]["cards"] if c["id"] == 49]
    sample = dict(cards=[card], owned=[])
    html = ('<article><small>general</small><strong>Locked</strong><h3>???</h3>'
            '<progress value="0" max="1"></progress></article>')
    cards(html, sample, data["catalogue"])
    for wrong in [html*2, html.replace("???", data["catalogue"][49]["title"]),
                  html.replace('value="0"', 'value="1"'), html.replace("Locked", "Unlocked")]:
        must_detect("card mutation", cards, wrong, sample, data["catalogue"])
    return digest.hexdigest()


def run(game, binary=None, assets=None):
    data = reference(game)
    games = campaigns(data)
    bad = list(corruptions(games))
    digest = controls(data, games, bad)
    summary = dict(revision=PIN, saves_sha256=digest, negative_saves=len(bad),
                   created=["birth", "optin"], supplied=list(games)[2:],
                   forecast_posts=2+sum(len(g.steps) for g in games.values()),
                   supplied_objectives=data["ledger"]["supplied"], http=False)
    if binary is None:
        return summary
    characters(binary, assets, games, data)
    for key in summary["supplied"]:
        campaign = games[key]
        with fixture(campaign.steps[0].before.raw) as save:
            replay(binary, assets, save, campaign, data)
    for step in (games["full"].steps[-1], games["shop"].steps[2], games["potion"].steps[2]):
        for lost in (False, True):
            delivery(binary, assets, step, data, lost)
    frozen = games["full"].steps[-1].before
    with fixture(revised(frozen.raw, MAX_REV)) as save, preserved(save):
        with resume(binary, assets, save, NOW) as port:
            check("no actions at limit", named.Page(ok(request(port, PAGE))).forms, [])
            error(request(port, CLAIM, dict(rev=MAX_REV, achievement=13)), 409, "REVISION_LIMIT")
    with fixture(games["potion"].state.raw) as save:
        refused_start(binary, assets, save, NOW+2, "CLOCK_RANGE")
    for label, original, raw in bad:
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, int(original.split()[2]), "INVALID_SAVE")
            except (AssertionError, subprocess.TimeoutExpired) as exc:
                raise AssertionError("malformed PR24 " + label) from exc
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
