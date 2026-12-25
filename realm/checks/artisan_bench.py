"""Time named Millbrook tanning batches in isolated, fixed-clock Linux games.

The pelts and bank are synthetic. All saves, including the intermediate
splits and the first PR18 skill award, are projected before server startup.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from arrival_restart import ROOT, scoped, sibling, untouched
from build_restart import player
from compare import check, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from kessa_compare import prefix
from lifecycle import NOW, error, fixture, preserved
from talents_bench import creation


MODES = {"recipes": "Tanning recipes", "craft": "Craft Rat Leather", "storage": "Storage",
         "deposit": "Deposit", "withdraw": "Withdraw", "inventory": "Inventory",
         "sell": "Sell Rat Leather", "reload": "Inventory after sale"}
FIRST = "first_recipes_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First tanning response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
LEATHER = 100_000_261
RECIPES = "/recipes/2"
CRAFT = "/play/craft"


@dataclass(frozen=True)
class State:
    rev: int
    turns: int
    pelts: int
    stashed: int
    leather: int
    stored: int
    gold: int
    save: bytes


@dataclass(frozen=True)
class Cycle:
    name: str
    start: State
    made: State
    split: State
    merged: State
    sold: State


def schedule():
    cycles = []
    history = sha256(ROOT)
    for i in range(CYCLES):
        name = f"Tanner_{i+1:02d}"
        head, base = player(creation(name))
        # PR5 fields 17/18 place the adventurer in Millbrook, 68 is Rat
        # Pelt. Leave the starting equipment, discovery and clocks intact.
        base = patch(base, {2: 37, 17: 0, 18: 1})
        quantity = 9 + i % 2
        older = (3, 7)[i // 2 % 2]

        def snapshot(rev, leather=0, stored=0, gold=0):
            # Of the 13 carried pelts only the older prefix precedes the
            # 31 in storage. Both batches stop inside the stash row.
            batch = 0 if rev == 7 else quantity
            paid = older if batch else 0
            pelts, stashed = 13 - paid, 31 - (2*batch - paid)
            turns, xp = 1000 - 5*batch, 8*batch
            raw = head + prefix("PR8", [1, 1, 15, stashed, older-paid, 0, 0])
            raw += patch(base, {0: rev, 1: turns, 21: gold, 22: xp*3//10, 68: pelts})
            if batch:
                # Only Tanning has a new record. On deposit the unsplit
                # remainder predates the stash, on full withdrawal it resets.
                raw = prefix("PR18", [1, xp, xp, NOW, int(xp >= 80), 1, LEATHER,
                                      leather, stored, leather if stored else 0, 0]) + raw
            check("save size", len(raw) <= LIMIT, True)
            history.update(raw)
            return State(rev, turns, pelts, stashed, leather, stored, gold, raw)

        cycles.append(Cycle(name, snapshot(7), snapshot(8, quantity), snapshot(9, quantity-3, 3),
                            snapshot(10, quantity), snapshot(11, quantity-2, gold=2)))

    units = sum(c.made.leather for c in cycles)
    counts = dict(characters=CYCLES, crafts=CYCLES, produced=units, pelts=2*units,
                  spent=5*units, tanning_xp=8*units, character_xp=sum(c.made.leather*24//10 for c in cycles),
                  deposits=CYCLES, withdrawals=CYCLES, sold=2*CYCLES, stale=1)
    last = cycles[-1].sold
    return ROOT, cycles, dict(counts=counts, final_rev=last.rev, final_turns=last.turns,
                              final_gold=last.gold, final_pelts=last.pelts, final_stashed=last.stashed,
                              final_leather=last.leather, final_stored=last.stored,
                              save_sha256=sha256(last.save).hexdigest(), saves_sha256=history.hexdigest())


def verify(response, name, state, receipt=""):
    page = scoped(response, name, state.rev)
    check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(state.rev)])
    check("turn bank", page.html.count(f"<strong>{state.turns:,} <span>/ 64,800</span>"), 1)
    check("receipt", re.findall(r'<div class="notice" role="status">(.*?)</div>', page.html),
          ["Saved · " + receipt] if receipt else [])
    check("receipt count", page.html.count('role="status"'), int(bool(receipt)))
    return page


def controls(page, path, maximum, quantity):
    """Submit only the rendered offer, including its checked scope and revision."""
    craft = path.endswith(CRAFT)
    key, value = ("recipe", "20") if craft else ("item", str(LEATHER))
    forms = [fields for action, fields in page.forms if action == path and
             (craft or any(a.get("value") == value and a["name"] == key for a in fields))]
    check("offer count " + path, len(forms), 1)
    fields = forms[0]
    check("controls", [a["name"] for a in fields], ["player", "rev", key, "quantity"])
    check("enabled", all("disabled" not in a and "form" not in a for a in fields), True)
    check("offer key", (fields[2].get("type"), fields[2].get("value")), ("hidden", value))
    number = fields[3]
    check("batch bounds", [number.get(k) for k in ("type", "min", "max", "value")],
          ["number", "1", str(maximum), "1" if craft else str(maximum)])
    check("quantity", "required" in number and 1 <= quantity <= maximum, True)
    return [(a["name"], a["value"]) for a in fields[:3]] + [("quantity", str(quantity))]


def recipes(page, name, state, quantity):
    check("tanning", page.html.count("<h1>Tanning</h1>"), 1)
    cards = re.findall(r'<article class="panel" id="recipe-20">(.*?)</article>', page.html, re.S)
    check("recipe card", len(cards), 1)
    maximum = (state.pelts + state.stashed) // 2
    for text in ("<h3>Rat Leather</h3>", f"<p>Tanning level 1 · Yours {1 + int(state.leather >= 10)}</p>",
                 "<p>Forge · Millbrook or Thornwall</p>", "<p>5 turns · 8 base XP each</p>",
                 f"<p>Owned · {state.leather} in pack · 0 in stash</p>", "<div>2 × Rat Pelt<p>",
                 f"<p>{state.pelts} in pack · {state.stashed} in stash</p>",
                 f'action="/c/{name}{CRAFT}"', f"Batch · Max {maximum}", 'aria-label="Craft Rat Leather"'):
        check(text, cards[0].count(text), 1)
    return controls(page, "/c/" + name + CRAFT, maximum, quantity)


def stock(page, state, storage):
    check("slots", re.findall(r"(\d+) / (\d+) slots used", page.html), [("2", "24")])
    if storage:
        check("storage", page.html.count("<h1>Storage</h1>"), 1)
        rows = [("Rat Pelt", state.pelts, state.stashed, "stash"),
                ("Rat Leather", state.leather, state.stored, "stash"),
                ("Rat Pelt", state.stashed, state.pelts, "backpack")]
        if state.stored:
            rows.append(("Rat Leather", state.stored, state.leather, "backpack"))
        check("storage rows", re.findall(r"<h3>([^<]+)</h3><p>× (\d+) · (\d+) in (\w+)</p>", page.html),
              [(item, str(n), str(other), side) for item, n, other, side in rows])
    else:
        check("inventory", page.html.count("<h1>Inventory</h1>"), 1)
        check("gold", page.html.count(f'src="/gold.webp">{state.gold} gold</div>'), 1)
        check("pack", re.findall(r"<h3>([^<]+)</h3><p>(\d+) in pack · (\d+) gold each</p>", page.html),
              [("Rat Pelt", str(state.pelts), "1"), ("Rat Leather", str(state.leather), "1")])


def cycle(port, save, plan, responses):
    name = plan.name
    base = "/c/" + name
    target = sibling(save, name)
    times = {}

    def sample(mode, path, state, form=None, receipt=""):
        previous = target.stat() if form is None else None
        response, duration = timed(port, base + path, form)
        check("positive request time", duration > 0, True)
        times[mode] = duration
        if previous is not None:
            unchanged(target, previous)
        compare_bytes(target.read_bytes(), state.save)
        responses.update(response[1])
        return verify(response, name, state, receipt)

    qty = plan.made.leather
    offer = sample("recipes", RECIPES, plan.start)
    craft = recipes(offer, name, plan.start, qty)
    paid = sample("craft", CRAFT, plan.made, craft,
                  f"Crafted {qty} × Rat Leather · +{8*qty} Tanning XP · +{24*qty//10} character XP"
                  f" · Spent {5*qty} turns · {plan.made.turns:,} remaining")
    recipes(paid, name, plan.made, qty)
    storage = sample("storage", "/storage", plan.made)
    stock(storage, plan.made, True)
    deposit = controls(storage, base + "/play/deposit", qty, 3)
    split = sample("deposit", "/play/deposit", plan.split, deposit, "Deposited 3 × Rat Leather")
    stock(split, plan.split, True)
    withdraw = controls(split, base + "/play/withdraw", 3, 3)
    merged = sample("withdraw", "/play/withdraw", plan.merged, withdraw, "Withdrew 3 × Rat Leather")
    stock(merged, plan.merged, True)
    inventory = sample("inventory", "/inventory", plan.merged)
    stock(inventory, plan.merged, False)
    sell = controls(inventory, base + "/play/sell-world", qty, 2)
    receipt = "Sold 2 × Rat Leather · +2 gold"
    sold = sample("sell", "/play/sell-world", plan.sold, sell, receipt)
    stock(sold, plan.sold, False)
    reload = sample("reload", "/inventory", plan.sold)
    stock(reload, plan.sold, False)
    notice = f'<div class="notice" role="status">Saved · {receipt}</div>'
    check("inventory replay", reload.html == sold.html.replace(notice, ""), True)
    controls(reload, base + "/play/sell-world", qty-2, 1)
    return times, craft


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save, preserved(save):
        for plan in cycles:
            sibling(save, plan.name).write_bytes(plan.start.save)
        files = {path: path.stat() for path in save.parent.glob("*.save")}
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = cycles[0]
            response = request(port, "/c/" + first.name + RECIPES)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            recipes(verify(response, first.name, first.start), first.name, first.start, first.made.leather)
            for path, previous in files.items():
                unchanged(path, previous)
            responses = sha256(response[1])
            total = opened
            for i, plan in enumerate(cycles, 1):
                with untouched(save, plan.name):
                    times, craft = cycle(port, save, plan, responses)
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Enough pelts remain for another batch. Only the revision is stale.
            with untouched(save):
                stale = request(port, "/c/" + plan.name + CRAFT, craft)
                error(stale, 409, "STALE_FORM")
                responses.update(stale[1])
            check("campaign files", set(save.parent.glob("*.save")), set(files))
            return dict(process=number, ready_ns=ready, first_recipes_ns=opened, elapsed_ns=elapsed,
                        peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(),
                        samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS + 1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: artisan_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
