"""Precompute scroll campaigns, then replay in private fixed-clock Linux games.

python3 -B realm/checks/token_restart.py --reference-only --game ../turns-lab
python3 -B realm/checks/token_restart.py BINARY ASSETS [--game PATH]

Objective progress and underlying campaigns are supplied. Awards and debits
are projected by the pinned services. Only the replay opens loopback sockets.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import arrival_restart as named
from artisan_restart import PIN, birth, town, world
from build_restart import player
from compare import ROOT, canonical, check, encode, request
import forge_restart as forge
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import level, word
from journey_compare import LIMIT
from lifecycle import HERO, MAX_REV, NOW, error, fixture, ok, preserved, refused_start, reject
from outfit_restart import key
from pack_restart import packed
import quest_restart as quests
from site_restart import crowded, initial as site_start
from tactics_restart import mixed_saves
from talents_restart import book, race, revised
from upgrade import resume
from world_compare import BASE

SHOP = "/quest-shop"
# The first of them has one token less than a scroll costs. token-plans.mjs has the same names.
FIRST, SECOND = "Rowan_219", "rowan_219"
BUY = "/play/buy-scroll"
COST = {1: 40, 3: 35, 4: 75}
NAMES = {1: "Talent Reset Scroll", 3: "Forge Luck Scroll", 4: "Forge Protection Scroll"}


def reference(game):
    if game is None:
        game = ROOT / "game" if (ROOT / "game" / ".git").exists() else ROOT.parent / "turns-lab"
    cmd = ["node", Path(__file__).with_name("token-plans.mjs"), "--game", game]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("pinned services", (data["revision"], data["start"]), (PIN, NOW))
    return data["plans"]


def envelope(state, body):
    board = state["board"]
    a, w, b, x, c, y, luck, guard = state["counts"]
    spent = 40*a + 35*b + 75*c
    check("ledger", (spent, state["balance"] + spent), (state["spent"], board["tokens"]))
    check("purchase week", state["week"], board["week"] if spent else 0)
    inner = quests.envelope(state, body)
    if not spent:
        check("empty stock", state["counts"], [0]*8)
        return inner
    return f'PR23 {board["week"]} {spent} {a} {w} 0 {b} {x} {luck} {c} {y} {guard} '.encode() + inner


def loadout(key_name, plan):
    """Yield (body, next pair) for each Forge checkpoint, including the last."""
    at = plan["initial"]["board"]["updated"]
    orders = [e["order"] for e in plan["events"] if e["op"] == "forge"]
    if key_name in ("free", "guard"):
        # Existing serialised PR19 crafts, including the zero-turn bank.
        crafts = forge.bags(dict(pack=plan["pack"], free=orders[0]), True)
        before, after = next(crafts), next(crafts)
        for step, pair in [(before, (after.body["item"], after.body["sacrifice"])), (after, None)]:
            head, base = player(step.raw)
            yield head + patch(base, {3: at}), pair
        return

    s = town()
    s.update(character_xp=1_000_000, attributes=99, turn_at=at, carry=0)
    if key_name == "stock":
        # Two unnumbered epic copies in storage. No serial on a protected miss.
        epic = key(20, 4)
        s.update(seed=1800)
        yield world(s, [(epic-BASE, 0, 2)], 7), (epic+2000, epic+3000)
        forge.settle(s, orders[0], epic+2000, epic+3000)
        yield world(s, [(epic-BASE, 0, 1)], 7), None
        return

    check("legacy Forge case", key_name, "pair")
    s.update(seed=1)
    s["journey"]["gear"][1:3] = [3, 2]
    # Uncommon #2 is damaged and stashed. Preserve both properties, even
    # after changing rarity. PR21 retains the change count after destruction.
    edits = {2: (5999, 60)}
    changed, active = 0, []

    def save():
        forge.kit(s, [(i, *values) for i, values in sorted(edits.items())])
        prefix = forge.overlay(changed, *active) if changed else b""
        return prefix + packed(s, gear=[2] if edits[2][1] else [])

    for result, other in zip(orders, (22, 42, 3, 23), strict=True):
        yield save(), (2, other)
        forge.settle(s, result, 2, other)
        edits[other] = (0, 0)
        if result["status"] in (1, 4):
            changed += 1
            active = [(2, result)]
        elif result["status"] == 3:
            edits[2] = (0, 0)
            active = []
        else:
            check("protected roll", result["code"], active[0][1]["code"])
    yield save(), None


def purchase(name, rev, item):
    fields = dict(player=name, rev=rev) if name else dict(rev=rev)
    return quests.scope(name) + BUY, dict(fields, item=item)


def project(key_name, plan):
    name, state = plan["name"], plan["initial"]
    if name:
        body = birth().replace(named.FIRST.encode(), name.encode(), 1)
        named.initial(body, name)
    elif key_name == "reset":
        # A real saved rotation, talent-dependent fight, training and drops.
        body = mixed_saves()[-1]
    elif key_name == "exact":
        body = patch(packed(town()), {22: 67600, 23: 25})
    else:
        pieces = loadout(key_name, plan)
        body, pair = next(pieces)

    # Reserve room for supplied progress, prior awards, creation, gear issues,
    # training and fight histories. Subsequent revisions are actual POSTs.
    rev = 1000 + state["actions"] + state["board"]["next"]
    body = revised(body, rev)
    check("level", level(int(player(body)[1].split()[23])), plan["level"])
    raw = envelope(state, body)
    for event in plan["events"]:
        op, item = event["op"], event["id"]
        before, after = event["before"], event["after"]
        old = state["counts"].copy()
        if state["board"]["week"] != before["board"]["week"]:
            old[1:6:2] = [0, 0, 0]
        check("weekly rollover", before["counts"], old)
        check("no award on refresh", before["balance"], state["balance"])
        check("clock", before["board"]["updated"], event["at"])
        check("quest actions", after["actions"], state["actions"] + int(op in quests.VERBS))
        denied = [(*purchase(name, rev, int(i)), 400, code)
                  for i, code in before["offers"].items() if code]
        initial = raw
        if op == "buy":
            post = purchase(name, rev, item)
            check("offered", before["offers"][str(item)], None)
            index = 2 * list(COST).index(item)
            old[index] += 1
            old[index+1] += 1
            if item == 1:
                body = body.replace(book(36), b"", 1)
            else:
                old[6 if item == 3 else 7] = 3 if item == 3 else 1
        elif op == "forge":
            order = event["order"]
            path = forge.ROLL if order["wire"][0] else forge.UP
            post = path, forge.proposal(rev, *pair)
            denied.append((path, forge.proposal(rev, pair[0], pair[0]), 400, "FORGE_INVALID_SACRIFICE"))
            fields = player(body)[1].split()
            seed = int(fields[21])
            check("Forge inputs", order["wire"][-3:], [200 if old[6] else 0, int(bool(old[7])), seed])
            for _ in range(order["draws"]):
                seed = word(seed)
            body, pair = next(pieces)
            new = player(body)[1].split()
            check("draws and bank", (int(new[21]), int(new[2])), (seed, int(fields[2])-order["cost"]))
            old[6] -= order["consumed"] & 1
            old[7] -= order["consumed"] >> 1
        else:
            check("earned award offered", (op, item) in quests.offers(before["board"]), True)
            post = quests.submission(name, rev, op, item, event["at"])
        if op not in quests.VERBS:
            check("unchanged board after refresh", after["board"], before["board"])
        check("stock transition", after["counts"], old)
        body = revised(body, rev+1)
        raw = envelope(after, body)
        yield quests.Step(event, rev, initial, raw, post, denied)
        state, rev = after, rev+1


def balances(html, state):
    for label in [f'Quest tokens · {state["balance"]:,} available',
                  f'{state["board"]["tokens"]:,} earned · {state["spent"]:,} spent in total']:
        check(label, label in html, True)


def inspect_shop(response, name, rev, state):
    page = named.scoped(response, name, rev) if name else named.Page(ok(response))
    balances(page.html, state)
    check("shop revision", f"<span>Save {rev}</span>" in page.html, True)
    check("board link", quests.scope(name)+"/quests" in page.links, True)
    cards = page.html.split("<article")[1:]
    check("local catalogue", len(cards), 15)
    expected = []
    counts = state["counts"]
    for i, item in enumerate(COST):
        card, = [part.split("</article>")[0] for part in cards if f'id="scroll-{item}"' in part]
        check("product identity", f'id="scroll-{item}"' in card, True)
        check("product name", NAMES[item] in card, True)
        check("price", f"{COST[item]} tokens" in card, True)
        check("weekly purchases", f"{counts[2*i+1]} / {1 if i == 0 else 2} this week" in card, True)
        check("lifetime", f"Lifetime purchases · {counts[2*i]}<" in card, True)
        uses = counts[5+i] if i else 0
        check("active effect", "Active ·" in card, bool(uses))
        if uses:
            check("charges", f"Active · {uses} charge" in card, True)
        if not state["offers"][str(item)]:
            path, form = purchase(name, rev, item)
            expected.append((path, [(k, str(v)) for k, v in form.items()]))
    offered = named.Page(named.unguided(page.html)).forms
    actual = [(path, [(a["name"], a["value"]) for a in fields]) for path, fields in offered
              if any(a["name"] == "item" and int(a["value"]) in COST for a in fields)]
    check("offered scroll controls", actual, expected)
    return page.html


def inspect(port, name, rev, state):
    prefix = quests.scope(name)
    html = quests.inspect_board(request(port, prefix+"/quests"), name, rev, state["board"])
    balances(html, state)
    check("shop link", prefix+SHOP in named.Page(html).links, True)
    return inspect_shop(request(port, prefix+SHOP), name, rev, state)


def quote(port, post, order):
    path, form = post
    page = named.Page(ok(request(port, f'/forge/{form["item"]}')))
    forms = [[(a["name"], a["value"]) for a in controls] for p, controls in page.forms if p == path]
    check("one Forge confirmation", forms.count([(k, str(v)) for k, v in form.items()]), 1)
    check("quoted turns", f'<b>{order["cost"]:,} turns</b>' in page.html, True)
    if path == forge.UP:
        check("quoted chance", f'{100*order["chance"]:.1f}% success' in page.html, True)
        check("quoted protection", "target is protected" in page.html, bool(order["wire"][-2]))


def receipt(html, step):
    event = step.event
    op, item = event["op"], event["id"]
    check("receipt revision", f"<span>Save {step.rev+1}</span>" in html, True)
    if op == "forge":
        order = event["order"]
        outcomes = {1: "Upgrade succeeded", 2: "Upgrade failed · Target protected",
                    3: "Target destroyed", 4: "Bonuses rerolled"}
        check("Forge result", outcomes[order["status"]] in html, True)
        check("charged turns", f'Spent {order["cost"]:,} turns' in html, True)
        for bit, label in [(1, "Used one charge of Forge Luck"), (2, "Used Forge Protection")]:
            check(label, label in html, bool(order["consumed"] & bit))
        return
    balances(html, event["after"])
    if op == "buy":
        check("product", "Purchased " + NAMES[item] in html, True)
        check("debit", f"Spent {COST[item]} tokens" in html, True)
        if item == 1:
            points = 5 if book(36) in step.initial else 0
            check("refund", f"{points} points refunded" in html, True)
    else:
        reward = event["after"]["balance"] - event["before"]["balance"]
        check("earned after debit", reward > 0 and f"+{reward} tokens" in html, True)


def replay(binary, assets, save, plan, steps):
    name = plan["name"]
    target = named.sibling(save, name) if name else save
    retry = None
    for step in steps:
        event = step.event
        path, form = step.post
        with resume(binary, assets, save, event["at"]) as port:
            with named.untouched(save):
                compare_bytes(target.read_bytes(), step.initial)
                if retry:
                    error(request(port, *retry), 409, "STALE_FORM")
                first = inspect(port, name, step.rev, event["before"])
                if event["op"] == "forge":
                    quote(port, step.post, event["order"])
                if not retry and "plain" in plan:
                    route, controls = steps[-1].post
                    quote(port, (route, dict(controls, rev=step.rev)), plan["plain"])
                for route, fields, status, code in step.denials:
                    error(request(port, route, fields), status, code)
                if name and event["op"] == "buy":
                    other = SECOND if name == FIRST else FIRST
                    error(request(port, quests.scope(other)+BUY, form), 400, "WRONG_CHARACTER")
                    error(request(port, BUY, form), 400, "INVALID_FORM")
                    error(request(port, path, dict(rev=step.rev, item=3)), 400, "WRONG_CHARACTER")
                check("stable shop", ok(request(port, quests.scope(name)+SHOP)), first)
            with named.untouched(save, name) if name else nullcontext():
                old = target.stat()
                receipt(ok(request(port, path, form)), step)
                check("replaced save", target.stat().st_ino != old.st_ino, True)
                compare_bytes(target.read_bytes(), step.raw)
            with named.untouched(save):
                inspect(port, name, step.rev+1, event["after"])
            retry = step.post
    last = steps[-1]
    with named.untouched(save), resume(binary, assets, save, last.event["at"]) as port:
        compare_bytes(target.read_bytes(), last.raw)
        inspect(port, name, last.rev+1, last.event["after"])
        error(request(port, *retry), 409, "STALE_FORM")


def delivery(binary, assets, options, lost):
    first = options[0]
    at = first.event["at"]
    with fixture(first.initial) as save:
        with resume(binary, assets, save, at) as port:
            if lost:
                named.unread(port, *first.post, save)
                winner = first
            else:
                index, page = race(port, [s.post for s in options])
                winner = options[index]
                receipt(page.html, winner)
            compare_bytes(save.read_bytes(), winner.raw)
        with resume(binary, assets, save, at, winner.post) as port, preserved(save):
            inspect(port, "", winner.rev+1, winner.event["after"])
            compare_bytes(save.read_bytes(), winner.raw)


def crowded_board(state, at=NOW):
    # Fit PR22 just inside the existing 64 KiB campaign limit. Use the
    # established crowded-site fixture to size a shorter, valid journal.
    _, last = crowded()
    s = site_start()
    s.update(rev=2000, character_xp=67600, attributes=25)
    j = s["journey"]
    if at != NOW:
        j["summary"]["at"] = at
    for end in range(last, last-24, -1):
        j.update(next_id=end+1, events=[[42, 2, end, 0, 0, 2, 0, 0]],
                 sites=[dict(id=i, at=at, family=0, size=0, count=2, slots=[1, 0, 0, 1]*2)
                        for i in range(3, end+1)])
        raw = envelope(state, packed(s))
        if len(raw) <= LIMIT:
            return raw
    raise AssertionError("no near-limit campaign")


def barriers(games):
    ready = games["exact"][-1]
    at, rev = ready.event["at"], ready.rev
    for fields in (dict(rev=rev), dict(item=3), dict(rev=rev, item=-1), dict(rev=rev, item="03"),
                   dict(rev=rev, item=2**32), dict(rev=rev, item=3, cost=0),
                   [("rev", rev), ("item", 3), ("item", 1)]):
        yield ready.initial, at, BUY, fields, 400, "INVALID_FORM"
    # These products now exist. Keep a refusal for every one on the same
    # saved game, including missing and unexpected destinations.
    yield ready.initial, at, BUY, dict(rev=rev, item=0), 400, "INSUFFICIENT_TOKENS"
    for item in (2, 5, 6, 7, 8, 9, 10, 12, 14):
        yield ready.initial, at, BUY, dict(rev=rev, item=item, target=0), 400, "INVALID_FORM"
    for item, code in [(11, "MISSING_TARGET_ZONE"), (13, "MISSING_TARGET_MOB")]:
        yield ready.initial, at, BUY, dict(rev=rev, item=item), 400, code
    for item in (15, 16, 17, 18, MAX_REV):
        yield ready.initial, at, BUY, dict(rev=rev, item=item), 404, "SHOP_ITEM_NOT_FOUND"
    for item in COST:
        yield encode(7, HERO), NOW, BUY, dict(rev=7, item=item), 400, "INSUFFICIENT_TOKENS"
    yield revised(ready.initial, MAX_REV), at, BUY, dict(rev=MAX_REV, item=3), 409, "REVISION_LIMIT"
    full = crowded_board(ready.event["before"])
    check("no room for debit", len(full) + len(ready.raw)-len(ready.initial) > LIMIT, True)
    yield full, at, BUY, dict(rev=2000, item=3), 400, "CAMPAIGN_LIMIT"
    order = games["pair"][3]
    yield revised(order.initial, order.rev, 249), order.event["at"], *order.post, 400, "INSUFFICIENT_TURNS"
    second = games["pair"][-1]
    yield second.raw, second.event["at"], BUY, dict(rev=second.rev+1, item=4), 400, "WEEKLY_LIMIT_REACHED"


def corruptions(games):
    exact = games["exact"][-1]
    both = games["pair"][1]
    fields = "PR23 week spent talent weeklyTalent unused luck weeklyLuck uses guard weeklyGuard protection".split()

    def change(step, **edits):
        parts = step.raw.split(b" ", len(fields))
        check("shop record", (parts[0], parts[-1][:4]), (b"PR23", b"PR22"))
        for field, value in edits.items():
            parts[fields.index(field)] = str(value).encode()
        return b" ".join(parts)

    for name, value in [("week", 0), ("week", 2**64), ("week", exact.event["at"]),
                        ("spent", 0), ("spent", 34), ("spent", "035"), ("spent", 2**32),
                        ("talent", 2**32-1), ("unused", 1), ("luck", 0), ("weeklyLuck", 2),
                        ("weeklyLuck", 0), ("uses", 4), ("protection", 1)]:
        yield f"{name}={value}", change(exact, **{name: value})
    yield "overdraw", change(exact, spent=70, luck=2, weeklyLuck=2)
    yield "weekly cap", change(both, spent=180, luck=3, weeklyLuck=3)
    yield "no prior week", change(both, weeklyGuard=0)
    yield "over-grant", change(both, protection=2)
    yield "empty", change(exact, week=0, spent=0, luck=0, weeklyLuck=0, uses=0)
    yield "no purchase revision", revised(exact.raw, exact.event["after"]["actions"])
    protected = games["pair"][4]
    yield "missing protected attempt", revised(protected.raw, protected.event["after"]["actions"]+4)
    prefix = exact.raw.split(b"PR22", 1)[0]
    yield "no board", prefix + named.ROOT
    yield "nested", prefix + exact.raw
    yield "spacing", exact.raw.replace(b"PR23 ", b"PR23  ", 1)
    header = exact.raw.split(b"PR22 ", 1)[1].split(b" ", 5)
    check("gross before mutation", header[4], b"35")
    header[4] = b"0"
    yield "lost gross credit", prefix + b"PR22 " + b" ".join(header)


def run(game, binary=None, assets=None):
    plans = reference(game)
    games = {k: list(project(k, v)) for k, v in plans.items()}
    steps = [s for group in games.values() for s in group]
    bad = dict(corruptions(games))
    blocked = list(barriers(games))
    saves = [g[0].initial for g in games.values()] + [s.raw for s in steps] + [b[0] for b in blocked]
    check("distinct mutations", len(set(bad.values())), len(bad))
    check("disjoint controls", set(saves).isdisjoint(bad.values()), True)
    for raw in [*saves, *bad.values()]:
        check("bounded record", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
    masks = {s.event["order"]["consumed"] for s in steps if "order" in s.event}
    check("all consumption masks", masks, {0, 1, 2, 3})
    competing = [games["free"][0], games["guard"][0]]
    compare_bytes(competing[0].initial, competing[1].initial)
    protected = games["pair"][4]
    check("coupled retry", protected.event["order"]["consumed"], 3)
    retries = [competing, [protected, protected]]
    conflicts = [games["reset"][0], protected]
    planned = dict(posts=len(steps), refusals=sum(len(s.denials) for s in steps),
                   barriers=len(blocked), malformed=len(bad), races=len(retries),
                   lostReplies=len(retries), conflicts=len(conflicts), rollback=1)
    summary = dict(referenceOnly=binary is None, revision=PIN, campaigns=list(games), planned=planned,
                   synthetic="Supplied levels, gear, histories, clocks, draws and objective progress. "
                             "Pinned quest claims and bonuses supply all tokens.",
                   limits="Simulated services and local save replacement. No database, browser or physical disk faults.",
                   reference_sha256=sha256(canonical(plans).encode()).hexdigest(),
                   saves_sha256=sha256(b"".join(saves)).hexdigest(),
                   corrupt_sha256=sha256(b"".join(bad.values())).hexdigest())
    if binary is None:
        return summary
    for name, group in games.items():
        who = plans[name]["name"]
        with fixture(named.ROOT if who else group[0].initial) as save:
            if who:
                other = SECOND if who == FIRST else FIRST
                named.sibling(save, other).write_bytes(birth().replace(named.FIRST.encode(), other.encode(), 1))
                named.sibling(save, who).write_bytes(group[0].initial)
            try:
                replay(binary, assets, save, plans[name], group)
            except AssertionError as exc:
                raise AssertionError(f"scroll campaign {name}") from exc
    for options in retries:
        for lost in (False, True):
            delivery(binary, assets, options, lost)
    for step in conflicts:
        quests.interrupted(binary, assets, step)
    for raw, at, path, fields, status, code in blocked:
        if code == "CAMPAIGN_LIMIT":
            # The sites of the recorded save have expired by then, so the game gives them up and sells the scroll.
            with fixture(raw) as save, resume(binary, assets, save, at) as port:
                ok(request(port, path, fields))
                check("room for the order", save.stat().st_size < LIMIT // 2, True)
            # It refuses while every site still has opponents.
            raw = crowded_board(games["exact"][-1].event["before"], at)
        with fixture(raw) as save, resume(binary, assets, save, at) as port:
            reject(port, save, path, fields, status, code)
    monday = games["reset"][-1]
    with fixture(monday.raw) as save:
        refused_start(binary, assets, save, monday.event["at"]-1, "CLOCK_RANGE")
    for label, raw in bad.items():
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, monday.event["at"], "INVALID_SAVE")
            except (AssertionError, subprocess.TimeoutExpired) as exc:
                raise AssertionError(f"malformed shop record {label}") from exc
    summary["passed"] = [*games, "delivery", "conflicts", "barriers", "rollback", "malformed"]
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--game", type=Path)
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
