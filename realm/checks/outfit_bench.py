"""Time first wear, neck swaps, equipment reads and removal in private Linux games."""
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
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from site_bench import initial
from vault_world import pr9
from world_compare import BASE


EQUIPMENT = "/equipment"
NECKLACE = BASE + 88   # Common Wolf Fang Necklace, kind 5
AMULET = BASE + 188    # Common Coven Amulet, kind 25
AMULET_ID = 1_000_001_121  # Serial 2, activated by the first swap


@dataclass(frozen=True)
class Page:
    rev: int
    worn: int
    tracked: tuple
    grouped: tuple
    save: bytes
    form: tuple


def schedule():
    """Project PR9 and every PR12 before launching the first game."""
    state = initial()
    rev = state["rev"]
    remaining = {NECKLACE: CYCLES, AMULET: 1}
    tracked = []
    saves = sha256()

    def snapshot(worn=0, key=0):
        nonlocal rev
        form = ()
        if key:
            form = (("rev", rev), ("item" if worn else "slot", key))
            rev += 1
        grouped = tuple((k, n) for k, n in remaining.items() if n)
        # No legacy equipment. Two material stacks and the default potion
        # stack take the three slots left by the twenty-one neck pieces.
        raw = pr9(rev=rev, journey=state["journey"], character_xp=1_000_000, attributes=99,
                  extra=[1, 1, 0, 0, 0], goods=[(k-BASE, n, 0) for k, n in grouped])
        if tracked:
            fields = [len(tracked)+1, len(tracked)]
            for item in tracked:
                maximum = 120 if item == AMULET_ID else 80
                fields.extend((item, maximum*100, maximum, int(item == worn)))
            fields.append(0)  # Both saved journeys predate first wear.
            raw = b"PR12 " + " ".join(map(str, fields)).encode("ascii") + b" " + raw
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        return Page(rev, worn, tuple(tracked), grouped, raw, form)

    start = snapshot()
    cycles = []
    for i in range(CYCLES):
        remaining[NECKLACE] -= 1
        tracked.append(1_000_000_021 + 1000*len(tracked))
        activate = snapshot(tracked[-1], NECKLACE)
        if i == 0:
            remaining[AMULET] -= 1
            tracked.append(AMULET_ID)
        swap = snapshot(AMULET_ID, AMULET if i == 0 else AMULET_ID)
        remove = snapshot(0, 110)
        cycles.append(dict(activate=activate, swap=swap, remove=remove))

    check("exhausted pristine copies", remove.grouped, ())
    counts = dict(activations=len(tracked), swaps=CYCLES, reads=CYCLES, removals=CYCLES)
    result = dict(counts=counts, final_rev=rev, final_turns=state["turns"], final_gold=state["gold"],
                  final_slots=3+len(tracked), next_serial=len(tracked)+1,
                  save_sha256=sha256(remove.save).hexdigest(), saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_equipment(response, plan):
    """Check the committed view and return the exact page expected on refresh."""
    page = ok(response)
    worn = plan.worn
    amulet = worn == AMULET_ID
    if plan.form:
        name = "Coven Amulet" if amulet else "Wolf Fang Necklace"
        message = f"Equipped Common {name} #{worn}" if worn else "Removed equipment · Neck slot empty"
        notice = f'<div class="notice" role="status">Saved · {message}</div>'
        check("equipment receipt", page.count(notice), 1)
        page = page.replace(notice, "")
    check("unexpected receipt", 'role="status"' in page, False)
    check("revision", re.findall(r"\bSave (\d+)\b", page), [str(plan.rev)])
    attack = 103 if worn and not amulet else 100
    for phrase in ("<h1>Equipment</h1>", "<b>125 / 125 HP</b> · 202 / 202 stamina · 53 / 53 mana · 64,000 turns · 119 gold",
                   f"<b>{23 if worn else 24} / 24 slots used</b>", f"Attack <b>{attack}</b>",
                   "Accuracy <b>50</b>", f"Base damage <b>21–{5+attack//2}</b>", "HP bonus <b>+0</b>"):
        check(phrase, page.count(phrase), 1)
    critical = "+2%" if amulet else "+1%"
    check("critical chance", re.findall(r"Critical chance <b>([^<]+)</b>", page), [critical] if worn else [])
    check("neck vacancy", page.count('/catalog#slot-10">Neck</a></small> Empty'), int(not worn))
    check("pristine quantities", re.findall(r"Pristine × (\d+) ·", page), [str(n) for _, n in plan.grouped])
    spares = [i for i in plan.tracked if i != worn] + [k for k, _ in plan.grouped]
    cards = [worn, *spares] if worn else spares
    check("equipment cards", re.findall(r'id="gear-(\d+)"', page), list(map(str, cards)))
    controls = re.findall(
        r'action="/play/(equip|unequip)">\s*<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0">'
        r'<input type="hidden" name="(item|slot)" value="(\d+)">', page)
    expected = [("unequip", str(plan.rev), "slot", "110")] if worn else []
    expected.extend(("equip", str(plan.rev), "item", str(i)) for i in spares)
    check("equipment controls", controls, expected)
    check("worn item", re.findall(r"<button>Remove #(\d+)</button>", page), [str(worn)] if worn else [])
    return page


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start.save) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, EQUIPMENT)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_equipment(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            total = opened
            for cycle, steps in enumerate(cycles, 1):
                row = dict(cycle=cycle)
                for action, plan in steps.items():
                    path = REMOVE if action == "remove" else EQUIP
                    response, row[action] = timed(port, path, plan.form)
                    expected = verify_equipment(response, plan)
                    compare_bytes(save.read_bytes(), plan.save)
                    responses.update(response[1])
                    if action == "swap":
                        with preserved(save):
                            replay, row["equipment"] = timed(port, EQUIPMENT)
                            check("equipment replay", ok(replay) == expected, True)
                        responses.update(replay[1])
                for key in ("activate", "swap", "equipment", "remove"):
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
            reject(port, save, REMOVE, steps["remove"].form, 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_equipment_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: outfit_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
