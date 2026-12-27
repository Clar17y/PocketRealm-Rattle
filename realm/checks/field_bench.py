"""Time one Forest Edge trip at a time. Run with python3 -B field_bench.py BINARY ASSET_DIR."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from bench import GROUPS, ROUNDS, WARMUPS
from compare import check, encode, instance, request
from field_compare import encode as field_save
from lifecycle import HERO, NOW, RECOVER, fixture, ok, receipt

NODES = (("Copper Ore", "Mining", "Rough Ruby"), ("Oak Log", "Woodcutting", "Tree Resin"),
         ("Forest Sage", "Foraging", "Raw Amber"))
RECOVERED = dict(HERO, turns=64_675, hp=31)


def schedule():
    """Project each committed PR2 and receipt at the fixed clock, starting after recovery."""
    state = dict(RECOVERED, rev=1, bout=[0] * 5, zone=0, previous=0, discovered_at=0,
                 seed=12345, gold=0, character_xp=0, attributes=0, stock=[0] * 6,
                 nodes=[dict(remaining=80, decayed=0) for _ in NODES],
                 skills=[dict(xp=0, window=0, reset_at=NOW, points=0) for _ in NODES])

    def step(mode, action, message, **controls):
        form = dict(rev=state["rev"], **controls)
        state["rev"] += 1
        return mode, "/play/" + action, form, message, field_save(state)

    for i in range(WARMUPS + ROUNDS):
        node = i % len(NODES)
        material, skill, bonus = NODES[node]
        state.update(zone=1, previous=0, discovered_at=NOW)
        fare = "Free travel"
        if i == 0:
            state["turns"] -= 50
            fare = f"Spent 50 turns · {state['turns']:,} remaining"
        outward = step("outward", "travel", f"Arrived at Forest Edge · {fare}", destination=1)

        # At most seven batches per skill. All stay at level one and round to five XP.
        state["turns"] -= 30
        state["nodes"][node]["remaining"] -= 1
        state["skills"][node]["xp"] += 5
        state["skills"][node]["window"] += 5
        state["character_xp"] += 1
        state["stock"][node] += 1
        state["seed"] = (state["seed"] * 1_664_525 + 1_013_904_223) % 2**32
        loot = f"1 × {material}"
        if state["seed"] / 2**32 < 0.03:
            state["stock"][node + 3] += 1
            loot += f" · 1 × {bonus}"
        gather = step("gather", "gather", f"Gathered {loot} · {state['nodes'][node]['remaining']} left at this spot · +5 {skill} XP · +1 character XP"
                      f" · Spent 30 turns · {state['turns']:,} remaining", node=node, turns=30)

        state.update(zone=0, previous=1)
        back = step("return", "travel", "Arrived at Millbrook · Free travel", destination=0)
        state["stock"][node] -= 1
        state["gold"] += 1
        sell = step("sell", "sell", f"Sold 1 × {material} · +1 gold", item=node, quantity=1)
        yield i + 1, node, (outward, gather, back, sell)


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
            receipt(request(port, RECOVER, {"rev": 0}), 1, 125, 64_675)
            check("recovery", save.read_bytes(), encode(1, RECOVERED, epoch=NOW))

            samples = []
            responses = sha256()
            for cycle, node, steps in schedule():
                row = dict(cycle=cycle, node=node)
                for mode, path, form, message, expected in steps:
                    before = perf_counter_ns()
                    response = request(port, path, form)
                    row[mode] = perf_counter_ns() - before
                    page = ok(response)
                    revision = form["rev"] + 1
                    check(mode, f'<div class="notice" role="status">Saved · {message}</div>' in page, True)
                    check("revision", f"<span>Save {revision}</span>" in page, True)
                    actual = save.read_bytes()
                    check(f"{mode} save {revision}", actual, expected)
                    responses.update(response[1])
                if cycle > WARMUPS:
                    samples.append(row)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", status, re.M)[1])
            return dict(process=number, ready_ns=ready, first_home_ns=home, peak_kib=peak,
                        final_rev=revision, save_sha256=sha256(actual).hexdigest(),
                        responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = sha256(binary.read_bytes()).hexdigest()
    verdict = Path(str(binary) + ".verdict")
    if verdict.read_bytes() != binary.read_bytes() or os.path.lexists(str(verdict) + ".axioms"):
        raise ValueError("Expected the checked application binary")
    groups = [group(binary, assets, i + 1) for i in range(GROUPS)]
    check("executable", sha256(binary.read_bytes()).hexdigest(), digest)
    for key in ("save_sha256", "responses_sha256"):
        check(key, len({g[key] for g in groups}), 1)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: field_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=2))
