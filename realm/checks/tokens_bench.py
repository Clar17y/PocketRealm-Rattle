"""Time a quest wallet, Forge Luck purchase and upgrade in private Linux games.

The same second-day wallet, equipment and draw cursor are supplied to each
miner. No quest progress or creation is timed. Projection is entirely offline.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

import arrival_restart as named
from build_restart import player
from compare import check, instance, request, unchanged
from forge_bench import BONUS, OTHER, RESULT, SELECT, TARGET
from forge_restart import UP, audit, newcomer
from hunt_bench import timed
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
from outfit_restart import rack, tracked
from quest_restart import ROW, inspect_board
from quests_bench import record
from smith_bench import BUCKLER, HELM, offer, once
from smith_restart import item
from talents_restart import revised
from token_restart import BUY, SHOP, envelope, inspect_shop


MODES = {"board": "Quest board", "shop": "Token shop", "buy": "Buy Forge Luck",
         "forge": "Open Forge", "quote": "Review boosted upgrade",
         "upgrade": "Use Forge Luck", "reload": "Reload token shop"}
FIRST = "first_board_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First quest board response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
AT = NOW + 86_400_000
REV = 1016
SPARE = tracked(3, 55)


def wallet(uses):
    # token-plans.mjs, Rowan_01, event 1. After rollover 14 compacted
    # tokens plus three collected rewards fund the only affordable scroll.
    rows = [(5, 6, 1, 8, 8, 5, 0, AT, AT, AT), (6, 3, 1, 2, 2, 4, 0, AT, AT, AT),
            (7, 2, 1, 200, 200, 5, 0, AT, AT, 0), (4, 12, 1, 75, 75, 15, 0, NOW, NOW, NOW)]
    board = dict(next=8, seed=3619364002, tokens=38, past=14, started=NOW, updated=AT,
                 day=1700006400000, week=1699833600000, rerolled=0, bonus=0, bonus_at=0,
                 rows=[dict(zip(ROW, row, strict=True)) for row in rows])
    bought = int(uses > 0)
    offers = dict.fromkeys(("1", "3", "4"), "INSUFFICIENT_TOKENS")
    if not bought:
        offers["3"] = None
    return dict(board=board, actions=8, prefixed=0, balance=3 if bought else 38,
                spent=35*bought, week=board["week"]*bought, offers=offers,
                counts=[0, 0, bought, bought, 0, 0, uses, 0])


@dataclass(frozen=True)
class Cycle:
    name: str
    start: bytes
    paid: bytes
    final: bytes

    @property
    def base(self):
        return "/c/" + self.name

    @property
    def buy(self):
        return (("player", self.name), ("rev", str(REV)), ("item", "3"))

    @property
    def upgrade(self):
        return (("player", self.name), ("rev", str(REV+1)), ("item", str(HELM)), ("sacrifice", str(BUCKLER)))

    def visits(self):
        return (
            ("board", "/quests", None, self.start),
            ("shop", SHOP, None, self.start),
            ("buy", BUY, self.buy, self.paid),
            ("forge", "/forge", None, self.paid),
            ("quote", SELECT, None, self.paid),
            ("upgrade", UP, self.upgrade, self.final),
            ("reload", SHOP, None, self.final),
        )

    def retries(self):
        return ((BUY, self.buy), (UP, self.upgrade))


def checkpoints():
    # Pinned forge-reference.mjs apply, recipe 74 vs kind 136. The supplied
    # first draw is 0.9595... (destruction without the purchased multiplier).
    helm = dict(seed=483019191, next=2129828778, kind=55, rarity=1, maximum=80, code=65335)
    order = dict(wire=[0, 55, 1, 65335, 0, 1, 1, 1, 200, 0, 1702883732],
                 cost=100, draws=3, status=1, code=249911, next=4092090893, consumed=1)
    before, after = list(newcomer(dict(helm=helm, named=order)))[-2:]

    # Supply a second, worn helm to detect changes to the wrong copy.
    def supply(step, rows, edits):
        header, base = player(step.raw)
        original = rack(3, rows)
        check("original equipment", header.endswith(original), True)
        return header.removesuffix(original) + rack(4, [*rows, item(3, helm, True)]) + patch(base, {3: AT, **edits})

    loose = (*named.BUCKLER[:3], 0)
    start = supply(before, [loose, item(2, helm)], {0: REV, 20: order["wire"][-1]})
    paid = revised(start, REV+1)
    final = supply(after, [item(2, helm)], {0: REV+2})
    audit([replace(before, raw=paid), replace(after, raw=final, body=dict(after.body, rev=REV+1))])
    return (envelope(wallet(0), start), envelope(wallet(3), paid),
            envelope(wallet(3-order["consumed"]), final))


def schedule():
    saves = checkpoints()
    history, visits = sha256(named.ROOT), sha256()
    cycles = []
    for i in range(1, CYCLES+1):
        name = f"Miner_{i:02d}"
        plan = Cycle(name, *(raw.replace(named.FIRST.encode(), name.encode(), 1) for raw in saves))
        cycles.append(plan)
        for raw in (plan.start, plan.paid, plan.final):
            check("private character", raw.count(f"PR14 {name} ".encode()), 1)
            check("save size", len(raw) <= LIMIT, True)
            history.update(raw)
        requests = list(plan.visits())
        check("request order", [r[0] for r in requests], list(MODES))
        if i == 1:
            requests.insert(0, ("cold", "/quests", None, plan.start))
        if i == CYCLES:
            requests.append(("restart", SHOP, None, plan.final))
            requests.extend(("stale", path, form, plan.final) for path, form in plan.retries())
        for mode, path, form, raw in requests:
            record(visits, mode, plan.base + path, form, raw)
    counts = dict(characters=CYCLES, purchases=CYCLES, tokens_spent=35*CYCLES, upgrades=CYCLES,
                  sacrifices=CYCLES, charges_used=CYCLES, turns_spent=100*CYCLES, draws=3*CYCLES,
                  restarts=1, stale=2)
    return named.ROOT, cycles, dict(counts=counts, clock=AT, final_rev=REV+2, final_tokens=3,
                                    final_luck=2, final_turns=64496, final_seed=4092090893,
                                    final_item=HELM, final_code=249911,
                                    save_sha256=sha256(cycles[-1].final).hexdigest(),
                                    saves_sha256=history.hexdigest(), visits_sha256=visits.hexdigest())


def forge(page, plan, mode):
    made = mode == "upgrade"
    base = plan.base
    once(page.html, "<h1>Forge</h1>", f'Millbrook · {"64,496" if made else "64,596"} turns available',
         f'href="{base}{SHOP}">Token shop</a> · Forge Luck · {2 if made else 3} left · Forge Protection · 0 left',
         '<h2 id="targets">Choose equipment</h2>')
    review, choices = page.html.split('<h2 id="targets">Choose equipment</h2>')
    cards = re.findall(r'<article class="piece">(.*?)</article>', choices, re.S)
    check("Forge choices", len(cards), 2 if made else 3)
    once(cards[-1], f"<h3>Common Copper Helm #{SPARE}</h3>", "<p>Equipped</p>",
         "Durability <b>80.00 / 80</b>", f'href="{base}/equipment#gear-{SPARE}">Remove in Equipment')
    once(cards[-2], f"<h3>{RESULT if made else TARGET}</h3>", "<p>Backpack</p>",
         "Durability <b>80.00 / 80</b>", BONUS if made else '<span class="rolls">Crafted</span>',
         'href="#upgrade">Selected' if mode == "quote" else f'href="{base}{SELECT}">Choose #{HELM}')
    if made:
        check("sacrifice gone", str(BUCKLER) in choices, False)
    else:
        once(cards[0], f"<h3>{OTHER}</h3>", "<p>Backpack</p>", "Durability <b>40.00 / 40</b>")
    check("Forge controls", [path for path, _ in page.forms], [base + UP] if mode == "quote" else [])
    if mode == "quote":
        risk = ("100.0% success · 0.0% chance the target is destroyed."
                " Forge Luck doubles the chance up to 100% and uses one charge on every attempt.")
        once(review, f"<h3>{TARGET}</h3>", f"<h3>{OTHER}</h3>", "<b>100 turns</b>",
             "Advance to <b>Uncommon</b>", f'<p class="wear-alert">{risk}</p>',
             f"Target · <b>{TARGET}</b><br>Permanent sacrifice · <b>{OTHER}</b>",
             risk + " The sacrifice is always consumed. This cannot be undone.",
             f"<button>Start upgrade · 100 turns<br>Target #{HELM} · Sacrifice #{BUCKLER}</button>")
        offer(page, base + UP, plan.upgrade)
        check("hidden sacrifice", page.forms[0][1][-1].get("type"), "hidden")


def verify(response, plan, mode):
    rev = REV if mode in ("board", "shop") else REV+2 if mode in ("upgrade", "reload") else REV+1
    uses = (0, 3, 2)[rev-REV]
    base = plan.base
    if mode == "board":
        html = inspect_board(response, plan.name, rev, wallet(0)["board"])
        once(html, "Quest board</h1>", f'href="{base}{SHOP}">Token shop')
    elif mode in ("shop", "buy", "reload"):
        html = inspect_shop(response, plan.name, rev, wallet(uses))
        once(html, "Token shop</h1>", f'href="{base}/forge">Forge ›', "<b>35 tokens</b>")
        if mode == "shop":
            once(html, "Review purchase · 35 tokens · Forge Luck Scroll",
                 "You will have <b>3 tokens left</b>", "<button>Confirm Forge Luck Scroll · 35 tokens</button>")
            offer(named.Page(html), base + BUY, plan.buy)
        else:
            once(html, f"Active · {uses} charges left</strong>")
    else:
        page = named.scoped(response, plan.name, rev)
        forge(page, plan, mode)
        html = page.html
    if mode in ("board", "shop", "buy", "reload"):
        once(html, f'<b>Quest tokens · {3 if uses else 38} available</b>',
             f'<p>38 earned · {35 if uses else 0} spent in total</p>')
    check("complete page", html.endswith("</body></html>"), True)
    check("revision", re.findall(r"<span>Save (\d+)</span>", html), [str(rev)])
    turns = 64496 if rev == REV+2 else 64596
    once(html, f"Turns · Free</small><strong>{turns:,} <span>/ 64,800</span>")
    receipt = ""
    if mode == "buy":
        receipt = ("Purchased Forge Luck Scroll · Spent 35 tokens · 3 tokens left"
                   f' · 3 charges active · <a href="{base}/forge">Choose an upgrade</a>')
    elif mode == "upgrade":
        receipt = ("<strong>Upgrade succeeded</strong> · Spent 100 turns · 64,496 remaining\n"
                   f"<br>Target · {TARGET}<br>Sacrifice consumed · {OTHER}<br>Used one charge of Forge Luck"
                   f'<br>Result · <a href="{base}/equipment#gear-{HELM}">{RESULT}</a>'
                   f' · <a href="{base}{SELECT}">Choose again</a>{BONUS}')
    check("receipt count", html.count('role="status"'), int(bool(receipt)))
    check("consumption mask", (html.count("Used one charge of Forge Luck"), html.count("Used Forge Protection")),
          (int(mode == "upgrade"), 0))
    if receipt:
        once(html, f'<div class="notice" role="status">Saved · {receipt}</div>')


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save:
        expected = {save: root}
        for plan in cycles:
            target = named.sibling(save, plan.name)
            target.write_bytes(plan.start)
            expected[target] = plan.start
        previous = {path: path.stat() for path in expected}
        visits, responses = sha256(), sha256()

        def observe(response, mode, url, form, checkpoint, changed=None):
            record(visits, mode, url, form, checkpoint)
            responses.update(response[1])
            check("campaign files", set(save.parent.glob("*.save")), set(expected))
            for path, raw in expected.items():
                if path == changed:
                    current = path.stat()
                    check("save replaced", current.st_ino != previous[path].st_ino, True)
                    previous[path] = current
                else:
                    unchanged(path, previous[path])
                compare_bytes(path.read_bytes(), raw)

        before = perf_counter_ns()
        with instance(binary, assets, save.parent, AT) as (port, proc):
            ready = perf_counter_ns() - before
            first = cycles[0]
            board = first.base + "/quests"
            cold = request(port, board)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            observe(cold, "cold", board, None, first.start)
            verify(cold, first, "board")
            total, pages = opened, {}
            for i, plan in enumerate(cycles, 1):
                row = dict(cycle=i)
                target = named.sibling(save, plan.name)
                for mode, path, form, raw in plan.visits():
                    url = plan.base + path
                    response, duration = timed(port, url, form)
                    check("positive request time", duration > 0, True)
                    row[mode] = duration
                    total += duration
                    expected[target] = raw
                    observe(response, mode, url, form, raw, target if form else None)
                    verify(response, plan, mode)
                    if i == 1 and mode == "board":
                        check("cold replay", response == cold, True)
                    if mode == "reload":
                        last_reload = response
                    normalized = response[1].replace(plan.name.encode(), b"PLAYER")
                    check(mode + " response", normalized == pages.setdefault(mode, normalized), True)
                if i > WARMUPS:
                    samples.append(row)
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")

        last = cycles[-1]
        with instance(binary, assets, save.parent, AT) as (port, _):
            replay = request(port, last.base + SHOP)
            check("restart replay", replay == last_reload, True)
            observe(replay, "restart", last.base + SHOP, None, last.final)
            for path, form in last.retries():
                stale = request(port, last.base + path, form)
                error(stale, 409, "STALE_FORM")
                check("complete refusal", stale[1].endswith(b"</body></html>"), True)
                observe(stale, "stale", last.base + path, form, last.final)
        check("request history", visits.hexdigest(), result["visits_sha256"])
        return dict(process=number, ready_ns=ready, first_board_ns=opened, elapsed_ns=elapsed,
                    peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS + 1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: tokens_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
