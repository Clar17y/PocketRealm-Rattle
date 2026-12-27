"""Time the Forest Edge to ingot cycle with a private Linux game per process."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from bench import GROUPS, ROUNDS, WARMUPS
from compare import check, encode, instance, request
from field_bench import RECOVERED
from lifecycle import HERO, NOW, RECOVER, fixture, ok, receipt
from work_compare import encode as work_save


def skill(xp=0, at=NOW):
    # These trips cross level two (80 XP), never level three (270 XP).
    return dict(xp=xp, window=xp, reset_at=at, points=int(xp >= 80))


def town(hero, rev):
    return dict(hero, rev=rev, bout=[0] * 5, zone=0, previous=0, discovered_at=0,
                seed=12345, gold=0, character_xp=0, attributes=0, stock=[0] * 6,
                nodes=[dict(remaining=0, decayed=0) for _ in range(3)],
                skills=[skill() for _ in range(3)], goods=[0] * 7, work=[skill(), skill()])


def schedule():
    """Project all five receipts and complete saves before timing each trip."""
    state = town(RECOVERED, 1)
    version = "PR2"

    def step(phase, action, message, **controls):
        form = dict(rev=state["rev"], **controls)
        state["rev"] += 1
        return phase, "/play/" + action, form, message, work_save(state, version)

    for cycle in range(1, WARMUPS + ROUNDS + 1):
        state.update(zone=1, previous=0)
        fare = "Free travel"
        if cycle == 1:
            state.update(discovered_at=NOW, turns=state["turns"] - 50)
            for node in state["nodes"]:
                node["remaining"] = 80
            fare = f"Spent 50 turns · {state['turns']:,} remaining"
        outward = step("outward", "travel", f"Arrived at Forest Edge · {fare}", destination=1)

        # Two actions still yield floor(2 * 1.1) at level two. Window penalties
        # round away for both skills throughout this twenty-trip schedule.
        chance = 0.03 + 0.005 * state["skills"][0]["points"]
        gems = 0
        for _ in range(2):
            state["seed"] = (state["seed"] * 1_664_525 + 1_013_904_223) % 2**32
            gems += state["seed"] / 2**32 < chance
        state["nodes"][0]["remaining"] -= 2
        state["stock"][0] += 2
        state["stock"][3] += gems
        state["turns"] -= 60
        state["skills"][0] = skill(10 * cycle)
        state["character_xp"] += 3
        loot = "2 × Copper Ore" + (f" · {gems} × Rough Ruby" if gems else "")
        gather = step("gather", "gather", f"Gathered {loot} · {state['nodes'][0]['remaining']} left at this spot · +10 Mining XP · +3 character XP"
                      f" · Spent 60 turns · {state['turns']:,} remaining", node=0, turns=60)

        state.update(zone=0, previous=1)
        back = step("return", "travel", "Arrived at Millbrook · Free travel", destination=0)
        version = "PR3"
        state["stock"][0] -= 2
        state["goods"][0] += 1
        state["turns"] -= 5
        state["work"][0] = skill(8 * cycle)
        state["character_xp"] += 2
        state["attributes"] = int(state["character_xp"] >= 80)
        craft = step("craft", "craft", "Crafted 1 × Copper Ingot · +8 Refining XP · +2 character XP"
                     f" · Spent 5 turns · {state['turns']:,} remaining", recipe=0, quantity=1)
        state["goods"][0] -= 1
        state["gold"] += 1
        sale = step("sell-goods", "sell-goods", "Sold 1 × Copper Ingot · +1 gold", item=0, quantity=1)
        yield cycle, (outward, gather, back, craft, sale)


def verify_receipt(response, revision, message):
    page = ok(response)
    check("receipt", re.findall(r'<div class="notice" role="status">(.*?)</div>', page),
          ["Saved · " + message])
    check("revision", re.findall(r"<span>Save ([0-9]+)</span>", page), [str(revision)])


def group(binary, assets, number):
    with fixture() as save:
        start = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - start
            first = request(port, "/")
            home = perf_counter_ns() - start
            check("town", "<h1>Millbrook</h1>" in ok(first), True)
            fallen = dict(HERO, turns=86_400, hp=0, recovery=125)
            check("new PR2", save.read_bytes(), encode(0, fallen, epoch=NOW))
            recovered = request(port, RECOVER, {"rev": 0})
            receipt(recovered, 1, 125, RECOVERED["turns"])
            check("recovery", save.read_bytes(), encode(1, RECOVERED, epoch=NOW))

            samples = []
            responses = sha256(first[1])
            responses.update(recovered[1])
            for cycle, steps in schedule():
                row = dict(cycle=cycle)
                for phase, path, form, message, expected in steps:
                    before = perf_counter_ns()
                    response = request(port, path, form)
                    row[phase] = perf_counter_ns() - before
                    revision = form["rev"] + 1
                    verify_receipt(response, revision, message)
                    actual = save.read_bytes()
                    check(f"{phase} save {revision}", actual, expected)
                    responses.update(response[1])
                if cycle > WARMUPS:
                    samples.append(row)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", status, re.M)[1])
            return dict(process=number, ready_ns=ready, first_home_ns=home, peak_kib=peak,
                        final_rev=revision, save_sha256=sha256(actual).hexdigest(),
                        responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    image = binary.read_bytes()
    verdict = Path(str(binary) + ".verdict")
    if verdict.read_bytes() != image or os.path.lexists(str(verdict) + ".axioms"):
        raise ValueError("Expected the checked application binary")
    digest = sha256(image).hexdigest()
    groups = [group(binary, assets, i + 1) for i in range(GROUPS)]
    check("executable", sha256(binary.read_bytes()).hexdigest(), digest)
    for key in ("save_sha256", "responses_sha256"):
        check(key, len({g[key] for g in groups}), 1)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: work_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=2))
