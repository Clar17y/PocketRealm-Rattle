"""Time one earned Copper Helm upgrade and equip per named Linux save.

Cold discovery, a second process reading the last save, and stale submissions
are unsampled. Projection and recording validation need neither Node nor a game.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns
from urllib.parse import urlencode

from arrival_restart import FIRST as MINER, ROOT, scoped, sibling
from build_restart import player
from compare import check, instance, request, unchanged
from forge_restart import UP, audit, newcomer
from gear_restart import EQUIP, REMOVE
from hunt_bench import timed
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, word
from journey_compare import LIMIT
from lifecycle import error, fixture
from outfit_restart import rack
from smith_bench import AT, BUCKLER, HELM, offer, once
from smith_restart import item


MODES = {"forge": "Open Forge", "quote": "Review Copper Helm upgrade",
         "upgrade": "Upgrade Copper Helm", "inspect": "Inspect equipment",
         "equip": "Equip upgraded helm", "reload": "Reload equipment"}
FIRST = "first_forge_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First Forge response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
SELECT = f"/forge/{HELM}"
TARGET = f"Common Copper Helm #{HELM}"
OTHER = f"Common Wayfinder Buckler #{BUCKLER}"
RESULT = f"Uncommon Copper Helm #{HELM}"
BONUS = '<span class="rolls">Forged · +1 health</span>'


@dataclass(frozen=True)
class Cycle:
    name: str
    start: bytes
    upgraded: bytes
    worn: bytes

    @property
    def base(self):
        return "/c/" + self.name

    @property
    def upgrade(self):
        return (("player", self.name), ("rev", "6"), ("item", str(HELM)), ("sacrifice", str(BUCKLER)))

    @property
    def equip(self):
        return (("player", self.name), ("rev", "7"), ("item", str(HELM)))

    def visits(self):
        return (
            ("forge", "/forge", None, self.start),
            ("quote", SELECT, None, self.start),
            ("upgrade", UP, self.upgrade, self.upgraded),
            ("inspect", "/equipment", None, self.upgraded),
            ("equip", EQUIP, self.equip, self.worn),
            ("reload", "/equipment", None, self.worn),
        )

    def retries(self):
        return ((UP, self.upgrade), (EQUIP, self.equip))


def schedule():
    # forge-plans.mjs named order. After mining and crafting, draw eight
    # succeeds, nine selects the third head stat (health), ten gives +1.
    helm = dict(seed=483019191, next=2129828778, kind=55, rarity=1, maximum=80, code=0xff37)
    check("craft draw", word(helm["seed"]), helm["next"])
    result = dict(wire=[0, 55, 1, 0xff37, 0, 1, 1, 1, 0, 0, helm["next"]],
                  cost=100, status=1, code=249911, draws=3, next=3364893915)
    steps = list(newcomer(dict(helm=helm, named=result)))
    audit(steps)
    start, upgraded = steps[-2].raw, steps[-1].raw
    # Only the wear bit and revision change. PR12 keeps the initial craft.
    head, base = player(upgraded)
    loose = rack(3, [item(2, helm)])
    check("surviving original", head.endswith(loose), True)
    worn = head.removesuffix(loose) + rack(3, [item(2, helm, True)]) + patch(base, {0: 8})
    token = f"PR14 {MINER} ".encode()
    history, visits = sha256(ROOT), sha256()
    cycles = []
    for i in range(1, CYCLES + 1):
        name = f"Miner_{i:02d}"
        saves = [raw.replace(token, f"PR14 {name} ".encode()) for raw in (start, upgraded, worn)]
        for raw in saves:
            check("named save", raw.count(f"PR14 {name} ".encode()), 1)
            check("save size", len(raw) <= LIMIT, True)
            history.update(raw)
        plan = Cycle(name, *saves)
        cycles.append(plan)
        requests = list(plan.visits())
        check("request order", [r[0] for r in requests], list(MODES))
        if i == 1:
            requests.insert(0, ("cold", "/forge", None, plan.start))
        if i == CYCLES:
            requests.append(("restart", "/equipment", None, plan.worn))
            requests.extend(("stale", path, form, plan.worn) for path, form in plan.retries())
        for mode, path, form, raw in requests:
            visits.update(f"{mode} {plan.base}{path} {urlencode(form or ())}\n".encode())
            visits.update(raw)
    counts = dict(characters=CYCLES, upgrades=CYCLES, sacrifices=CYCLES, equips=CYCLES,
                  spent=100*CYCLES, draws=3*CYCLES, restarts=1, stale=2)
    return ROOT, cycles, dict(counts=counts, clock=AT, final_rev=8, final_turns=64496,
                              final_seed=result["next"], final_item=HELM, final_code=result["code"],
                              final_slots=1, save_sha256=sha256(cycles[-1].worn).hexdigest(),
                              saves_sha256=history.hexdigest(), visits_sha256=visits.hexdigest())


def forge(page, plan, mode):
    base = plan.base
    quote = mode == "quote"
    made = mode == "upgrade"
    once(page.html, "<h1>Forge</h1>", f'Millbrook · {"64,496" if made else "64,596"} turns available',
         '<h2 id="targets">Choose equipment</h2>')
    review, choices = page.html.split('<h2 id="targets">Choose equipment</h2>')
    cards = re.findall(r'<article class="piece">(.*?)</article>', choices, re.S)
    check("Forge choices", len(cards), 1 if made else 2)
    if not made:
        once(cards[0], f"<h3>{OTHER}</h3>", "<p>Backpack</p>", "Durability <b>40.00 / 40</b>",
             f'href="{base}/forge/{BUCKLER}">Choose #{BUCKLER}')
    else:
        check("sacrifice gone", str(BUCKLER) in choices, False)
    once(cards[-1], f"<h3>{RESULT if made else TARGET}</h3>", "<p>Backpack</p>",
         "Durability <b>80.00 / 80</b>", BONUS if made else '<span class="rolls">Crafted</span>',
         'href="#upgrade">Selected' if quote else f'href="{base}{SELECT}">Choose #{HELM}')
    actions = [(path, fields) for path, fields in page.forms if "/play/forge-" in path]
    check("Forge actions", [path for path, _ in actions], [base + UP] if quote else [])
    if not quote:
        return
    risk = "60.0% success · 40.0% chance the target is destroyed."
    once(review, "<h2>Selected item</h2>", '<article class="piece selected">')
    selected, terms = review.split('<article class="piece selected">')[1].split("</article>", 1)
    once(selected, f"<h3>{TARGET}</h3>", "Durability <b>80.00 / 80</b>", '<span class="rolls">Crafted</span>',
         "Known · Recipe level 1 · Yours 1")
    once(terms, f"<h3>{OTHER}</h3>", "Durability <b>40.00 / 40</b>",
         "<b>100 turns</b>", "Advance to <b>Uncommon</b>",
         "Luck · 0 allocated + 0 from working gear", f'<p class="wear-alert">{risk}</p>',
         f"Review upgrade · Sacrifice #{BUCKLER} · 100 turns",
         f"Target · <b>{TARGET}</b><br>Permanent sacrifice · <b>{OTHER}</b>",
         risk + " The sacrifice is always consumed. This cannot be undone.",
         f"<button>Confirm upgrade · 100 turns<br>Target #{HELM} · Sacrifice #{BUCKLER}</button>",
         "Common gear cannot be rerolled.")
    offer(page, base + UP, plan.upgrade)
    check("hidden sacrifice", actions[0][1][-1].get("type"), "hidden")


def equipment(page, plan, worn):
    base = plan.base
    once(page.html, "<h1>Equipment</h1>", f"Armor <b>{4 if worn else 0}</b>",
         f"HP bonus <b>+{int(worn)}</b>", '<h2 id="backpack">Backpack</h2>')
    check("remaining gear", re.findall(r'<article class="piece" id="gear-(\d+)">', page.html), [str(HELM)])
    check("consumed", str(BUCKLER) in page.html, False)
    check("slots", re.findall(r"(\d+) / (\d+) slots used", page.html), [("1" if worn else "2", "24")])
    equipped, bag = page.html.split('<h2 id="backpack">Backpack</h2>')
    once(equipped if worn else bag, f'<small>Head · Uncommon</small><h3>Copper Helm #{HELM}</h3>',
         "Durability <b>80.00 / 80</b>", "<span>+4 armor</span>", BONUS,
         f'{"Remove" if worn else "Equip"} #{HELM}</button>')
    check("remove slots", page.values(base + REMOVE, "slot"), ["103"] if worn else [])
    if worn:
        check("already worn", page.values(base + EQUIP, "item"), [])
    else:
        offer(page, base + EQUIP, plan.equip)


def verify(response, plan, mode):
    rev = 6 if mode in ("forge", "quote") else 7 if mode in ("upgrade", "inspect") else 8
    page = scoped(response, plan.name, rev)
    check("complete page", page.html.endswith("</body></html>"), True)
    check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
    once(page.html, f'Turns · Free</small><strong>{64596 if rev == 6 else 64496:,} <span>/ 64,800</span>')
    receipt = ""
    if mode == "upgrade":
        receipt = ("<strong>Upgrade succeeded</strong> · Spent 100 turns · 64,496 remaining\n"
                   f"<br>Target · {TARGET}<br>Sacrifice consumed · {OTHER}"
                   f'<br>Result · <a href="{plan.base}/equipment#gear-{HELM}">{RESULT}</a>'
                   f' · <a href="{plan.base}{SELECT}">Choose again</a>{BONUS}')
    elif mode == "equip":
        receipt = "Equipped " + RESULT
    check("receipt count", page.html.count('role="status"'), int(bool(receipt)))
    notice = f'<div class="notice" role="status">Saved · {receipt}</div>'
    if receipt:
        once(page.html, notice)
    if mode in ("forge", "quote", "upgrade"):
        forge(page, plan, mode)
    else:
        equipment(page, plan, rev == 8)
    return page.html.replace(notice, "") if receipt else page.html


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save:
        expected = {save: root}
        for plan in cycles:
            target = sibling(save, plan.name)
            target.write_bytes(plan.start)
            expected[target] = plan.start
        previous = {path: path.stat() for path in expected}

        def files(changed=None):
            check("campaign files", set(save.parent.iterdir()), set(expected))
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
            cold = request(port, first.base + "/forge")
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify(cold, first, "forge")
            files()
            responses = sha256(cold[1])
            pages = {}
            last_reload = None
            total = opened
            for i, plan in enumerate(cycles, 1):
                target = sibling(save, plan.name)
                row = dict(cycle=i)
                refresh = None
                for mode, path, form, raw in plan.visits():
                    response, duration = timed(port, plan.base + path, form)
                    check("positive request time", duration > 0, True)
                    row[mode] = duration
                    total += duration
                    responses.update(response[1])
                    expected[target] = raw
                    files(target if form else None)
                    rendered = verify(response, plan, mode)
                    if i == 1 and mode == "forge":
                        check("cold replay", response == cold, True)
                    if mode == "equip":
                        refresh = rendered
                    if mode == "reload":
                        check("equipment replay", rendered == refresh, True)
                        last_reload = response
                    # All characters have identical histories except for the name.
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

        # Open the same directory after process termination. Neither this
        # read nor rejected replays contribute to the first process timings.
        last = cycles[-1]
        with instance(binary, assets, save.parent, AT) as (port, _):
            replay = request(port, last.base + "/equipment")
            check("restart replay", replay == last_reload, True)
            files()
            responses.update(replay[1])
            for path, form in last.retries():
                stale = request(port, last.base + path, form)
                error(stale, 409, "STALE_FORM")
                check("complete refusal", stale[1].endswith(b"</body></html>"), True)
                files()
                responses.update(stale[1])
        return dict(process=number, ready_ns=ready, first_forge_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: forge_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
