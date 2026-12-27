"""Private fixed-clock HTTP campaigns. Run with python3 -B talents_restart.py BINARY ASSETS.

The veteran's levels and gear are fixtures. The Ranged level gained after
investing, named characters, purchases and resets go through the game.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from threading import Barrier

from arrival_restart import (CREATE, FIRST, ROOT, SECOND, Page, api, attributes, directory,
                             scoped, sibling, unread, untouched, view)
from build_restart import journal, player
from compare import canonical, check, encode, instance, request
from gear_compare import encode as campaign
from gear_restart import EQUIP, FIGHT, dressed
from hunt_compare import compare_bytes
from hunt_restart import patch
from lifecycle import HERO, MAX_REV, NOW, error, fixture, ok, preserved, refused_start, reject
from pack_restart import storage
from styles_restart import CLAIM, starter, threshold_saves
from upgrade import resume


BUY, RESET, GUIDE = "/play/talent", "/play/respec", "/play/tutorial"
TREES = ("/talents/melee", "/talents/ranged", "/talents/magic", "/talents/survival")
# Original getAllTalentNodes order. A passive shows its preview even after purchase.
STARTERS = {
    0: ("Power Strike", ""), 1: ("Rending Slash", ""),
    2: ("Iron Skin", "+5% defence"), 3: ("Endurance Training", "+10% stamina pool"),
    18: ("Aimed Shot", ""), 19: ("Barbed Arrow", ""),
    20: ("Quick Draw", "+5% crit chance"), 21: ("Keen Eye", "+10% accuracy"),
    36: ("Fire Bolt", ""), 37: ("Enfeeble", ""), 38: ("Minor Heal", ""),
    39: ("Arcane Focus", "+10% mana pool"),
    54: ("Improved Defend", "Defend reduces 45% instead of 35%"),
    55: ("First Aid", "+10% potion effectiveness"), 56: ("Toughness", "+5% max HP"),
}


def starters_for_tree(tree):
    return [i for i in STARTERS if i//18 == tree]


def book(*nodes):
    masks = [0] * 4
    for node in nodes:
        tree, offset = divmod(node, 18)
        masks[tree] |= 1 << offset
    return ("PR15 " + " ".join(map(str, masks)) + " ").encode("ascii")


def revised(raw, rev, turns=None):
    head, base = player(raw)
    fields = {0: rev}
    if turns is not None:
        fields[1] = turns
    return head + patch(base, fields)


def balance(page, earned, used):
    expected = (f"<span>{earned-used} available</span><span>{used} used</span>"
                f"<span>{earned} earned</span>")
    check(expected, expected in page.html, True)


def controls(page, path):
    return [[(a["name"], a["value"]) for a in fields]
            for action, fields in page.forms if action == path]


def learned(page, node, prefix="", receipt=False):
    name, passive = STARTERS[node]
    balance(page, 5, 5)
    check("current tree", f'href="{prefix}{TREES[node//18]}" aria-current="page"' in page.html, True)
    marker = f'id="talent-{node}" data-state="Learned"'
    check(name, page.html.count(marker), 1)
    card = page.html.split(marker, 1)[1].split("</article>", 1)[0]
    check(name, f"<h3>{name}</h3>" in card, True)
    label = "Passive preview · " + passive if passive else "Action unlocked · " + name
    check(label, label in card, True)
    check("no remaining budget", controls(page, prefix + BUY), [])
    if receipt:
        check(name, f"Learned {name} · Spent 5 points · No turns spent" in page.html, True)


def refunded(page, points=5, earned=5, prefix=""):
    balance(page, earned, 0)
    check("reset receipt", f"Talents reset · {points} points refunded · Spent 50,000 turns" in page.html, True)
    check("default tree", f'href="{prefix}{TREES[0]}" aria-current="page"' in page.html, True)
    check("actions removed", "Action unlocked" in page.html, False)
    check("no further reset", controls(page, prefix + RESET), [])


def starters(binary, assets):
    # A PR1 purchase while knocked out upgrades only the underlying PR2.
    fallen = dict(HERO, hp=0, recovery=125, turns=86400)
    for node in STARTERS:
        tree = node // 18
        path = TREES[tree]
        with fixture(encode(7, fallen)) as save:
            with resume(binary, assets, save, NOW) as port:
                with preserved(save):
                    page = Page(ok(request(port, path)))
                    balance(page, 5, 0)
                    choices = controls(page, BUY)
                    check(path, choices, [[("rev", "7"), ("terms", "0-0-0"), ("node", str(i))]
                                          for i in starters_for_tree(tree)])
                    check("no reset", controls(page, RESET), [])
                    for label in ("site rooms</a> and ambushes", "bonuses are inactive"):
                        check(label, label in page.html, True)
                form = next(row for row in choices if row[-1][1] == str(node))
                learned(Page(ok(request(port, BUY, form))), node, receipt=True)
                compare_bytes(save.read_bytes(), book(node) + encode(8, fallen, epoch=NOW))
            with preserved(save), resume(binary, assets, save, NOW+1, (BUY, form)) as port:
                learned(Page(ok(request(port, path))), node)
                reject(port, save, BUY, dict(rev=8, node=node), 400, "ALREADY_ALLOCATED")
                reject(port, save, BUY, dict(rev=8, node=0 if tree else 18), 400, "INSUFFICIENT_POINTS")


def refusals(binary, assets):
    with fixture(ROOT) as save, preserved(save), resume(binary, assets, save, NOW) as port:
        for bad in (dict(rev=1), dict(node=0), dict(rev=1, node="00"), dict(rev=1, node=-1),
                    dict(rev=1, node=2**32), [("rev", 1), ("node", 1), ("node", 2)]):
            error(request(port, BUY, bad), 400, "INVALID_FORM")
        error(request(port, RESET, dict(rev=1, node=0)), 400, "INVALID_FORM")
        error(request(port, RESET, dict(rev=1)), 400, "NOTHING_TO_RESPEC")
        error(request(port, BUY, dict(rev=0, node=68)), 409, "STALE_FORM")
        error(request(port, BUY, dict(rev=1, node=68)), 404, "NODE_NOT_FOUND")
        error(request(port, BUY, dict(rev=1, node=4)), 400, "INSUFFICIENT_POINTS")
    # Simulate a replacement after load. Neither a free purchase nor a
    # prepared debit may overwrite a different campaign at the same revision.
    for path, head, form in [(BUY, b"", dict(rev=1, node=0)), (RESET, book(0), dict(rev=1))]:
        raw = head + patch(ROOT, {1: 50000})
        with fixture(raw) as save, instance(binary, assets, save.parent, NOW) as (port, proc):
            save.write_bytes(head + patch(ROOT, {1: 50001}))
            with preserved(save):
                error(request(port, path, form), 409, "SAVE_CONFLICT")
                check("conflicted owner stopped", proc.wait(timeout=3), 1)


def race(port, attempts):
    gate = Barrier(2, timeout=5)

    def submit(pair):
        gate.wait()
        return request(port, *pair)

    with ThreadPoolExecutor(2) as clients:
        replies = list(clients.map(submit, attempts))
    statuses = [r[0] for r in replies]
    check("one commit", sorted(statuses), [200, 409])
    winner = statuses.index(200)
    error(replies[1-winner], 409, "STALE_FORM")
    return winner, Page(ok(replies[winner]))


def races(binary, assets):
    # Mining level 100 with zero skill points in its own legacy counter.
    raw = patch(ROOT, {1: 86400, 2: 37, 30: 1000000})
    buys = [(BUY, dict(rev=1, node=i)) for i in (0, 36)]
    reset = (RESET, dict(rev=2))
    for other in (reset, (BUY, dict(rev=2, node=18))):
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                winner, page = race(port, buys)
                node = buys[winner][1]["node"]
                balance(page, 104, 5)
                compare_bytes(save.read_bytes(), book(node) + revised(raw, 2))
            with resume(binary, assets, save, NOW+1500, buys[winner]) as port:
                attempts = [reset, other]
                choice, page = race(port, attempts)
                if attempts[choice][0] == BUY:
                    balance(page, 104, 10)
                    expected = book(node, 18) + revised(raw, 3)
                    used = 10
                else:
                    refunded(page, earned=104)
                    expected = patch(raw, {0: 3, 1: 14800, 3: NOW+1500})
                    used = 0
                compare_bytes(save.read_bytes(), expected)
            with preserved(save), resume(binary, assets, save, NOW+1500, reset) as port:
                reject(port, save, *other, 409, "STALE_FORM")
                balance(Page(ok(request(port, "/talents"))), 104, used)


def bank(binary, assets):
    # The first whole second supplies the missing turn. The unspent
    # hundredths and every other pool's clock survive even an exact debit.
    raw = patch(ROOT, {1: 49999, 2: 97})
    buy = (BUY, dict(rev=1, node=0))
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            unread(port, *buy, save)
            compare_bytes(save.read_bytes(), book(0) + revised(raw, 2))
        with preserved(save), resume(binary, assets, save, NOW+999, buy) as port:
            page = Page(ok(request(port, "/talents")))
            learned(page, 0)
            check("short", "49,999 turns. You need 1 more turn." in page.html, True)
            check("no consent", controls(page, RESET), [])
            reject(port, save, RESET, dict(rev=2), 400, "INSUFFICIENT_TURNS")
        with resume(binary, assets, save, NOW+1000) as port:
            page = Page(ok(request(port, "/talents")))
            check("consent", "Confirm reset · 50,000 turns" in page.html, True)
            forms = controls(page, RESET)
            check("reset controls", forms, [[("rev", "2"), ("terms", "0-0-0")]])
            unread(port, RESET, forms[0], save)
            compare_bytes(save.read_bytes(), patch(raw, {0: 3, 1: 0, 3: NOW+1000}))
        with preserved(save), resume(binary, assets, save, NOW+1000, (RESET, forms[0])) as port:
            balance(Page(ok(request(port, "/talents"))), 5, 0)
            reject(port, save, RESET, dict(rev=3), 400, "NOTHING_TO_RESPEC")
            check("debit once", json.loads(ok(request(port, "/api/v1/turns")))["currentTurns"], 0)

    # A Champion gains 110 hundredths per tick. Buying after the first
    # tick must leave that tick available for the eventual debit.
    raw = patch(ROOT, {1: 49998, 2: 95, 4: NOW+5000})
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW+1000) as port:
            ok(request(port, *buy))
            compare_bytes(save.read_bytes(), book(0) + revised(raw, 2))
        with resume(binary, assets, save, NOW+2500) as port:
            refunded(Page(ok(request(port, RESET, dict(rev=2)))))
            compare_bytes(save.read_bytes(), patch(raw, {0: 3, 1: 1, 2: 15, 3: NOW+2500}))


def progression(binary, assets):
    # Three gathering skills and Melee at 100, Ranged at 7, Magic at 1.
    # The PR13 fixture has 19 unspent attributes and an equipped bow.
    before, fought, _ = threshold_saves(10, 1, 8, 90, False)
    earned = 5 + 4*99 + 6
    nodes, used, rev = [], 0, 37
    with fixture(before) as save:
        with resume(binary, assets, save, NOW) as port:
            balance(Page(ok(request(port, "/talents"))), earned, 0)
            reject(port, save, BUY, dict(rev=rev, node=22), 400, "PREREQUISITE_NOT_MET")
            for node, cost in [(18, 5), (0, 5), (4, 10), (8, 20), (12, 35), (16, 50),
                               (36, 5), (56, 5), (57, 10), (54, 5), (59, 10), (60, 20)]:
                page = Page(ok(request(port, BUY, dict(rev=rev, node=node))))
                nodes.append(node)
                used += cost
                rev += 1
                balance(page, earned, used)
                check("learned", f'id="talent-{node}" data-state="Learned"' in page.html, True)
                compare_bytes(save.read_bytes(), book(*nodes) + revised(before, rev))
                if node == 18:
                    check("level gate", "Requires Ranged level 15 · Current 7" in page.html, True)
                    reject(port, save, BUY, dict(rev=rev, node=22), 400, "SKILL_GATE_NOT_MET")
                if node == 54:
                    check("join", 'Requires <a href="#talent-59">Resourceful</a>' in page.html, True)
                    reject(port, save, BUY, dict(rev=rev, node=60), 400, "PREREQUISITE_NOT_MET")
            check("joined action", "Action unlocked · Fortify" in page.html, True)
        with resume(binary, assets, save, NOW) as port:
            log = journal(ok(request(port, FIGHT, dict(rev=rev, mob=1))))
            check("unchanged rotation", "Light Attack · 21 damage" in log, True)
            rev += 1
            compare_bytes(save.read_bytes(), book(*nodes) + revised(fought, rev))
            ranged = Page(ok(request(port, TREES[1])))
            balance(ranged, earned+1, used)
            check("level gained", "Requires Ranged level 15 · Current 8" in ranged.html, True)
        with resume(binary, assets, save, NOW) as port:
            balance(Page(ok(request(port, TREES[3]))), earned+1, used)
            refunded(Page(ok(request(port, RESET, dict(rev=rev)))), used, earned+1)
            compare_bytes(save.read_bytes(), revised(fought, rev+1, 13950))
        with preserved(save), resume(binary, assets, save, NOW) as port:
            check("retained encounter", journal(ok(request(port, "/encounter"))), log)
            for path in TREES:
                page = Page(ok(request(port, path)))
                balance(page, earned+1, 0)
                check("cleared tree", 'data-state="Learned"' in page.html, False)


def limits(binary, assets):
    state = dressed()
    state["journey"]["gear"][0] += 24
    state["rev"] = MAX_REV-1
    raw = campaign(state)
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            storage(port, save, 25)
            page = Page(ok(request(port, BUY, dict(rev=MAX_REV-1, node=0))))
            balance(page, 104, 5)
            compare_bytes(save.read_bytes(), book(0) + revised(raw, MAX_REV))
        with preserved(save), resume(binary, assets, save, NOW) as port:
            page = Page(ok(request(port, "/talents")))
            check("limit", "limit for changes" in page.html, True)
            for path, form in [(BUY, dict(rev=MAX_REV, node=1)), (RESET, dict(rev=MAX_REV))]:
                check("disabled", controls(page, path), [])
                error(request(port, path, form), 409, "REVISION_LIMIT")


def prepare(port, save, name):
    with untouched(save, name):
        scoped(request(port, CREATE, dict(name=name)), name, 1)
        view(port, name, 1, "/play/allocate", attribute=1, points=5)
        attributes(port, name, 5)
        view(port, name, 2, GUIDE, step=1)
        view(port, name, 3, CLAIM, style=2)
        view(port, name, 4, GUIDE, step=2)
        view(port, name, 5, EQUIP, item=starter(2, serial=2)[0])
        home = view(port, name, 6, GUIDE, step=3)
        check("study link", f"/c/{name}/talents" in home.links, True)
    raw = sibling(save, name).read_bytes()
    check("old named campaign", raw.startswith(f"PR14 {name} {NOW} 3 ".encode()), True)
    return raw


def named(binary, assets):
    first, second = f"/c/{FIRST}", f"/c/{SECOND}"
    with fixture(ROOT) as save, preserved(save):
        a, b = sibling(save, FIRST), sibling(save, SECOND)
        with resume(binary, assets, save, NOW) as port:
            left = prepare(port, save, FIRST)
            right = prepare(port, save, SECOND)
        with resume(binary, assets, save, NOW) as port:
            with untouched(save):
                directory(port, [FIRST, SECOND])
                page = view(port, FIRST, 7, TREES[2])
                balance(page, 5, 0)
                check("no continue", page.values(first + GUIDE, "step"), ["14"])
                error(request(port, first + GUIDE, dict(player=FIRST, rev=7, step=4)), 400, "INVALID_STEP")
                copied = controls(page, first + BUY)[0]
                check("scoped purchase", copied, [("player", FIRST), ("rev", "7"), ("terms", "0-0-0"), ("node", "36")])
                error(request(port, second + BUY, copied), 400, "WRONG_CHARACTER")
                error(request(port, first + BUY, copied[1:]), 400, "WRONG_CHARACTER")
                error(request(port, BUY, copied), 400, "INVALID_FORM")
            with untouched(save, FIRST):
                page = scoped(request(port, first + BUY, copied), FIRST, 8)
                learned(page, 36, first, receipt=True)
                check("continue", page.values(first + GUIDE, "step"), ["4", "14"])
                compare_bytes(a.read_bytes(), book(36) + revised(left, 8))
            with untouched(save, SECOND):
                learned(view(port, SECOND, 7, BUY, node=2), 2, second, receipt=True)
                compare_bytes(b.read_bytes(), book(2) + revised(right, 8))
            with untouched(save):
                consent = controls(page, first + RESET)
                check("scoped reset", consent, [[("player", FIRST), ("rev", "8"), ("terms", "0-0-0")]])
                error(request(port, second + RESET, consent[0]), 400, "WRONG_CHARACTER")
                error(request(port, first + BUY, copied), 409, "STALE_FORM")
        with resume(binary, assets, save, NOW) as port:
            with untouched(save, FIRST):
                page = view(port, FIRST, 8, TREES[2])
                learned(page, 36, first)
                step = controls(page, first + GUIDE)[0]
                check("continue after restart", step[-1], ("step", "4"))
                home = scoped(request(port, first + GUIDE, step), FIRST, 9)
                check("preview", "Save a combat template</h2>" in home.html, True)
                preview = patch(left, {2: 4})
                compare_bytes(a.read_bytes(), book(36) + revised(preview, 9))
            with untouched(save, SECOND):
                view(port, SECOND, 8, GUIDE, step=14)
                skipped = book(2) + revised(patch(right, {2: 14}), 9)
                compare_bytes(b.read_bytes(), skipped)
            with untouched(save):
                error(request(port, first + RESET, consent[0]), 409, "STALE_FORM")
                error(request(port, first + GUIDE, dict(player=FIRST, rev=9, step=5)), 400, "INVALID_STEP")
            with untouched(save, FIRST):
                page = view(port, FIRST, 9, "/talents")
                [form] = controls(page, first + RESET)
                after = scoped(request(port, first + RESET, form), FIRST, 10)
                refunded(after, prefix=first)
                check("still in preview", after.values(first + GUIDE, "step"), ["14"])
                compare_bytes(a.read_bytes(), book() + revised(preview, 10, 14800))
        with resume(binary, assets, save, NOW) as port:
            with untouched(save):
                page = view(port, FIRST, 10, TREES[2])
                balance(page, 5, 0)
                check("empty preview", "Save a combat template</h2>" in page.html, True)
                check("lost unlock", "Action unlocked" in page.html, False)
                check("free cap debit", api(port, FIRST, "turns")["currentTurns"], 14800)
                attributes(port, FIRST, 5)
                learned(view(port, SECOND, 9, "/talents"), 2, second)
                compare_bytes(b.read_bytes(), skipped)
                directory(port, [FIRST, SECOND])
            with untouched(save, FIRST):
                page = view(port, FIRST, 10, GUIDE, step=14)
                check("skipped", page.values(first + GUIDE, "step"), [])
                compare_bytes(a.read_bytes(), revised(patch(left, {2: 14}), 11, 14800))
        # Each bad sibling has its own matching name and a real PR14 body.
        variants = {"NoPrefix": preview, "EmptyMask": book() + left,
                    "OverSpent": book(0, 36) + left, "TooFar": book(36) + patch(left, {2: 5})}
        for name, raw in variants.items():
            sibling(save, name).write_bytes(raw.replace(FIRST.encode(), name.encode(), 1))
        with untouched(save), resume(binary, assets, save, NOW) as port:
            for name in variants:
                error(request(port, f"/c/{name}/talents"), 503, "CHARACTER_UNAVAILABLE")
                error(request(port, f"/c/{name}"+BUY, dict(player=name, rev=7, node=0)),
                      503, "CHARACTER_UNAVAILABLE")
            balance(view(port, FIRST, 11, "/talents"), 5, 0)
            learned(view(port, SECOND, 9, "/talents"), 2, second)
        return len(variants)


def corruptions():
    valid = book(0) + ROOT
    yield "empty prefix", book() + ROOT
    yield "duplicate prefix", book(0) + valid
    yield "short prefix", b"PR15 1 0 0 " + ROOT
    yield "extra field", book(0) + b"0 " + ROOT
    yield "leading zero", b"PR15 01 0 0 0 " + ROOT
    yield "double space", b"PR15  1 0 0 0 " + ROOT
    yield "signed", b"PR15 +1 0 0 0 " + ROOT
    yield "overflow", b"PR15 4294967297 0 0 0 " + ROOT
    yield "missing LF", valid[:-1]
    for tree, width in enumerate((18, 18, 18, 14)):
        yield TREES[tree], patch(book() + ROOT, {tree: 1 << width})
    yield "overspend", book(0, 18) + ROOT
    # Each remaining invalid book is affordable. Cleave has its gate,
    # Scatter Shot has its parent, and Fortify needs both branches.
    high, _, _ = threshold_saves(10, 1, 8, 90, False)
    yield "absent parent", book(4) + high
    yield "low ranged", book(18, 22) + high
    yield "missing melee", book(0, 4) + patch(ROOT, {30: 1000000})
    yield "missing Taunt", book(54, 59, 60) + high
    yield "missing Resourceful", book(56, 57, 60) + high


def run(binary, assets):
    checks = (starters, refusals, races, bank, progression, limits)
    for case in checks:
        case(binary, assets)
    rejected = named(binary, assets)
    for label, raw in corruptions():
        with fixture(raw) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(f"PR15 {label}: {exc}") from exc
        rejected += 1
    return dict(starters=len(STARTERS), corruptions=rejected,
                passed=[case.__name__ for case in checks] + ["named", "tutorial", "corruptions"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: talents_restart.py BINARY ASSETS")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
