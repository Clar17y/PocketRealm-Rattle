"""Fixed-clock loopback campaigns using only private temporary save directories.

python3 -B realm/checks/quest_restart.py --reference-only --game ../turns-lab
python3 -B realm/checks/quest_restart.py BINARY ASSETS [--game PATH]

Only the two miners start at character creation. Build every expectation from
the archived services and independent gameplay projections before starting HTTP.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from threading import Barrier

import arrival_restart as named
from artisan_restart import PIN, birth
from build_restart import player
from compare import ROOT, canonical, check, encode, instance, request
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import level, word
from journey_compare import LIMIT
from lifecycle import HERO, NOW, error, fixture, ok, preserved, refused_start, reject
import patrol_restart as patrol
from site_restart import crowded
from upgrade import resume


QUEST = "/play/quest-"
# Their first quests suit the forms below. quest-plans.mjs has the same names.
FIRST, SECOND = "Rowan_0378370", "rowan_0378370"
VERBS = ("open", "claim", "reroll", "bonus")
HEADER = "next seed tokens past started updated day week rerolled bonus bonus_at".split()
ROW = "id kind level target progress reward prefix assigned completed claimed".split()


def reference(game):
    if game is None:
        game = ROOT / "game" if (ROOT / "game" / ".git").exists() else ROOT.parent / "turns-lab"
    cmd = ["node", Path(__file__).with_name("quest-plans.mjs"), "--game", game]
    data = json.loads(subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=120))
    check("quest source", (data["revision"], data["start"]), (PIN, NOW))
    trips = patrol.reference(game)
    journeys = {g["name"]: patrol.Campaign(g, trips["sword"]) for g in trips["games"]
                if g["name"] in data["plans"]}
    return data["plans"], journeys


def envelope(event, body):
    board = event["board"]
    if not board:
        check("unopened", event["actions"], 0)
        return body
    fields = [event["prefixed"], event["actions"], *(board[k] for k in HEADER)]
    for row in board["rows"]:
        fields.extend(row[k] for k in ROW)
    check("quest record width", len(fields), 53)
    check("unsigned decimals", all(type(n) is int and n >= 0 for n in fields), True)
    return b"PR22 " + " ".join(map(str, fields)).encode("ascii") + b" " + body


def scope(name):
    return f"/c/{name}" if name else ""


def submission(name, rev, op, value=None, at=None):
    form = dict(player=name, rev=rev) if name else dict(rev=rev)
    if op in VERBS:
        path = QUEST + op
        if op != "open":
            form["quest"] = value
        if op == "reroll":
            form["day"] = at // 86_400_000
    elif op in ("gather", "short"):
        path = "/play/gather"
        form.update(node=0, turns=29 if op == "short" else 180)
    elif op == "craft":
        path = "/play/craft"
        form.update(recipe=0, quantity=value)
    else:
        check("route", op, "travel")
        path = "/play/travel"
        form["destination"] = value
    return scope(name) + path, form


def trip_signals(trip):
    events = []
    for fight in trip["fights"]:
        if fight["result"] == 1:
            events.append([0, 1])
            if fight["prefix"]:
                events.append([1, 1, fight["prefix"]])
    if trip["lane"] != "travel":
        events.append([2, trip["spent"]])
    elif all(f["result"] == 1 for f in trip["fights"]):
        events.append([4, 1])
    return events


def miner(op, value):
    # Six copper gathers starting from the untouched combat seed. Two rubies
    # and three refined bars match the independent smith starter campaign.
    if op == "gather":
        seed = 12345
        gems = 0
        for _ in range(6):
            seed = word(seed)
            gems += seed / 2**32 < .03
        check("starter gems", gems, 2)
        return {1: 64620, 20: seed, 22: 9, 24: 0, 30: 30, 31: 30, 42: 6, 45: gems}
    if op == "craft":
        check("refining batch", value, 3)
        return {1: 64605, 22: 16, 42: 0, 48: 3, 55: 24, 56: 24}
    check("starter route", op, "travel")
    return {17: value, 18: 1-value}


@dataclass(frozen=True)
class Step:
    event: dict
    rev: int
    initial: bytes
    raw: bytes
    post: tuple | None
    denials: list


def project(plans, journeys):
    games = {}
    for key, plan in plans.items():
        name, bracket = plan["name"], plan["level"]
        events = plan["events"]
        steps = games[key] = []
        if name:
            body = birth().replace(named.FIRST.encode(), name.encode(), 1)
            named.initial(body, name)
        elif key in journeys:
            history = journeys[key].steps
            first = next(i for i, step in enumerate(history) if step.trip)
            body = history[first-1].raw
            trips = iter(history[first:])
        elif key == "upgrade":
            body = encode(7, HERO)
        else:
            xp = 100 * bracket**2
            check("supplied level", level(xp), bracket)
            body = patch(encode(37, HERO, epoch=NOW), {22: xp, 23: bracket-1})
        raw = body
        actions = 0
        for e in events:
            op, value = e["op"], e.get("id")
            head, base = player(body)
            rev = int(base.split()[1])
            if op == "supply":
                # Separate test input. No HTTP action creates the injected
                # progress. Leave revision space for the synthetic history.
                body = patch(base, {0: 70})
                raw = envelope(e, body)
                steps = games[key + "-supplied"] = []
                continue
            initial = raw
            denied = [(*submission(name, rev, verb, target, e["at"]), 400, code)
                      for verb, target, code in e["refused"]]
            post = None
            if op == "trip":
                trip = next(trips)
                check("original net events", trip_signals(trip.trip), e["signals"])
                check("patrol revision offset", trip.form["rev"] + actions, rev)
                post = trip.path, dict(trip.form, rev=rev)
                head, base = player(trip.raw)
                body = head + patch(base, {0: rev+1})
            elif op != "read":
                post = submission(name, rev, op, value, e["at"])
                edits = {} if op in VERBS else miner(op, value)
                if base.startswith(b"PR1 "):
                    check("legacy opens only", op, "open")
                    base = encode(rev, HERO, epoch=NOW)
                body = head + patch(base, {0: rev+1, **edits})
            actions += int(op in VERBS)
            check("quest request count", e["actions"], actions)
            if post:
                raw = envelope(e, body)
                check("one revision", int(player(raw)[1].split()[1]), rev+1)
            steps.append(Step(e, rev, initial, raw, post, denied))
    return games


def corruptions(games):
    # Start every mutation from a checkpoint that also reopens positively.
    # Use field names so the tests do not depend on decimal widths.
    opened, rolled = games["awards26"]
    supplied = games["awards26-supplied"]
    ready, paid, held = supplied[0].initial, supplied[3].raw, supplied[5].raw

    def change(raw, columns):
        fields = raw.split(b" ", 54)
        check("envelope", (fields[0], len(fields)), (b"PR22", 55))
        for key, value in columns.items():
            if isinstance(key, tuple):
                slot, field = key
                index = 3 + len(HEADER) + 10*slot + ROW.index(field)
            else:
                index = ["PR22", "prefixed", "actions", *HEADER].index(key)
            fields[index] = str(value).encode("ascii")
        return b" ".join(fields)

    for key, value in [
        ("prefixed", 1), ("prefixed", 2), ("actions", 0), ("actions", "01"), ("actions", 1000),
        ("seed", 0), ("seed", 2**32), ("next", 4), ("next", 2**32-1), ("started", 0),
        ("updated", NOW-1), ("day", NOW), ("week", NOW), ("rerolled", NOW),
        ("tokens", 1), ("bonus", 18), ("bonus_at", NOW),
        ((0, "id"), 2), ((0, "id"), "01"), ((1, "kind"), 13), ((3, "kind"), 3),
        ((0, "level"), 27), ((0, "target"), 0), ((0, "reward"), 8), ((0, "reward"), 99),
        ((0, "assigned"), NOW+1), ((0, "prefix"), 1), ((0, "progress"), 9999),
        ((0, "completed"), NOW), ((1, "claimed"), NOW),
    ]:
        yield f"{key}={value}", change(opened.raw, {key: value})
    yield "past before any rollover", change(opened.raw, {"tokens": 3, "past": 3})
    yield "nested", envelope(opened.event, opened.raw)
    yield "double space", opened.raw.replace(b"PR22 ", b"PR22  ", 1)
    yield "missing replacement time", change(rolled.raw, {"rerolled": 0})
    yield "old replacement id", change(rolled.raw, {(0, "id"): 1})
    yield "before completion", change(ready, {(0, "claimed"): NOW+1})
    yield "no completion", change(ready, {(2, "completed"): 0})
    yield "lost credit", change(paid, {"tokens": 0})
    yield "missing payment revision", change(paid, {"actions": 5})
    yield "unpaid daily", change(paid, {(0, "claimed"): 0})
    yield "early bonus", change(paid, {"bonus_at": NOW+4})
    yield "wrong bonus", change(paid, {"bonus": 19, "tokens": supplied[3].event["board"]["tokens"]+1})
    yield "stale daily", change(held, {(0, "assigned"): NOW})
    yield "paid weekly twice", change(held, {"past": supplied[5].event["board"]["tokens"]})
    # Valid high-band terms in isolation. There is no arena yet, and the casino's were not drawn.
    for kind, target, reward in [(7, 5, 8), (8, 2000, 6), (9, 2000, 6), (10, 25, 5)]:
        yield f"{'excluded' if kind < 9 else 'undrawn'} {kind}", change(opened.raw, {(0, "kind"): kind, (0, "target"): target,
                                                      (0, "reward"): reward})
    first = opened.event["board"]["rows"][0]
    yield "repeated template", change(opened.raw, {(1, k): first[k] for k in ("kind", "target", "reward")})
    yield "impossible prefix", change(opened.raw, {(0, "kind"): 1, (0, "prefix"): 11,
                                                  (0, "target"): 8, (0, "reward"): 8})
    yield "overflow", change(ready, {(0, "completed"): 2**64})
    yield "lost sighting", change(games["legacy"][-1].raw, {"prefixed": 0})


def offers(board):
    if board is None:
        yield "open", None
        return
    for row in board["rows"]:
        if row["completed"] and not row["claimed"]:
            yield "claim", row["id"]
        elif not row["completed"] and not board["rerolled"]:
            yield "reroll", row["id"]
    if all(r["claimed"] for r in board["rows"][:3]) and not board["bonus_at"]:
        yield "bonus", board["rows"][0]["id"]


def moved(before, after):
    """What an action brought to each quest. A new one started from zero."""
    old = {row["id"]: row["progress"] for row in before["rows"]} if before else {}
    return [row for row in (after["rows"] if after else []) if row["progress"] > old.get(row["id"], 0)]


def announced(reply, board, prefix, rows):
    """Only the reply names the quests that moved, with their titles on the board."""
    titles = dict(re.findall(r'<h3 id="quest-(\d+)">([^<]*)</h3>', board))
    lines = []
    for row in rows:
        link = f'<a href="{prefix}/quests">{titles[str(row["id"])]}</a>'
        lines.append(f"Quest complete · {link}" if row["completed"] else f"Quest progress · {link} {row['progress']:,} / {row['target']:,}")
    notice = r'<div class="notice">(Quest .*?)</div>'
    check("moved quests", re.findall(notice, reply), ["<br>".join(lines)] if lines else [])
    check("no news on a page that is only read", re.findall(notice, board), [])


def inspect_board(response, name, rev, board, award=None):
    page = named.scoped(response, name, rev) if name else named.Page(ok(response))
    check("displayed revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
    expected = []
    for op, target in offers(board):
        path, form = submission(name, rev, op, target, board["day"] if board else None)
        expected.append((path, [(key, str(value)) for key, value in form.items()]))
    actual = []
    for action, controls in page.forms:
        if QUEST in action:
            check("quest controls", all(a.get("type") == "hidden" for a in controls), True)
            actual.append((action, [(a["name"], a["value"]) for a in controls]))
    check("ordered controls and current actions", sorted(actual), sorted(expected))
    rows = board["rows"] if board else []
    check("assignment IDs", re.findall(r'\bid="quest-(\d+)"', page.html), [str(r["id"]) for r in rows])
    bars = re.findall(r'<progress\b[^>]*\bvalue="(\d+)"[^>]*\bmax="(\d+)"', page.html)
    check("visible progress", bars, [(str(r["progress"]), str(r["target"])) for r in rows])
    if award is not None:
        check("saved receipt", 'role="status"' in page.html, True)
        if award:
            check("receipt amount", f"+{award} tokens" in page.html, True)
    return page.html


def menu(port, prefix, board):
    """The menu counts the completed quests that wait, like the original's."""
    count = sum(bool(r["completed"]) and not r["claimed"] for r in board["rows"]) if board else 0
    home = ok(request(port, prefix+"/"))
    check("menu count", re.findall(r">Quest board( \(\d+\))?</a>", home), [f" ({count})" if count else ""])


def replay(binary, assets, save, steps, name=""):
    target = named.sibling(save, name) if name else save
    prefix = scope(name)
    retry = None
    for index, step in enumerate(steps):
        e = step.event
        with resume(binary, assets, save, e["at"]) as port:
            with named.untouched(save):
                compare_bytes(target.read_bytes(), step.initial)
                if index == 0:
                    for path in ("/", "/character"):
                        page = named.Page(ok(request(port, prefix+path)))
                        check("board link", prefix+"/quests" in page.links, True)
                if retry:
                    error(request(port, *retry), 409, "STALE_FORM")
                get = prefix + "/quests"
                menu(port, prefix, e["before"])
                # Compare the same visit. Leaving for the menu rotates the greeting.
                first = inspect_board(request(port, get), name, step.rev, e["before"])
                for path, form, status, code in step.denials:
                    error(request(port, path, form), status, code)
                if name and e["op"] in VERBS:
                    path, form = step.post
                    other = SECOND if name == FIRST else FIRST
                    suffix = path.removeprefix(prefix)
                    error(request(port, scope(other)+suffix, form), 400, "WRONG_CHARACTER")
                    error(request(port, suffix, form), 400, "INVALID_FORM")
                    error(request(port, path, dict(list(form.items())[1:])), 400, "WRONG_CHARACTER")
                check("stable projection after refusals", ok(request(port, get)) == first, True)
            if not step.post:
                continue
            with named.untouched(save, name) if name else nullcontext():
                path, fields = step.post
                # As on other numeric forms, verify the order emitted above,
                # but use field names to submit an equivalent reversed claim.
                if not name and e["op"] == "claim":
                    fields = dict(reversed(fields.items()))
                reply = request(port, path, fields)
                if e["op"] in VERBS:
                    inspect_board(reply, name, step.rev+1, e["board"], e["award"])
                compare_bytes(target.read_bytes(), step.raw)
            with named.untouched(save):
                board = inspect_board(request(port, get), name, step.rev+1, e["board"])
                menu(port, prefix, e["board"])
            announced(ok(reply), board, prefix, moved(e["before"], e["board"]))
            retry = step.post
    last = steps[-1]
    with named.untouched(save), resume(binary, assets, save, last.event["at"]) as port:
        compare_bytes(target.read_bytes(), last.raw)
        inspect_board(request(port, prefix+"/quests"), name, last.rev+int(bool(last.post)), last.event["board"])
        if retry:
            error(request(port, *retry), 409, "STALE_FORM")


def characters(binary, assets, games):
    with fixture(named.ROOT) as save, preserved(save):
        with resume(binary, assets, save, NOW) as port:
            for name in (FIRST, SECOND):
                with named.untouched(save, name):
                    named.scoped(request(port, named.CREATE, dict(name=name)), name, 1)
                    compare_bytes(named.sibling(save, name).read_bytes(), games[name][0].initial)
        for name in (FIRST, SECOND):
            replay(binary, assets, save, games[name], name)


def delivery(binary, assets, step, lost):
    with fixture(step.initial) as save:
        at = step.event["at"]
        path, form = step.post
        with resume(binary, assets, save, at) as port:
            if lost:
                named.unread(port, path, form, save)
            else:
                gate = Barrier(2, timeout=5)

                def send(_):
                    gate.wait()
                    return request(port, path, form)

                with ThreadPoolExecutor(2) as clients:
                    winner, loser = sorted(clients.map(send, range(2)))
                inspect_board(winner, "", step.rev+1, step.event["board"], step.event["award"])
                error(loser, 409, "STALE_FORM")
            compare_bytes(save.read_bytes(), step.raw)
        with resume(binary, assets, save, at, step.post) as port, preserved(save):
            inspect_board(request(port, "/quests"), "", step.rev+1, step.event["board"])
            compare_bytes(save.read_bytes(), step.raw)


def interrupted(binary, assets, step):
    # An external edit between load and publication invalidates this award.
    with fixture(step.initial) as save:
        with instance(binary, assets, save.parent, step.event["at"]) as (port, proc):
            save.write_bytes(named.ROOT)
            with preserved(save):
                error(request(port, *step.post), 409, "SAVE_CONFLICT")
                check("stop after conflict", proc.wait(timeout=3), 1)
        with resume(binary, assets, save, step.event["at"]) as port, preserved(save):
            inspect_board(request(port, "/quests"), "", 1, None)


def barriers(games):
    ready = games["awards11-supplied"][0]
    rev = ready.rev
    for op in ("claim", "reroll", "bonus"):
        for form in (dict(rev=rev), dict(quest=3), dict(rev=rev, quest="03"),
                     dict(rev=rev, quest=2**32), dict(rev=rev, quest=-1),
                     [("rev", rev), ("quest", 3), ("quest", 3)], dict(rev=rev, quest=3, reward=1)):
            if op == "reroll":
                # Keep each malformed field under test even with a valid day.
                form = list(form.items()) if isinstance(form, dict) else form
                form.append(("day", ready.event["at"] // 86_400_000))
            yield ready.initial, ready.event["at"], QUEST+op, form, 400, "INVALID_FORM"
    yield ready.initial, ready.event["at"], QUEST+"open", dict(rev=rev, quest=3), 400, "INVALID_FORM"
    full = crowded()[0]
    check("too full for PR22", 0 <= LIMIT-len(full) < 100, True)
    yield full, NOW, QUEST+"open", dict(rev=int(full.split()[1])), 400, "CAMPAIGN_LIMIT"
    maximum = 2**32-1
    yield encode(maximum, HERO, epoch=NOW), NOW, QUEST+"open", dict(rev=maximum), 409, "REVISION_LIMIT"


def run(game, binary=None, assets=None):
    plans, journeys = reference(game)
    games = project(plans, journeys)
    bad = dict(corruptions(games))
    blocked = list(barriers(games))
    steps = [s for group in games.values() for s in group]
    saves = [s.initial for s in steps] + [s.raw for s in steps if s.post] + [b[0] for b in blocked]
    check("distinct mutations", len(set(bad.values())), len(bad))
    check("positive and negative sets", set(saves).isdisjoint(bad.values()), True)
    for raw in [*saves, *bad.values()]:
        check("bounded single record", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
    news = [row for s in steps if s.post for row in moved(s.event["before"], s.event["board"])]
    check("quests that move and finish", {row["completed"] != 0 for row in news}, {False, True})
    for step in steps:
        if step.post and step.event["op"] in VERBS:
            check("action offered", (step.event["op"], step.event.get("id")) in offers(step.event["before"]), True)
    claims = games["awards26-supplied"]
    retries = [games["upgrade"][1], claims[0], claims[3]]
    planned = dict(posts=sum(bool(s.post) for s in steps), refusals=sum(len(s.denials) for s in steps),
                   barriers=len(blocked), malformed=len(bad), races=len(retries), lostReplies=len(retries),
                   conflicts=1, rollback=1)
    summary = dict(referenceOnly=binary is None, revision=PIN, campaigns=list(games), planned=planned,
                   playerReachable=[FIRST, SECOND], limitBytes=LIMIT,
                   synthetic="Other starts supply legacy saves, levels, patrol histories or completed objectives.",
                   limits="Fixed clocks and draws. No arena, bets in the casino, browser or physical disk faults.",
                   reference_sha256=sha256(canonical(plans).encode()).hexdigest(),
                   saves_sha256=sha256(b"".join(saves)).hexdigest(),
                   corrupt_sha256=sha256(b"".join(bad.values())).hexdigest())
    if binary is not None:
        characters(binary, assets, games)
        for key, group in games.items():
            if key in (FIRST, SECOND):
                continue
            with fixture(group[0].initial) as save:
                try:
                    replay(binary, assets, save, group)
                except AssertionError as exc:
                    raise AssertionError(f"quest campaign {key}") from exc
        for step in retries:
            for lost in (False, True):
                delivery(binary, assets, step, lost)
        interrupted(binary, assets, claims[3])
        for raw, at, path, form, status, code in blocked:
            with fixture(raw) as save, resume(binary, assets, save, at) as port:
                reject(port, save, path, form, status, code)
        with fixture(claims[3].raw) as save:
            refused_start(binary, assets, save, claims[3].event["at"]-1, "CLOCK_RANGE")
        for label, raw in bad.items():
            with fixture(raw) as save:
                try:
                    refused_start(binary, assets, save, claims[5].event["at"], "INVALID_SAVE")
                except (AssertionError, subprocess.TimeoutExpired) as exc:
                    raise AssertionError(f"malformed quest record {label}") from exc
        summary["passed"] = [*games, "delivery", "conflict", "barriers", "rollback", "malformed"]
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
