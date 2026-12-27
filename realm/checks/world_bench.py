"""Time paid departures, free returns and reads in private fixed-clock Linux games.

Run under the same external taskset as the other Desktop benchmarks.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from gear_compare import encode
from gear_restart import dressed
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, level
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from world_compare import TRACKS, prefix


HOME = 7
NAMES = {6: "Whispering Plains", HOME: "Thornwall", 8: "Haunted Marsh", 9: "Crystal Caverns"}
FARES = {6: 250, 8: 400, 9: 400}
# Both Forest Edge exits, both Deep Forest exits and all Thornwall neighbors.
KNOWN = sum(1 << i for i in (0, 1, 2, 3, 4, 6, 7, 8, 9))
PROGRESS = {2: 45_000, 6: 60_000}
TRAVEL = "/play/travel"


@dataclass(frozen=True)
class Page:
    rev: int
    turns: int
    zone: int
    previous: int
    fare: int
    save: bytes

    @property
    def form(self):
        return (("rev", self.rev - 1), ("destination", self.zone))


def schedule():
    """Project the complete PR9 + PR7 campaign before starting any server."""
    state = dressed()
    journal = state["journey"]
    journal.update(progress=30_000, exits=3)
    journal["summary"].update(tier=4, before=29_900, prior_exits=3, offered=100, spent=100)
    progress = tuple(PROGRESS.get(i, 0) for i in TRACKS)
    saves = sha256()

    def page(zone, previous, fare=0, trip=None):
        state.update(zone=int(zone != HOME), previous=int(zone == HOME))
        raw = prefix(zone, previous, HOME, KNOWN, progress=progress, trip=trip) + encode(state)
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        return Page(state["rev"], state["turns"], zone, previous, fare, raw)

    def travel(origin, target):
        # Only town departures and immediate returns. Neither rolls ambushes,
        # changes equipment, discovers new paths or advances the random seed.
        returning = target == origin.previous
        check("breadcrumb back to town", returning, target == HOME)
        fare = 0 if returning else FARES[target]
        before = PROGRESS.get(origin.zone, 0)
        trip = {"at": NOW, "from": origin.zone, "to": target, "end": target,
                "offered": fare, "spent": fare, "level": level(state["melee"]["xp"]), "tier": 0,
                "before": before, "after": before, "revealed": 0, "skill_xp": 0, "character_xp": 0,
                "lost": 0, "start_hp": state["hp"], "end_hp": state["hp"], "mask": 15,
                "drops": [], "events": []}
        state["turns"] -= fare
        state["rev"] += 1
        return page(target, origin.zone, fare, trip)

    start = home = page(HOME, 6)
    cycles = []
    for i in range(CYCLES):
        outward = travel(home, (8, 6)[i % 2])
        home = travel(outward, HOME)
        cycles.append({"outward": outward, "return": home})

    counts = dict(paid=CYCLES, free=CYCLES, maps=CYCLES, logs=CYCLES, spent=start.turns - home.turns)
    result = dict(counts=counts, final_rev=home.rev, final_turns=home.turns, final_gold=state["gold"],
                  final_seed=state["seed"], final_zone=home.zone, final_previous=home.previous,
                  final_home=HOME, final_known=KNOWN, save_sha256=sha256(home.save).hexdigest(),
                  saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_stats(response, plan):
    page = ok(response)
    check("save metadata", re.findall(r'<div class="meta"><span>([^<]+)</span><span>Save (\d+)</span>', page),
          [(NAMES[plan.zone], str(plan.rev))])
    check("turn bank", page.count(f"Turns · Free</small><strong>{plan.turns:,} <span>/ 64,800</span>"), 1)
    check("no extra receipt", 'role="status"' in page, False)
    return page


def verify_map(response, plan):
    page = verify_stats(response, plan)
    for text in ("<small>Home · Thornwall</small><h1>World map</h1>", "<b>9 / 11 known</b>",
                 "<b>Thornwall</b><span>You are here</span>", "<h2>Paths from Thornwall</h2>"):
        check(text, page.count(text), 1)
    check("known places", re.findall(r'<article id="place-(\d+)">', page),
          [str(i) for i in range(11) if KNOWN & (1 << i)])
    check("frontiers", re.findall(r'pin z(\d+) hidden-path', page), ["5", "10"])
    routes = []
    for target, fare in FARES.items():
        free = target == plan.previous
        price = "Free return" if free else f"{fare} turns"
        verb = "Return to" if free else "Travel to"
        routes.append((price, NAMES[target], str(plan.rev), str(target), f"{verb} {NAMES[target]}"))
    distant = [str(i) for i in range(11) if KNOWN & (1 << i) and i != HOME and i not in FARES]
    check("travel controls", page.count('action="/play/travel"'), len(routes) + len(distant))
    check("auto-travel destinations", re.findall(r'name="route" value="(\d+)"', page), distant)
    check("routes", re.findall(
        r'<small>Travel · ([^<]+)</small><h3>([^<]+)</h3><p>Safe passage</p></div>'
        r'<form method="post" action="/play/travel">\s*'
        r'<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0"><input type="hidden" name="destination" value="(\d+)">\s*'
        r'<button>([^<]+)</button></form>', page), routes)


def verify_log(response, plan):
    # WorldTravel renders the trip itself as the receipt, without a flash notice.
    page = verify_stats(response, plan)
    origin, target = NAMES[plan.previous], NAMES[plan.zone]
    receipt = (f"<small>{target} · Travel log</small><h1>Arrived at {target}</h1>"
               f"<h2>{origin} → {target}</h2>")
    if not plan.fare:
        receipt += "<p>Free travel · No ambushes</p>"
    receipt += (f"<p>{plan.fare} turns spent of {plan.fare} offered · Health 130 → 130 HP<br>"
                f"Ended at {target} · Melee level 100</p>"
                '<div class="notice">+0 Melee XP · +0 character XP</div>')
    check("travel receipt", page.count(receipt), 1)
    check("paid quiet trip", page.count("<p>No encounters or discoveries this time.</p>"), int(plan.fare > 0))
    check("no ambushes", "<h2>Along the route</h2>" in page, False)


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start.save) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, "/map")
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_map(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            for cycle, steps in enumerate(cycles, 1):
                row = dict(cycle=cycle)
                for action, read in (("outward", "travel-log"), ("return", "map")):
                    plan = steps[action]
                    response, row[action] = timed(port, TRAVEL, plan.form)
                    verify_log(response, plan)
                    compare_bytes(save.read_bytes(), plan.save)
                    responses.update(response[1])
                    with preserved(save):
                        view, row[read] = timed(port, "/" + read)
                        if read == "travel-log":
                            check("replayed receipt", view, response)
                        else:
                            verify_map(view, plan)
                    responses.update(view[1])
                if cycle > WARMUPS:
                    samples.append(row)
            duration = perf_counter_ns() - before
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # The original departure is legal and paid again except for its
            # stale revision. Exclude rejection and teardown from timings.
            reject(port, save, TRAVEL, cycles[0]["outward"].form, 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_map_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: world_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
