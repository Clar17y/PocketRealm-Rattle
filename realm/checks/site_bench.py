"""Time automatic site clears and read-only room logs in private Linux games."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, word
from lifecycle import HERO, NOW, fixture, ok, preserved
from site_compare import encode
from work_bench import town


@dataclass(frozen=True)
class Cycle:
    rev: int
    site: int
    hp: int
    damage: int
    drop: str
    special: str
    save: bytes


def mice(seed, known):
    """Project just this seed's two one-hit kills and common Vermin chest."""
    def draw():
        nonlocal seed
        seed = word(seed)
        return seed / 2**32

    def strike():
        # Accuracy 50 against 2 evasion caps at 95%. Even a noncritical
        # minimum Light Attack (21 raw) exceeds 8 HP after mitigation.
        check("first target hit", draw() < .95, True)
        draw()  # damage
        draw()  # critical

    strike()
    damage = 1 + int(3 * draw()) if draw() < 1 / (1 + (3 / 8)**1.5) else 0
    strike()
    # Common material pool is empty. Only the signature is granted.
    draw()  # material budget
    tail = draw() * (.7 + .6) <= .7
    quantity = (3 if tail else 2) + int(3 * draw())
    recipe, second = draw(), draw()
    learned = not known and recipe < .004 * 1.5
    gear = not learned and second < .01 * 1.5
    if gear:
        draw()  # gear template
        draw()  # singleton row
        draw()  # singleton quantity
    return seed, damage, int(not tail), quantity, int(learned), int(gear)


def initial():
    state = town(dict(HERO, turns=64_000, carry=51, hp=125, stamina=202, mana=53), 37)
    state.update(zone=1, discovered_at=NOW - 60_000, seed=1035, gold=119,
                 character_xp=192, attributes=1, extra=[0] * 5, last=[0] * 12,
                 melee=dict(xp=1_000_000, window=0, reset_at=NOW, points=99),
                 records=[dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0] * 11)
                          for _ in range(11)])
    for node in state["nodes"]:
        node["remaining"] = 80
    sites = [dict(id=i, at=NOW, family=0, size=0, count=2, slots=[1, 0, 0, 1] * 2,
                  killed=0, decayed=0, automatic=0) for i in range(3, 3 + CYCLES)]
    # Clear the newest discovery first. Its event must outlive the listing.
    summary = dict(at=NOW, offered=100, spent=100, tier=1, before=5300, prior_exits=0,
                   skill_xp=0, character_xp=0, lost=0, start_hp=125, end_hp=125)
    state["journey"] = dict(progress=5400, exits=0, next_id=3 + CYCLES, gear=[0] * 20, nodes=[],
                            sites=sites, summary=summary, drops=[0] * 12,
                            events=[[42, 2, sites[-1]["id"], 0, 0, 2, 0, 0]])
    return state


def schedule():
    """Construct the PR5 and every expected PR6 before contacting a server."""
    state = initial()
    start = encode(state)
    journal = state["journey"]
    saves = sha256(start)
    cycles = []
    known = 0
    while journal["sites"]:
        site = journal["sites"].pop()["id"]
        rev, hp, seed = state["rev"], state["hp"], state["seed"]
        end, damage, stack, qty, learned, gear = mice(seed, known)
        check("survival", hp > damage, True)
        # Two 4 XP mice round to 8 throughout this window. Character gains
        # floor(8 * .3) per room. Neither level changes. Both pools stay full.
        log = [NOW, site, 1, 1, hp, 202, 53, 100, seed, state["gold"], 2,
               *([1, 0, 0] * 2), *([0] * 9), 1, 1, 0, known, 8, 2]
        known |= learned
        state.update(rev=rev + 1, hp=hp - damage, turns=state["turns"] - 100, seed=end,
                     roomLog=log, recipes=known, character_xp=state["character_xp"] + 2)
        state["melee"]["xp"] += 8
        state["melee"]["window"] += 8
        state["extra"][stack] += qty
        journal["gear"][0] += gear  # common Rat Hide Gloves
        raw = encode(state)
        saves.update(raw)
        drop = f"{qty} × " + ("Rat Tail", "Rat Pelt")[stack]
        special = "Recipe learned" if learned else "Common" if gear else ""
        cycles.append(Cycle(rev, site, hp, damage, drop, special, raw))
    counts = dict(rooms=CYCLES, replays=CYCLES, cleared=CYCLES, spent=100 * CYCLES,
                  kills=2 * CYCLES, rounds=2 * CYCLES, skill_xp=8 * CYCLES, character_xp=2 * CYCLES,
                  tails=state["extra"][0], pelts=state["extra"][1], recipes=known, gear=journal["gear"][0])
    result = dict(counts=counts, final_rev=state["rev"], final_turns=state["turns"], final_hp=state["hp"],
                  final_seed=state["seed"], final_sites=len(journal["sites"]), save_sha256=sha256(raw).hexdigest(),
                  saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_page(response, plan):
    page = ok(response)
    check("revision", re.findall(r"\bSave (\d+)\b", page), [str(plan.rev + 1)])
    for value in ("Site cleared", f"Site #{plan.site} · Room 1 of 1", "2 rounds", "Spent 100 turns",
                  "+8 Melee XP", "+2 character XP", f"Your HP {plan.hp} → {plan.hp - plan.damage}", plan.drop):
        check(value, bool(re.search(r"(?<!\d)" + re.escape(value) + r"(?!\d)", page)), True)
    check("gloves", "Rat Hide Gloves" in page, bool(plan.special))
    if plan.special:
        check("chest award", plan.special in page, True)


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, "/sites")
            opened = perf_counter_ns() - before
            page = ok(first)
            check("sites revision", re.findall(r"\bSave (\d+)\b", page), [str(cycles[0].rev)])
            check("discovered sites", re.findall(r"Discovered sites · (\d+)", page), [str(CYCLES)])
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start)
            responses = sha256(first[1])
            for cycle, plan in enumerate(cycles, 1):
                form = dict(rev=plan.rev, site=plan.site)
                response, elapsed = timed(port, "/play/room", form)
                verify_page(response, plan)
                compare_bytes(save.read_bytes(), plan.save)
                with preserved(save):
                    log, read = timed(port, "/room-log")
                    check("complete replay", log, response)
                responses.update(response[1])
                responses.update(log[1])
                if cycle > WARMUPS:
                    samples.append(dict(cycle=cycle, room=elapsed, replay=read))
            duration = perf_counter_ns() - before
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", status, re.M)[1])
            return dict(process=number, ready_ns=ready, first_sites_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: site_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
