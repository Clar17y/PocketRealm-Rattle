"""Time paid Field Mouse encounters and separate read-only replays on Linux."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from bench import GROUPS, ROUNDS, WARMUPS
from compare import check, instance, request, unchanged
from hunt_compare import compare_bytes, encode
from lifecycle import HERO, NOW, REST, fixture, ok, preserved, receipt
from work_bench import skill, town
from work_compare import encode as workshop_save


@dataclass(frozen=True)
class Cycle:
    rev: int
    history: tuple
    fight_save: bytes
    rest_cost: int
    rest_save: bytes | None


def mouse(seed):
    """Independent projection for a full, unarmed level-one hero and a normal mouse."""
    def draw():
        nonlocal seed
        seed = (1_664_525 * seed + 1_013_904_223) % 2**32
        return seed / 2**32

    def strike(player):
        # Player accuracy clamps to the open-world minimum. Mouse accuracy
        # is eight against zero avoidance. Natural rolls skip the hit draw.
        chance = .25 if player else 1 / (1 + (3 / 8)**1.5)
        face = 1 + int(20 * draw())
        if face == 1 or (face != 20 and draw() >= chance):
            return 0
        raw = 1 + int(draw() * (5 if player else 3))
        hit = int(raw * .6) if player else raw
        if draw() < .05:
            hit = int(hit * 1.5)
        return max(1, int(hit * (1 - 1 / 101)) if player else hit)

    check("normal prefix", draw() * 156 < 100, True)
    initiative = seed
    first = int(20 * draw()) >= int(20 * draw())
    hp, enemy = 125, 8
    history = []
    for turn in range(1, 101):
        if not first:
            hp -= strike(False)
        if hp > 0:
            enemy = max(0, enemy - strike(True))
        if first and enemy:
            hp -= strike(False)
        history.append((turn, hp, enemy))
        if not enemy or hp <= 0:
            break
    check("mouse victory", hp > 0 and enemy == 0, True)
    drops = []
    for chance in (.5, .3):  # Rat Tail, Rat Pelt
        won = draw() < chance
        if won:
            draw()  # quantity, even for singleton ranges
        drops.append(int(won))
    return initiative, tuple(history), drops, seed


def schedule():
    """Prepare the initial PR2 and every expected commit without server observations."""
    state = town(dict(HERO, turns=64_000, hp=125, stamina=103, mana=53), 1)
    # Seed 7315 keeps all twenty mice unprefixed. No knockout or travel.
    state.update(zone=1, discovered_at=NOW - 60_000, seed=7315)
    for node in state["nodes"]:
        node["remaining"] = 80
    initial = workshop_save(state, "PR2")
    state["extra"] = [0] * 5
    state["records"] = [dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0] * 11)
                        for _ in range(11)]
    cycles = []
    for cycle in range(1, WARMUPS + ROUNDS + 1):
        rev = state["rev"]
        initiative, history, drops, seed = mouse(state["seed"])
        hp = history[-1][1]
        # Each round starts at the stamina cap (10.2 regenerated, 10 spent).
        # Four XP still rounds to four throughout. Only the final kill levels up.
        state.update(rev=rev + 1, turns=state["turns"] - 50, hp=hp, stamina=93, seed=seed,
                     character_xp=cycle, melee=skill(4 * cycle),
                     last=[NOW, 1, 0, 125, 103, 53, 1, 0, initiative, 0, 4, 1])
        state["records"][1]["mask"] = 1
        state["records"][1]["kills"][0] = cycle
        for slot, quantity in enumerate(drops):
            state["extra"][slot] += quantity
        fought = encode(state)
        cost, rested = 0, None
        if cycle < WARMUPS + ROUNDS:
            # Combined rest pays the larger of ceil(missing HP / 3) and ceil(10 / 5.3).
            cost = max((125 - hp + 2) // 3, 2)
            state.update(rev=rev + 2, hp=125, stamina=103, turns=state["turns"] - cost)
            rested = encode(state)
        cycles.append(Cycle(rev, history, fought, cost, rested))
    return initial, cycles


def verify_fight(response, plan):
    page = ok(response)
    check("fight revision", re.findall(r"<span>Save (\d+)</span>", page), [str(plan.rev + 1)])
    check("outcome", re.findall(r"<h1>(.*?)</h1>\s*<h2>(.*?)</h2>", page),
          [("Victory", "Field Mouse")])
    rows = re.findall(r"<summary>Round (\d+) <span>(\d+) HP · (\d+) HP</span></summary>", page)
    check("round history", tuple(tuple(map(int, row)) for row in rows), plan.history)


def timed(port, path, form=None):
    before = perf_counter_ns()
    response = request(port, path, form)
    return response, perf_counter_ns() - before


def replay(port, save, fight):
    with preserved(save):
        response, elapsed = timed(port, "/encounter")
        check("complete replay", response, fight)
    return response, elapsed


def group(binary, assets, number, initial, cycles):
    with fixture(initial) as save:
        previous = save.stat()
        start = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - start
            first = request(port, "/hunt")
            opened = perf_counter_ns() - start
            forms = re.findall(r'name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0"><input type="hidden" name="mob" value="(\d+)"',
                               ok(first))
            check("hunt choices", forms, [(str(cycles[0].rev), str(i)) for i in range(11)])
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), initial)
            responses, saves = sha256(first[1]), sha256(initial)
            samples = []
            rounds = rests = spent = 0
            for cycle, plan in enumerate(cycles, 1):
                fight, elapsed = timed(port, "/play/fight", dict(rev=plan.rev, mob=1))
                verify_fight(fight, plan)
                actual = save.read_bytes()
                compare_bytes(actual, plan.fight_save)
                saves.update(actual)
                responses.update(fight[1])
                rounds += len(plan.history)
                log, read = replay(port, save, fight)
                responses.update(log[1])
                if cycle > WARMUPS:
                    samples.append(dict(cycle=cycle, fight=elapsed, replay=read))
                if plan.rest_save is not None:
                    rest = request(port, REST, dict(rev=plan.rev + 1, pool=0, turns=50))
                    receipt(rest, plan.rev + 2, plan.rest_cost, int(plan.rest_save.split()[2]))
                    actual = save.read_bytes()
                    compare_bytes(actual, plan.rest_save)
                    saves.update(actual)
                    responses.update(rest[1])
                    rests += 1
                    spent += plan.rest_cost
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", status, re.M)[1])
            counts = dict(fights=cycle, replays=cycle, rounds=rounds, rests=rests, rest_turns=spent)
            return dict(process=number, ready_ns=ready, first_hunt_ns=opened, peak_kib=peak,
                        counts=counts, final_rev=plan.rev + 1, save_sha256=sha256(actual).hexdigest(),
                        saves_sha256=saves.hexdigest(), responses_sha256=responses.hexdigest(),
                        samples_ns=samples)


def measure(binary, assets):
    image = binary.read_bytes()
    verdict = Path(str(binary) + ".verdict")
    if verdict.read_bytes() != image or os.path.lexists(str(verdict) + ".axioms"):
        raise ValueError("Expected the checked application binary")
    digest = sha256(image).hexdigest()
    initial, cycles = schedule()
    groups = [group(binary, assets, i + 1, initial, cycles) for i in range(GROUPS)]
    check("executable", sha256(binary.read_bytes()).hexdigest(), digest)
    for key in ("save_sha256", "saves_sha256", "responses_sha256"):
        check(key, len({g[key] for g in groups}), 1)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: hunt_bench.py BINARY ASSETS_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=2))
