"""Time character allocations and read-only character pages in private Linux games."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from field_compare import encode
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, level
from journey_compare import LIMIT
from lifecycle import HERO, NOW, fixture, ok, preserved, reject
from work_bench import town


PLAY = "/play/allocate"
CHARACTER = "/character"
NAMES = ("Vitality", "Strength", "Dexterity", "Intelligence", "Luck", "Evasion")
XP = 90_000


@dataclass(frozen=True)
class Page:
    rev: int
    balance: int
    stats: tuple
    save: bytes


@dataclass(frozen=True)
class Allocation(Page):
    attribute: int
    points: int

    @property
    def form(self):
        return (("rev", self.rev - 1), ("attribute", self.attribute), ("points", self.points))


def schedule():
    """Project the level-30 PR2 and every PR11 before launching any server."""
    hero = dict(HERO, turn_at=NOW-100, hp_at=NOW-7000, stamina_at=NOW-200, mana_at=NOW-300)
    state = town(hero, 37)
    state.update(character_xp=XP, attributes=level(XP)-1)
    stats = [5, 0, 0, 0, 0, 0]
    saves = sha256()

    def snapshot():
        raw = encode(state)
        if stats != [5, 0, 0, 0, 0, 0]:
            # No historical battles or trips, hence a zero profile mask.
            raw = ("PR11 " + " ".join(map(str, stats)) + " 0 ").encode("ascii") + raw
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        return state["rev"], state["attributes"], tuple(stats), raw

    start = Page(*snapshot())
    cycles = []
    for i in range(CYCLES):
        attribute = i % len(NAMES)
        # Three larger spends exercise batch receipts and cross ten Evasion.
        points = 4 if attribute == 5 else 1
        check("affordable allocation", points <= state["attributes"], True)
        stats[attribute] += points
        state["attributes"] -= points
        state["rev"] += 1
        plan = Allocation(*snapshot(), attribute, points)
        cycles.append(dict(allocate=plan))

    check("exhausted balance", plan.balance, 0)
    result = dict(counts=dict(allocations=CYCLES, reads=CYCLES, spent=start.balance),
                  final_rev=plan.rev, final_turns=state["turns"], final_attributes=plan.balance,
                  final_stats=list(plan.stats), save_sha256=sha256(plan.save).hexdigest(),
                  saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_character(response, plan, *, paid=False):
    """Check the projected page and return the exact body expected on refresh."""
    page = ok(response)
    if paid:
        name = NAMES[plan.attribute]
        receipt = (f'<div class="notice" role="status">Saved · +{plan.points} {name} · '
                   f'New total {plan.stats[plan.attribute]} · {plan.balance} unspent</div>')
        check("allocation receipt", page.count(receipt), 1)
        page = page.replace(receipt, "")
    check("unexpected receipt", 'role="status"' in page, False)
    vitality, strength, _, _, _, evasion = plan.stats
    # The same seven seconds of passive HP are repriced at each new vitality.
    hp = HERO["hp"] + int(7 * (0.4 + 0.04 * vitality))
    cap = 100 + 5 * vitality
    plural = "" if plan.balance == 1 else "s"
    for phrase in ("<h1>Character</h1>", "<small>Adventurer · Level 30</small>",
                   f"<b>{XP:,} character XP · {plan.balance} attribute point{plural} unspent</b>",
                   f'<div class="meta"><span>Millbrook</span><span>Save {plan.rev}</span>',
                   f'Turns · Free</small><strong>{HERO["turns"]:,} <span>/ 64,800</span>',
                   f"<b>{hp} / {cap} HP</b>", f"Attack <b>{1+strength}</b>",
                   f"Accuracy <b>{strength}</b>", f"Avoidance <b>{evasion}</b>",
                   f"Speed <b>{evasion//10}</b>"):
        check(phrase, page.count(phrase), 1)
    check("resource pools", re.findall(r"<b>(\d+) <span>/ (\d+)</span></b>", page),
          [(str(hp), str(cap)), ("18", "103"), ("5", "53")])
    check("attribute totals", re.findall(r"<h3>([^<]+)</h3><strong>(\d+)</strong>", page),
          [(name, str(value)) for name, value in zip(NAMES, plan.stats)])
    choices = NAMES if plan.balance else ()
    check("allocation forms", page.count(f'action="{PLAY}"'), len(choices))
    check("allocation controls", re.findall(
        r'name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0"><input type="hidden" name="attribute" value="(\d+)">\s*'
        r'<label>Points to spend on (\w+)<select name="points" required>', page),
        [(str(plan.rev), str(i), name) for i, name in enumerate(choices)])
    check("spend options", re.findall(r'<option value="(\d+)">([^<]+)</option>', page),
          [(str(n), f"{n} point{'s' if n > 1 else ''} → {plan.stats[i]+n} {name}")
           for i, name in enumerate(choices) for n in range(1, plan.balance+1)])
    return page


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start.save) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, CHARACTER)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_character(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            for cycle, steps in enumerate(cycles, 1):
                plan = steps["allocate"]
                response, paid = timed(port, PLAY, plan.form)
                expected = verify_character(response, plan, paid=True)
                compare_bytes(save.read_bytes(), plan.save)
                with preserved(save):
                    replay, read = timed(port, CHARACTER)
                    check("character replay", ok(replay) == expected, True)
                check("positive request times", paid > 0 and read > 0, True)
                responses.update(response[1])
                responses.update(replay[1])
                if cycle > WARMUPS:
                    samples.append(dict(cycle=cycle, allocate=paid, character=read))
            duration = perf_counter_ns() - before
            check("elapsed time", duration > opened + sum(r["allocate"] + r["character"] for r in samples), True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Replaying the last spend is stale even though the balance is now zero.
            reject(port, save, PLAY, plan.form, 409, "STALE_FORM")
            reject(port, save, PLAY, dict(plan.form, rev=plan.rev), 400, "INSUFFICIENT_ATTRIBUTE_POINTS")
            return dict(process=number, ready_ns=ready, first_character_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: attribute_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
