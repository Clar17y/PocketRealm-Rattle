"""Replay offline PR9 service projections against private fixed-clock Linux games.

Run with BINARY ASSET_DIR or --reference-only. The latter builds every input
and expected save without starting a server. The pinned Git fixture is game/.

The original components supply route decisions, rolls, combat, loot, XP
calculations, discovery and harvesting. Local projections cover unsigned
save fields, sightings/injuries, fixed-clock bank and inventory accounting,
form revisions and error mapping. All grants fit. No overflow, equipment,
potions, premium, shared events, persisted-enemy retries or clock advances.
"""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from compare import ROOT, canonical, check, request
from gear_restart import supplies
from hunt_compare import compare_bytes
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, reject
from pack_restart import packed
from upgrade import resume

TRACKS = (2, 3, 4, 5, 6, 8, 9, 10)
BASE = 100_000_000
TRIP = ("at", "from", "to", "end", "offered", "spent", "level", "tier", "before", "after",
        "revealed", "skill_xp", "character_xp", "lost", "start_hp", "end_hp")
EVENTS = ("", "combat", "resource", "site", "cache", "exit", "local")
RESULTS = ("", "victory", "knockout", "wounded_escape", "clean_escape")


def trip_fields(log):
    if log is None:
        yield 0
        return
    for key in TRIP:
        yield log[key]
    yield log.get("mask", 0)
    yield len(log["drops"])
    for key, quantity in log["drops"]:
        yield key
        yield quantity
    yield len(log["events"])
    for event in log["events"]:
        check("event width", len(event), (0, 8, 5, 6, 3, 3, 3)[event[0]])
        yield from event


def prefix(zone, previous, home, known, *, progress=(0,)*8, next_id=3, recent=0,
           goods=(), entries=(), spots=(), sites=(), hunt=None, trip=None, journey=None):
    """Return PR9 through its trailing space. Append any packed PR5..PR8 bytes.

    Progress follows TRACKS. Supply wire rows (including IDs, excluding table
    counts), the 13 hunt words, and trip dictionaries with drops and events.
    """
    check("remote tracks", len(progress), len(TRACKS))
    values = [zone, previous, home, known, *progress, next_id, recent]
    for table in (goods, entries, spots, sites):
        values.append(len(table))
        for row in table:
            values.extend(row)
    if hunt is not None:
        check("hunt width", len(hunt), 13)
    values.extend(hunt if hunt is not None else [0])
    values.extend(trip_fields(trip))
    values.extend(trip_fields(journey))
    if any(type(v) is not int or not 0 <= v < 2**64 for v in values):
        raise ValueError("expected unsigned PR9 fields")
    return b"PR9 " + " ".join(map(str, values)).encode("ascii") + b" "


def encode(s):
    """Project a sparse service snapshot onto the existing PR5 fixture."""
    old = supplies()
    old.update({key: s[key] for key in ("rev", "seed", "turns", "hp", "stamina", "mana", "recovery",
                                        "gold", "character_xp", "attributes", "melee", "skills")})
    old["zone"] = int(s["zone"] not in (0, 7))
    old["previous"] = 2 if s["previous"] == 11 else 1 - old["zone"]
    old["goods"] = [0]*7
    # Quiet tier-three Forest Edge history. Its progress and known paths
    # survive every campaign, including travel ambushes with local species.
    exits = (s["known"] >> 2) & 3
    j = old["journey"]
    check("Forest Edge progress", s["tracks"][1], 20_000)
    j.update(progress=20_000, exits=exits, next_id=3, gear=[0]*20, sites=[], events=[])
    j["summary"].update(tier=3, before=19_900, prior_exits=exits)

    goods, entries = [], []
    for key, n in s["stock"].items():
        k = int(key)
        if k >= BASE:
            goods.append([k - BASE, n, 0])
        elif 19 <= k <= 38:
            j["gear"][k - 19] = n
        elif 14 <= k <= 18:
            old["extra"][k - 14] = n
        elif 7 <= k <= 13:
            old["goods"][k - 7] = n
        elif 1 <= k <= 6:
            old["stock"][k - 1] = n
        else:
            raise ValueError(f"unknown cargo key {k}")
    for key, row in s["entries"].items():
        mob = int(key)
        if mob < 11:
            old["records"][mob] = row
        else:
            entries.append([mob, row["hp"], row["maximum"], row["damaged_at"], row["mask"], *row["kills"]])
    inner = packed(old)
    if s["legacy"]:
        return inner
    return prefix(s["zone"], s["previous"], s["home"], s["known"],
                  progress=[s["tracks"][z] for z in TRACKS], next_id=s["next_id"], recent=s["recent"],
                  goods=sorted(goods), entries=sorted(entries), spots=s["spots"], sites=s["sites"],
                  hunt=s.get("hunt"), trip=s.get("trip"), journey=s.get("journey")) + inner


def record(counts, action, state):
    counts["accepted"][action] += 1
    counts["locations"][state["zone"]] += 1
    if action not in ("travel", "explore"):
        return
    travel = action == "travel"
    t = state["trip" if travel else "journey"]
    if travel:
        counts["routes"]["paid" if t["offered"] else "free"] += 1
        counts["routes"]["multiple_ambushes"] += int(len(t["events"]) > 1)
    if t["spent"] < t["offered"]:
        counts["refunds"][action] += 1
    for event in t["events"]:
        counts["events"][EVENTS[event[0]]] += 1
        if event[0] == 1:
            counts[action][RESULTS[event[5]]] += 1
            if travel and event[5] != 1 and t["skill_xp"] and t["drops"]:
                counts["routes"]["abort_with_rewards"] += 1


def prepare(oracle):
    """Finish both sides of the transcript before contacting any server."""
    check("epoch", oracle["epoch"], NOW)
    counts = {k: Counter() for k in ("accepted", "refused", "locations", "routes", "refunds",
                                      "travel", "explore", "events")}
    inputs, outputs = sha256(), sha256()
    games = []
    free, paid = set(), set()
    for game in oracle["games"]:
        initial = game["initial"]
        rev = initial["rev"]
        expected = raw = encode(initial)
        inputs.update(raw)
        steps = []
        for i, step in enumerate(game["steps"]):
            action, form, code = step["action"], step["form"], step["code"]
            check("form revision", form["rev"], rev - int(code == "STALE_FORM"))
            inputs.update(canonical([action, form]).encode("ascii"))
            if code:
                check("refused state", step["stored"], None)
                counts["refused"][code] += 1
            else:
                rev += 1
                state = step["stored"]
                check("accepted revision", state["rev"], rev)
                expected = encode(state)
                check("PR9 publication", expected.startswith(b"PR9 ") and len(expected) <= LIMIT, True)
                record(counts, action, state)
                if i == 0 and action == "travel":
                    t = state["trip"]
                    (paid if t["offered"] else free).add((t["from"], t["to"]))
            status = 409 if code == "STALE_FORM" else 400 if code else 200
            outputs.update(canonical([status, code]).encode("ascii"))
            outputs.update(expected)
            path = "/play/gather-world" if action == "gather" else "/play/" + action
            steps.append((path, form, status, code, expected))
        games.append((game["group"], raw, steps))
    total = sum(len(steps) for _, _, steps in games)
    check("submissions", total, oracle["submissions"])
    check("minimum campaigns", len(games) > 100, True)
    check("free directions", len(free), 20)
    check("paid directions", paid, {(a, b) for a, b in free if a not in (4, 5, 9, 10)})
    check("zones", set(counts["locations"]), set(range(11)))
    check("travel outcomes", set(counts["travel"]), set(RESULTS[1:]))
    check("event kinds", set(counts["events"]), set(EVENTS[1:]))
    check("abort after grants", counts["routes"]["abort_with_rewards"] > 0, True)
    check("refund coverage", set(counts["refunds"]), {"travel", "explore"})
    summary = dict(revision=oracle["revision"], games=len(games), submissions=total,
                   free_edges=len(free), paid_edges=len(paid), hits=oracle["hits"], **counts,
                   input_sha256=inputs.hexdigest(), output_sha256=outputs.hexdigest())
    return games, summary


def replay(binary, assets, raw, steps):
    with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
        for i, (path, form, status, code, expected) in enumerate(steps, 1):
            try:
                if code:
                    reject(port, save, path, form, status, code)
                else:
                    ok(request(port, path, form))
                compare_bytes(save.read_bytes(), expected)
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"step {i} {path} {form} ({code or 'success'}) {exc}") from exc


def compare(binary=None, assets=None):
    env = {"PATH": os.environ["PATH"]}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    result = subprocess.run(["node", "realm/checks/world-reference.mjs"], cwd=ROOT, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=True, timeout=120)
    games, summary = prepare(json.loads(result.stdout))
    if binary is not None:
        for group, raw, steps in games:
            try:
                replay(binary, assets, raw, steps)
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"{group} {exc}") from exc
    return dict(summary, replayed=binary is not None)


if __name__ == "__main__":
    if sys.argv[1:] == ["--reference-only"]:
        print(canonical(compare()))
    elif len(sys.argv) == 3:
        print(canonical(compare(*(Path(v).resolve() for v in sys.argv[1:]))))
    else:
        sys.exit("usage: world_compare.py BINARY ASSET_DIR | --reference-only")
