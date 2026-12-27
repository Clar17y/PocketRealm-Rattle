"""Time a miner's first Copper Helm order and equip in private Linux games.

Each player starts from the same earned revision 4, one second after refining.
The only difference between saves is the name. No oracle or server runs during
schedule construction. Cold discovery and the two terminal retries are unsampled.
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
from artisan_restart import CRAFT
from compare import check, entries, instance, request, unchanged
from gear_restart import EQUIP, REMOVE
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, word
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
from smith_restart import miner


MODES = {"recipes": "Armorsmithing recipes", "craft": "Craft Copper Helm",
         "inventory": "Inventory", "inspect": "Inspect equipment",
         "equip": "Equip Copper Helm", "reload": "Reload equipment"}
FIRST = "first_recipes_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First armorsmithing response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
AT = NOW + 1000
RECIPES = "/recipes/5"
HELM = 1_000_001_271  # serial 2, kind 55, common
BUCKLER = 1_000_000_676  # serial 1, kind 136, common
LABEL = f"Common Copper Helm #{HELM}"


@dataclass(frozen=True)
class Cycle:
    name: str
    start: bytes
    made: bytes
    worn: bytes

    @property
    def base(self):
        return "/c/" + self.name

    @property
    def craft(self):
        return (("player", self.name), ("rev", "4"), ("recipe", "74"), ("quantity", "1"))

    @property
    def equip(self):
        return (("player", self.name), ("rev", "5"), ("item", str(HELM)))

    def visits(self):
        return (
            ("recipes", RECIPES, None, self.start),
            ("craft", CRAFT, self.craft, self.made),
            ("inventory", "/inventory", None, self.made),
            ("inspect", "/equipment", None, self.made),
            ("equip", EQUIP, self.equip, self.worn),
            ("reload", "/equipment", None, self.worn),
        )

    def retries(self):
        return ((CRAFT, self.craft), (EQUIP, self.equip))


def schedule():
    # smith-campaigns.mjs, recipe 74. Draw seven is 0.495889..., common.
    # The common marker is 0xff followed by the template byte.
    seed = 483019191
    helm = dict(seed=seed, next=word(seed), kind=55, rarity=1, maximum=80, code=0xff37)
    steps = list(miner(dict(helm=helm)))[-3:]
    token = f"PR14 {MINER} ".encode()
    for step in steps:
        check("named save", step.raw.count(token), 1)
        check("save size", len(step.raw) <= LIMIT, True)
    history = sha256(ROOT)
    visits = sha256()
    cycles = []
    for i in range(1, CYCLES + 1):
        name = f"Miner_{i:02d}"
        plan = Cycle(name, *(s.raw.replace(token, f"PR14 {name} ".encode()) for s in steps))
        cycles.append(plan)
        for raw in (plan.start, plan.made, plan.worn):
            history.update(raw)
        requests = list(plan.visits())
        check("request order", [r[0] for r in requests], list(MODES))
        if i == 1:
            requests.insert(0, ("cold", RECIPES, None, plan.start))
        if i == CYCLES:
            requests.extend(("stale", path, form, plan.worn) for path, form in plan.retries())
        for mode, path, form, raw in requests:
            visits.update(f"{mode} {plan.base}{path} {urlencode(form or ())}\n".encode())
            visits.update(raw)
    counts = dict(characters=CYCLES, crafts=CYCLES, equips=CYCLES, ingots=3*CYCLES,
                  spent=10*CYCLES, armorsmithing_xp=15*CYCLES, character_xp=4*CYCLES, stale=2)
    return ROOT, cycles, dict(counts=counts, clock=AT, final_rev=6, final_turns=64596,
                              final_seed=helm["next"], final_item=HELM, final_slots=1,
                              save_sha256=sha256(cycles[-1].worn).hexdigest(),
                              saves_sha256=history.hexdigest(), visits_sha256=visits.hexdigest())


def once(html, *parts):
    for part in parts:
        check(part, html.count(part), 1)


def offer(page, action, expected):
    forms = [fields for path, fields in page.forms if path == action]
    check("one offer " + action, len(forms), 1)
    fields = forms[0]
    priced = (*expected[:2], ("terms", "0-0-0"), *expected[2:])
    check("rendered order", tuple((f["name"], f.get("value")) for f in fields), priced)
    check("enabled", all("disabled" not in f and "form" not in f for f in fields), True)
    check("hidden identity", fields[3].get("type"), "hidden")
    if action.endswith(CRAFT):
        qty = fields[-1]
        check("batch bounds", [qty.get(k) for k in ("type", "min", "max", "value")],
              ["number", "1", "1", "1"])
        check("required quantity", "required" in qty, True)


def recipes(page, plan, made):
    base = plan.base
    once(page.html, "<h1>Armorsmithing</h1>", "Backpack · 22 free of 24")
    cards = re.findall(r'<article class="panel" id="recipe-74">(.*?)</article>', page.html, re.S)
    check("helm recipe", len(cards), 1)
    card = cards[0]
    once(card, "<h3>Copper Helm</h3>", "<p>Armorsmithing level 1 · Yours 1</p>",
         "<p>Forge · Millbrook or Thornwall</p>", "<p>10 turns · 15 base XP each</p>",
         f'href="{base}/catalog#template-55"', "<div>3 × Copper Ingot",
         f"<p>{0 if made else 3} in pack · 0 in stash</p>")
    check("ingredient count", card.count("<li>"), 1)
    check("ownership", re.findall(r"Owned × (\d+)", card), ["1"] if made else [])
    check("created links", [link for link in page.links if "/equipment#gear-" in link
                            and link != f"{base}/equipment#gear-{BUCKLER}"],
          [f"{base}/equipment#gear-{HELM}"] if made else [])
    if made:
        once(card, "Need 3 more", '<p class="refusal">Missing ingredients</p>')
        check("spent ingredients", any(path == base + CRAFT for path, _ in page.forms), False)
    else:
        once(card, f'action="{base}{CRAFT}"', "Batch · Max 1", 'aria-label="Craft Copper Helm"')
        offer(page, base + CRAFT, plan.craft)


def individual(base):
    return (f'<div class="drop"><img alt="" src="/copper_helm.webp"><span>'
            f'<a href="{base}/equipment#gear-{HELM}">{LABEL}</a> · Backpack · Head slot'
            ' · Durability 80.00 / 80<span class="rolls">Crafted</span></span></div>')


def equipment(page, plan, worn):
    base = plan.base
    once(page.html, "<h1>Equipment</h1>", f"Armor <b>{4 if worn else 0}</b>",
         '<h2 id="backpack">Backpack</h2>')
    check("gear order", re.findall(r'<article class="piece" id="gear-(\d+)">', page.html),
          [str(BUCKLER), str(HELM)])
    equipped, bag = page.html.split('<h2 id="backpack">Backpack</h2>')
    once(equipped, f"Wayfinder Buckler #{BUCKLER}</h3>", f"Remove #{BUCKLER}</button>")
    once(equipped if worn else bag, f'<small>Head · Common</small><h3>Copper Helm #{HELM}</h3>',
         "Durability <b>80.00 / 80</b>", "<span>+4 armor</span>", '<span class="rolls">Crafted</span>',
         f'{"Remove" if worn else "Equip"} #{HELM}</button>')
    check("remove slots", page.values(base + REMOVE, "slot"), ["102", "103"] if worn else ["102"])
    if worn:
        check("already worn", page.values(base + EQUIP, "item"), [])
    else:
        offer(page, base + EQUIP, plan.equip)


def verify(response, plan, mode):
    base = plan.base
    rev = 4 if mode == "recipes" else 6 if mode in ("equip", "reload") else 5
    page = scoped(response, plan.name, rev)
    check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
    once(page.html, f'Turns · Free</small><strong>{64606 if rev == 4 else 64596:,} <span>/ 64,800</span>')
    receipt = ""
    if mode == "craft":
        receipt = ("Crafted 1 × Copper Helm · +15 Armorsmithing XP · +4 character XP"
                   " · Spent 10 turns · 64,596 remaining" + individual(base))
    elif mode == "equip":
        receipt = "Equipped " + LABEL
    check("receipt count", page.html.count('role="status"'), int(bool(receipt)))
    notice = f'<div class="notice" role="status">Saved · {receipt}</div>'
    if receipt:
        once(page.html, notice)
    if mode in ("recipes", "craft"):
        return recipes(page, plan, mode == "craft")
    check("slots", re.findall(r"(\d+) / (\d+) slots used", page.html), [("1" if rev == 6 else "2", "24")])
    if mode == "inventory":
        once(page.html, "<h1>Inventory</h1>", "<h2>Individual equipment</h2>", individual(base),
             f'href="{base}/equipment#gear-{BUCKLER}">Common Wayfinder Buckler #{BUCKLER}</a> · Equipped')
        check("remaining stock", re.findall(r"<h3>([^<]+)</h3><p>(\d+) in pack", page.html),
              [("Rough Ruby", "2")])
    else:
        equipment(page, plan, rev == 6)
        return page.html.replace(notice, "") if mode == "equip" else page.html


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
            check("campaign files", set(entries(save)), set(expected))
            for path, raw in expected.items():
                if path != changed:
                    unchanged(path, previous[path])
                else:
                    previous[path] = path.stat()
                compare_bytes(path.read_bytes(), raw)

        before = perf_counter_ns()
        with instance(binary, assets, save.parent, AT) as (port, proc):
            ready = perf_counter_ns() - before
            first = cycles[0]
            cold = request(port, first.base + RECIPES)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify(cold, first, "recipes")
            files()
            responses = sha256(cold[1])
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
                    if mode == "equip":
                        refresh = rendered
                    if mode == "reload":
                        check("equipment replay", rendered == refresh, True)
                if i > WARMUPS:
                    samples.append(row)
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            last = cycles[-1]
            for path, form in last.retries():
                stale = request(port, last.base + path, form)
                error(stale, 409, "STALE_FORM")
                files()
                responses.update(stale[1])
            return dict(process=number, ready_ns=ready, first_recipes_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: smith_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
