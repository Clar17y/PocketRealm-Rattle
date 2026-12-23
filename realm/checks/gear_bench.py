"""Time belt swaps, paid mace repairs, sales and reads in private Linux games."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from gear_compare import encode
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, word
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved
from site_bench import initial


@dataclass(frozen=True)
class Page:
    rev: int
    belt: int
    turns: int
    gold: int
    used: int
    save: bytes
    item: int = 0
    receipt: str = ""


def schedule():
    """Project every PR7 before launch. The broken belt clamps only displayed HP."""
    state = initial()
    state.update(zone=0, previous=1, hp=128, recipes=0, roomLog=[0] * 32)
    journal = state["journey"]
    journal["gear"][5], journal["gear"][15] = 2, CYCLES
    maces = [[16 + 20 * i, 4499, 90] for i in range(CYCLES)]
    gear = dict(slots=[0, 6, 0, 0], masks=[0] * 3, edits=sorted([[26, 0, 60], *maces]))
    state["gear"] = gear
    saves = sha256()
    used = CYCLES + 1  # One spare belt and all unsold maces.

    def page(item=0, receipt=""):
        if item:
            state["rev"] += 1
        raw = encode(state)
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        return Page(state["rev"], gear["slots"][1], state["turns"], state["gold"],
                    used, raw, item, receipt)

    start = page()
    cycles = []
    for i, mace in enumerate(maces):
        belt = 26 if i % 2 == 0 else 6
        gear["slots"][1] = belt
        equip = page(belt, f"Equipped Common Spider Silk Belt #{belt}")

        # Common has six draw buckets. Both zero and one lose one point.
        state["turns"] -= 75
        state["seed"] = word(state["seed"])
        maximum = 90 - max(1, state["seed"] * 6 // 2**32)
        mace[1:] = [maximum * 100, maximum]
        label = f"Common Boar Tusk Mace #{mace[0]}"
        repair = page(mace[0], f"Repaired {label} · New maximum durability {maximum} · Spent 75 turns")

        # The unbound, unworn mace is now full. Keep the lifetime grant.
        state["gold"] += 20
        mace[1:] = [0, 0]
        used -= 1
        sale = page(mace[0], f"Sold {label} · +20 gold")
        cycles.append({"equip": equip, "repair": repair, "sell-gear": sale})

    counts = dict(swaps=CYCLES, repairs=CYCLES, sales=CYCLES, reads=CYCLES,
                  spent=start.turns - sale.turns, earned=sale.gold - start.gold)
    result = dict(counts=counts, final_rev=sale.rev, final_turns=sale.turns, final_gold=sale.gold,
                  final_seed=state["seed"], save_sha256=sha256(sale.save).hexdigest(),
                  saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_page(response, plan):
    page = ok(response)
    check("revision", re.findall(r"\bSave (\d+)\b", page), [str(plan.rev)])
    hp = 128 if plan.belt == 6 else 125
    for value in ("<h1>Equipment</h1>", f"<b>{hp} / {hp} HP</b>",
                  f"· {plan.turns:,} turns · {plan.gold:,} gold</p>",
                  f"<b>{plan.used} / 24 slots used</b>", f"<button>Remove #{plan.belt}</button>"):
        check(value, page.count(value), 1)
    if plan.receipt:
        notice = f'<div class="notice" role="status">Saved · {plan.receipt}</div>'
        check("receipt", page.count(notice), 1)
        page = page.replace(notice, "")
    check("no extra receipt", 'role="status"' in page, False)
    return page


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start.save) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, "/equipment")
            opened = perf_counter_ns() - before
            verify_page(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            for cycle, steps in enumerate(cycles, 1):
                row = dict(cycle=cycle)
                for action, plan in steps.items():
                    form = dict(rev=plan.rev - 1, item=plan.item)
                    response, row[action] = timed(port, "/play/" + action, form)
                    page = verify_page(response, plan)
                    compare_bytes(save.read_bytes(), plan.save)
                    responses.update(response[1])
                with preserved(save):
                    read, row["read"] = timed(port, "/equipment")
                    check("equipment after sale", ok(read), page)
                responses.update(read[1])
                if cycle > WARMUPS:
                    samples.append(row)
            duration = perf_counter_ns() - before
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", status, re.M)[1])
            return dict(process=number, ready_ns=ready, first_equipment_ns=opened, elapsed_ns=duration,
                        peak_kib=peak, **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS + 1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: gear_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
