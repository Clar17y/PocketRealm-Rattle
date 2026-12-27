"""Time Kessa's three starter weapons in private, fixed-clock Linux games."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from gear_restart import EQUIP, REMOVE
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT, encode
from lifecycle import NOW, fixture, ok, preserved, reject
from outfit_restart import DISCARD, rack
from site_bench import initial
from styles_restart import CLAIM, practice, starter


WEAPONS = "/weapons"
EQUIPMENT = "/equipment"
PATHS = dict(claim=CLAIM, equip=EQUIP, remove=REMOVE, discard=DISCARD)
NAMES = tuple(f"Kessa&#39;s Training {kind}" for kind in ("Sword", "Bow", "Staff"))
STYLES = (("Melee", 100, 4), ("Ranged", 1, 3), ("Magic", 1, 5))


@dataclass(frozen=True)
class Page:
    rev: int
    save: bytes
    style: int
    item: int
    form: tuple


def schedule():
    """Project the old Forest Edge report and all four writes per cycle."""
    state = initial()
    state.update(turn_at=NOW-100, hp_at=NOW-7000, stamina_at=NOW-200, mana_at=NOW-300)
    start = Page(state["rev"], encode(state), 0, 0, ())
    saves = sha256(start.save)
    cycles = []

    def snapshot(rows, **controls):
        form = (("rev", state["rev"]), *controls.items())
        state["rev"] += 1
        # The journey predates practice and tracked gear. Both history
        # masks stay empty, even when the new weapon is in the main hand.
        raw = practice() + rack(serial+1, rows) + encode(state)
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        return Page(state["rev"], raw, style, item, form)

    for serial in range(1, CYCLES+1):
        style = (serial-1) % len(STYLES)
        spare = starter(style, serial)
        item = spare[0]
        cycles.append(dict(
            claim=snapshot([spare], style=style),
            equip=snapshot([starter(style, serial, equipped=1)], item=item),
            remove=snapshot([spare], slot=101),
            discard=snapshot([], item=item+18, quantity=1, stash=0),
        ))

    final = cycles[-1]["discard"]
    counts = dict(claims=CYCLES, equips=CYCLES, reads=CYCLES, removals=CYCLES, discards=CYCLES)
    result = dict(counts=counts, final_rev=final.rev, final_turns=state["turns"], final_gold=state["gold"],
                  final_slots=0, next_serial=CYCLES+1, save_sha256=sha256(final.save).hexdigest(),
                  saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_weapons(response, start):
    page = ok(response)
    check("unexpected receipt", 'role="status"' in page, False)
    check("weapons page", page.count("<h1>Choose a training weapon</h1>"), 1)
    check("revision", re.findall(r"<span>Save (\d+)</span>", page), [str(start.rev)])
    check("starter forms", page.count(f'action="{CLAIM}"'), 3)
    choices = re.findall(
        rf'action="{CLAIM}">\s*<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0">'
        r'<input type="hidden" name="style" value="(\d+)">\s*<button>Choose ([^<]+)</button>', page)
    check("starter choices", choices, [(str(start.rev), str(i), name) for i, name in enumerate(NAMES)])


def verify_action(response, action, plan):
    """Check the committed view and strip only its receipt for exact GET replay."""
    page = ok(response)
    name = NAMES[plan.style]
    label = f"Common {name} #{plan.item}"
    message = dict(
        claim=f'Received {label} · No turns spent · <a href="/equipment#gear-{plan.item}">'
              'View in Equipment</a>. Equip it to use it.',
        equip=f"Equipped {label}",
        remove="Removed equipment · Main hand slot empty",
        discard=f"Discarded 1 × {label}",
    )[action]
    notice = f'<div class="notice" role="status">Saved · {message}</div>'
    check("receipt", page.count(notice), 1)
    page = page.replace(notice, "")
    check("unexpected receipt", 'role="status"' in page, False)
    check("revision", re.findall(r"<span>Save (\d+)</span>", page), [str(plan.rev)])
    worn = action == "equip"
    slots = int(action in ("claim", "remove"))
    check("backpack", re.findall(r"(\d+) / (\d+) slots used", page), [(str(slots), "24")])
    if action == "discard":
        check("storage page", page.count("<h1>Storage</h1>"), 1)
        check("retired weapon", any(n in page for n in NAMES) or "/play/discard" in page, False)
        return page

    check("owned weapon offer", 'href="/weapons"' in page, False)
    weapon = name if worn else "Unarmed"
    skill, level, power = STYLES[plan.style] if worn else ("Melee", 100, 0)
    for phrase in ("Melee 100 · Ranged 1 · Magic 1</small><h1>Equipment</h1>",
                   "<b>125 / 125 HP</b> · 202 / 202 stamina · 53 / 53 mana · 64,000 turns · 119 gold",
                   f"<b>{weapon}</b> · Light Attack · {skill} level {level} · 10 stamina",
                   f"Attack <b>{level+power}</b>", f"<h3>{name} #{plan.item}</h3>",
                   "Durability <b>70.00 / 70</b>"):
        check(phrase, page.count(phrase), 1)
    check("gear cards", re.findall(r'id="gear-(\d+)"', page), [str(plan.item)])
    check("main hand vacancy", page.count('/catalog#slot-1">Main hand</a></small> Empty'), int(not worn))
    controls = re.findall(
        r'action="/play/(equip|unequip)">\s*<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0">'
        r'<input type="hidden" name="(item|slot)" value="(\d+)">\s*<button>([^<]+)</button>', page)
    expected = ("unequip", str(plan.rev), "slot", "101", f"Remove #{plan.item}") if worn else (
        "equip", str(plan.rev), "item", str(plan.item), f"Equip #{plan.item}")
    check("equipment controls", controls, [expected])
    return page


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start.save) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, WEAPONS)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_weapons(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            total = opened
            for cycle, steps in enumerate(cycles, 1):
                row = dict(cycle=cycle)
                for action, plan in steps.items():
                    response, row[action] = timed(port, PATHS[action], plan.form)
                    expected = verify_action(response, action, plan)
                    compare_bytes(save.read_bytes(), plan.save)
                    responses.update(response[1])
                    if action == "equip":
                        with preserved(save):
                            replay, row["equipment"] = timed(port, EQUIPMENT)
                            check("equipment replay", ok(replay) == expected, True)
                        responses.update(replay[1])
                        # Only probe ownership during warm-up, outside request samples.
                        if cycle == 1:
                            reject(port, save, CLAIM, dict(rev=plan.rev, style=1), 400, "ALREADY_CLAIMED")
                            discard = dict(steps["discard"].form, rev=plan.rev)
                            reject(port, save, DISCARD, discard, 400, "ITEM_EQUIPPED")
                for key in ("claim", "equip", "equipment", "remove", "discard"):
                    check("positive request time", row[key] > 0, True)
                    total += row[key]
                if cycle > WARMUPS:
                    samples.append(row)
            duration = perf_counter_ns() - before
            check("elapsed time", duration > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            final = steps["discard"]
            reject(port, save, DISCARD, final.form, 409, "STALE_FORM")
            # Eligible again, but replaying the old claim must not recreate the weapon.
            reject(port, save, CLAIM, steps["claim"].form, 409, "STALE_FORM")
            reject(port, save, EQUIP, dict(rev=final.rev, item=final.item), 404, "NOT_FOUND")
            reject(port, save, CLAIM, dict(rev=final.rev, style=3), 400, "INVALID_STYLE")
            return dict(process=number, ready_ns=ready, first_weapons_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: styles_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
