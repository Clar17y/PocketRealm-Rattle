"""Time a full-backpack legendary claim and equip in private Linux games.

Each named save starts with supplied kills and a paid point award. The
projection runs offline. Cold discovery, restart and refusals are unsampled.
"""
from dataclasses import dataclass
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

import arrival_restart as named
from compare import check, instance, request, unchanged
from gear_restart import EQUIP, REMOVE
import gift_restart as gift
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
from outfit_restart import rack, tracked
from quests_bench import record
import reward_restart as reward
from smith_bench import once


MODES = dict(overview="Open achievements", detail="View Vermin's Bane", claim="Claim legendary gloves",
             inspect="Inspect full backpack", equip="Equip legendary gloves", reload="Reload equipment")
FIRST = "first_gifts_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First achievements response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
AT = NOW + 1001
ITEM = tracked(2, gift.KIND, 5)
TITLE = "Ratcatcher's Gloves"
CAPACITY, SLOT = 24, 7


def checkpoints():
    # Inputs consumed by reward.hunter from reward-plans.mjs. Only the
    # checkpoint after paying award 3 is supplied to the named campaign.
    owned = [0, 1, 2, 3, 52, 53, 54]
    earned = dict(owned=owned, fresh=[], balance=99)
    spent = dict(earned, balance=0, stats=[107, 0, 0, 0, 0, 0])
    views = dict(tracking=dict(owned=[], fresh=[], balance=99),
                 victory=dict(earned, fresh=owned), rested=earned,
                 two=dict(earned, claim=3, balance=101, unclaimed=2),
                 three=dict(earned, claim=2, balance=102),
                 vitality=dict(spent, spend=[0, 102]), later=spent)
    rewards = {2: [1, 0, 0], 3: [2, 0, 0]}
    paid = reward.hunter(dict(views=views, rewards=rewards, departure=129)).steps[3].after
    start = gift.full_bag(paid, CAPACITY)
    claim, equip, *_ = gift.lifecycle(start, dict(slot=SLOT), name=named.FIRST)
    check("gift actions", (claim.path, equip.path), (reward.CLAIM, EQUIP))
    check("pending award", (gift.AWARD in start.view["owned"], b"PR26 " in start.raw), (True, False))
    x = reward.fields(start.raw)
    check("supplied bag and balance", (x[254], x[23]), (CAPACITY, 106))
    issue = reward.header("PR26", [1, gift.AWARD, 2, start.rev+1, AT, 0, 0])
    for step, worn in ((claim, 0), (equip, 1)):
        state = step.after
        gift.audit(state.raw, AT)
        row = (ITEM, 20000, 200, worn)
        check("starter and gloves", state.raw.count(rack(3, [named.BUCKLER, row])), 1)
        check("original issue", state.raw.startswith(issue), True)
        check("only revision changes in base", reward.fields(state.raw), [step.before.rev+1, *x[1:]])
    return claim, equip


@dataclass(frozen=True)
class Visit:
    path: str
    form: dict | None
    raw: bytes


def cycle(name, claim, equip):
    def private(state):
        raw = state.raw.replace(named.FIRST.encode(), name.encode(), 1)
        check("named save", raw.count(f"PR14 {name} ".encode()), 1)
        check("bounded save", len(raw) <= LIMIT, True)
        return raw

    base = gift.scope(name)
    start, bag, worn = map(private, (claim.before, claim.after, equip.after))
    return dict(overview=Visit(base + reward.PAGE, None, start),
                detail=Visit(base + claim.page, None, start),
                claim=Visit(*reward.post(name, claim), bag),
                inspect=Visit(base + equip.page, None, bag),
                equip=Visit(*reward.post(name, equip), worn),
                reload=Visit(base + equip.page, None, worn))


def refusals(name, plan):
    final = plan["reload"].raw
    rev = reward.fields(final)[0]
    for mode in ("claim", "equip"):
        v = plan[mode]
        yield "stale", Visit(v.path, v.form, final), 409, "STALE_FORM"
    for mode, award, code in (("duplicate", gift.AWARD, "ALREADY_CLAIMED"), ("locked", 57, "NOT_UNLOCKED")):
        yield mode, Visit(*reward.form(name, rev, reward.CLAIM, achievement=award), final), 400, code


def schedule():
    claim, equip = checkpoints()
    saves, visits = sha256(named.ROOT), sha256()
    cycles = {}
    for i in range(1, CYCLES+1):
        name = f"Rowan_{i:02d}"
        plan = cycles[name] = cycle(name, claim, equip)
        check("request order", list(plan), list(MODES))
        if i == 1:
            start = plan["overview"]
            record(visits, "cold", start.path, None, start.raw)
        for mode, v in plan.items():
            if mode == "overview" or v.form:
                saves.update(v.raw)
            record(visits, mode, v.path, v.form, v.raw)
    final = plan["reload"]
    record(visits, "restart", final.path, None, final.raw)
    for mode, v, _, _ in refusals(name, plan):
        record(visits, mode, v.path, v.form, v.raw)
    x = reward.fields(final.raw)
    counts = dict(characters=CYCLES, claims=CYCLES, equips=CYCLES, restarts=1, stale=2,
                  duplicate=1, locked=1, requests=len(MODES)*CYCLES+6)
    return named.ROOT, cycles, dict(clock=AT, counts=counts, award=gift.AWARD, final_rev=x[0],
                                    final_turns=x[1], final_seed=x[20], final_points=x[23], final_item=ITEM,
                                    final_slot=SLOT, final_slots=CAPACITY, durability_hundredths=20000,
                                    save_sha256=sha256(final.raw).hexdigest(), saves_sha256=saves.hexdigest(),
                                    visits_sha256=visits.hexdigest())


def action(card, attempt, label):
    check("enabled controls", re.search(r"\b(disabled|formaction|formmethod|form=)", card), None)
    once(card, f"<button>{label}</button>")
    gift.offered(named.Page(card), attempt)


def achievements(page, mode, plan):
    pending = mode != "claim"
    once(page.html, "<h1>Achievements</h1>", "<b>7 / 155 unlocked</b>",
         f"<span>{1+int(pending)} unclaimed</span>")
    cards = [card for card in re.findall(r"<article\b[^>]*>(.*?)</article>", page.html, re.S)
             if "<h3>Vermin's Bane</h3>" in unescape(card)]
    check("vermin award", len(cards), 1)
    card = cards[0]
    status = "Unclaimed" if pending else "Claimed"
    once(unescape(card), "<strong>Unlocked</strong>", "<b>5,000 / 5,000</b>",
         f"Legendary gear · {TITLE}</b> · {status}")
    claim = plan["claim"]
    check("claim count", page.values(claim.path, "achievement").count(str(gift.AWARD)), int(pending))
    if pending:
        action(card, (claim.path, claim.form), "Claim gear")
    if mode == "overview":
        check("detail link", plan["detail"].path in named.Page(card).links, True)
    if mode == "detail":
        once(page.html, "Families</a> · All tiers")


def equipment(page, name, rev, worn, equip):
    used = CAPACITY + int(not worn)
    once(page.html, "<h1>Equipment</h1>", '<h2 id="backpack">Backpack</h2>',
         f"Attack combines Melee 1 + Strength 0 + gear {5 if worn else 0}.")
    check("slots", re.findall(r"(\d+) / (\d+) slots used", page.html), [(str(used), str(CAPACITY))])
    equipped, bag = page.html.split('<h2 id="backpack">Backpack</h2>')
    tag = f'<article class="piece" id="gear-{ITEM}">'
    once(page.html, tag)
    once(equipped if worn else bag, tag)
    card = page.html.split(tag)[1].split("</article>", 1)[0]
    once(unescape(card), f"<small>Gloves · Legendary</small><h3>{TITLE} #{ITEM}</h3>",
         "Durability <b>200.00 / 200</b>", "<span>+5 attack</span>", "<span>+3 dodge</span>")
    check("not stashed", "In stash" in card, False)
    attempt = reward.form(name, rev, REMOVE, slot=100+SLOT) if worn else (equip.path, equip.form)
    action(card, attempt, f'{"Remove" if worn else "Equip"} #{ITEM}')
    check("equip count", page.values(equip.path, "item").count(str(ITEM)), int(not worn))


def verify(response, name, mode, plan):
    rev = reward.fields(plan[mode].raw)[0]
    page = named.scoped(response, name, rev)
    html = page.html
    check("complete page", html.endswith("</body></html>"), True)
    check("revision", re.findall(r"<span>Save (\d+)</span>", html), [str(rev)])
    once(html, "Turns · Free</small><strong>64,800 <span>/ 64,800</span>")
    notices = re.findall(r'<div class="notice" role="status">.*?</div>', html, re.S)
    check("receipt count", len(notices), int(bool(plan[mode].form)))
    check("status count", html.count('role="status"'), len(notices))
    check("claim receipts", html.count("Reward claimed ·"), int(mode == "claim"))
    if mode in ("overview", "detail", "claim"):
        achievements(page, mode, plan)
        if mode == "claim":
            gift.receipt(notices[0], TITLE, ITEM)
            once(notices[0], f'href="{plan["inspect"].path}">View equipment</a>')
    else:
        equipment(page, name, rev, mode != "inspect", plan["equip"])
        if mode == "equip":
            once(unescape(notices[0]), f"Saved · Equipped Legendary {TITLE} #{ITEM}</div>")
    return html.replace(notices[0], "") if notices else html


def group(binary, assets, number, root, cycles, result):
    visits, responses = sha256(), sha256()
    samples, pages = [], {}
    with fixture(root) as save:
        expected = {save: root}
        for name, plan in cycles.items():
            target = named.sibling(save, name)
            expected[target] = plan["overview"].raw
            target.write_bytes(expected[target])
        previous = {p: p.stat() for p in expected}

        def observe(response, mode, v, changed=None):
            record(visits, mode, v.path, v.form, v.raw)
            responses.update(response[1])
            check("campaign files", set(save.parent.glob("*.save")), set(expected))
            if changed:
                expected[changed] = v.raw
            for path, raw in expected.items():
                if path == changed:
                    current = path.stat()
                    check("save replaced", current.st_ino != previous[path].st_ino, True)
                    previous[path] = current
                else:
                    unchanged(path, previous[path])
                compare_bytes(path.read_bytes(), raw)

        first, plan = next(iter(cycles.items()))
        start = plan["overview"]
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, AT) as (port, proc):
            ready = perf_counter_ns() - before
            cold = request(port, start.path)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            observe(cold, "cold", start)
            verify(cold, first, "overview", plan)
            total = opened
            for i, (name, plan) in enumerate(cycles.items(), 1):
                row = dict(cycle=i)
                for mode, v in plan.items():
                    response, duration = timed(port, v.path, v.form)
                    check("positive request time", duration > 0, True)
                    row[mode] = duration
                    total += duration
                    observe(response, mode, v, named.sibling(save, name) if v.form else None)
                    rendered = verify(response, name, mode, plan)
                    if i == 1 and mode == "overview":
                        check("cold replay", response == cold, True)
                    if mode == "equip":
                        equipped = rendered
                    if mode == "reload":
                        check("equipment replay", rendered == equipped, True)
                        last_reload = response
                    normalized = response[1].replace(name.encode(), b"PLAYER")
                    check(mode + " response", normalized == pages.setdefault(mode, normalized), True)
                if i > WARMUPS:
                    samples.append(row)
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")

        final = plan["reload"]
        with instance(binary, assets, save.parent, AT) as (port, _):
            replay = request(port, final.path)
            check("restart replay", replay == last_reload, True)
            observe(replay, "restart", final)
            for mode, v, status, code in refusals(name, plan):
                response = request(port, v.path, v.form)
                error(response, status, code)
                check("complete refusal", response[1].endswith(b"</body></html>"), True)
                check("no false receipt", b'role="status"' in response[1] or b"Reward claimed" in response[1], False)
                observe(response, mode, v)
        check("request history", visits.hexdigest(), result["visits_sha256"])
        return dict(process=number, ready_ns=ready, first_gifts_ns=opened, elapsed_ns=elapsed,
                    peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS+1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: gifts_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
