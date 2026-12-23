"""Time stack splits, batch withdrawals, claims, discards and storage reads in private Linux games."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from gear_restart import dressed
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from pack_restart import millbrook, packed, picks


@dataclass(frozen=True)
class Page:
    rev: int
    ore: int
    stored: int
    mace: int
    stashed: tuple
    pending: tuple
    save: bytes
    form: tuple
    receipt: str


def schedule():
    """Project every PR8 before launch. The equipped mace #16 stays in use."""
    stashed = [36 + 20*i for i in range(CYCLES)]
    state = millbrook(dressed([[item, 0, 90] for item in stashed]))
    state["journey"]["gear"][15] += CYCLES
    state["stock"][0] = 12
    sessions = [(i+1, NOW, [(34, 1), (1, 1+i%3)]) for i in range(CYCLES)]
    saves = sha256()

    def page(controls=(), receipt="", *, stored=0, mace=0):
        form = ()
        if controls:
            form = (("rev", state["rev"]), *controls)
            state["rev"] += 1
        ore = state["stock"][0]
        # The remaining carried ore predates the new split. The two stored
        # potions and their three older carried counterparts never move.
        stacks = [(9, 2, 3)]
        if stored:
            stacks.insert(0, (1, stored, ore))
        raw = packed(state, stacks=stacks, gear=stashed, next_id=CYCLES+1, sessions=sessions)
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        pending = tuple((key, items[1][1]) for key, _, items in sessions)
        return Page(state["rev"], ore, stored, mace, tuple(stashed), pending, raw, form, receipt)

    start = page()
    cycles = []
    for i, edit in enumerate(state["gear"]["edits"]):
        quantity = 2 + i%4
        state["stock"][0] -= quantity
        deposit = page([("item", 1), ("quantity", quantity)],
                       f"Deposited {quantity} × Copper Ore", stored=quantity)

        # One merge and one new slot in visible order. Gear form keys
        # follow the 18 stack keys and refer to instances, not templates.
        state["stock"][0] += quantity
        mace = stashed.pop(0)
        key = 18 + mace
        batch = page([("item", 1), ("item", key)], "Withdrawal · 2 moved", mace=mace)

        session, _, items = sessions.pop(0)
        state["stock"][0] += items[1][1]
        claim = page(picks(session, 1), "Pending loot · 1 claimed · 1 discarded", mace=mace)

        # Discard the broken instance, preserving the lifetime grant.
        edit[2] = 0
        discard = page([("item", key), ("stash", 0), ("quantity", 1)],
                       f"Discarded 1 × Common Boar Tusk Mace #{mace}")
        cycles.append({"deposit": deposit, "withdraw-batch": batch, "claim": claim, "discard": discard})

    counts = dict(deposits=CYCLES, batches=CYCLES, moved=2*CYCLES, claims=CYCLES,
                  discards=CYCLES, reads=CYCLES, ore_gained=discard.ore-start.ore)
    result = dict(counts=counts, final_rev=discard.rev, final_ore=discard.ore,
                  final_turns=state["turns"], final_gold=state["gold"], final_seed=state["seed"],
                  save_sha256=sha256(discard.save).hexdigest(), saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_page(response, plan):
    page = ok(response)
    check("storage", page.count("<h1>Storage</h1>"), 1)
    check("revision", re.findall(r"\bSave (\d+)\b", page), [str(plan.rev)])
    check("slots", re.findall(r"(\d+) / (\d+) slots used", page), [("3" if plan.mace else "2", "24")])
    check("sessions", re.findall(r'name="session" value="(\d+)"', page),
          [str(key) for key, _ in plan.pending])
    check("claim choices", re.findall(r'name="pick" value="(\d+)"><img [^>]+>([^<]+)</label>', page),
          [choice for _, qty in plan.pending for choice in
           (("0", "1 × Common Boar Tusk Mace"), ("1", f"{qty} × Copper Ore"))])
    copper = [(str(plan.ore), str(plan.stored), "stash")]
    backpack = [1, 9]
    stash = [9]
    if plan.mace:
        backpack.append(18 + plan.mace)
    if plan.stored:
        copper.append((str(plan.stored), str(plan.ore), "backpack"))
        stash.insert(0, 1)
    stash.extend(18 + item for item in plan.stashed)
    check("copper", re.findall(r"<h3>Copper Ore</h3><p>× (\d+) · (\d+) in (\w+)</p>", page), copper)
    check("batch choices", re.findall(r'form="(backpack|stash)-0" name="item" value="(\d+)"', page),
          [("backpack", str(k)) for k in backpack] + [("stash", str(k)) for k in stash])
    check("broken maces", re.findall(r"<h3>Common Boar Tusk Mace #(\d+)</h3><p>Durability 0\.00 / 90</p>", page),
          ([str(plan.mace)] if plan.mace else []) + list(map(str, plan.stashed)))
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
            first = request(port, "/storage")
            opened = perf_counter_ns() - before
            verify_page(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            for cycle, steps in enumerate(cycles, 1):
                row = dict(cycle=cycle)
                for action, plan in steps.items():
                    response, row[action] = timed(port, "/play/" + action, plan.form)
                    page = verify_page(response, plan)
                    compare_bytes(save.read_bytes(), plan.save)
                    responses.update(response[1])
                with preserved(save):
                    read, row["read"] = timed(port, "/storage")
                    check("storage after discard", ok(read), page)
                responses.update(read[1])
                if cycle > WARMUPS:
                    samples.append(row)
            duration = perf_counter_ns() - before
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", status, re.M)[1])
            # Retry outside the measured stream. The consumed session and
            # stale revision must not cause a second grant or a save rewrite.
            reject(port, save, "/play/claim", steps["claim"].form, 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_storage_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: pack_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
