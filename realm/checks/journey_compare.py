"""Replay fixed-clock service projections against a private loopback game.

The oracle runs first without a binary argument. HTTP, revision checks, save
encoding, atomic refusal and the 64 KiB file limit are local contracts.
"""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import zip_longest
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from compare import ROOT, canonical, check, request, server, unchanged
from hunt_compare import before_history, encode as hunt_save
from lifecycle import fixture, ok, preserved, reject


SUMMARY = ("at", "offered", "spent", "tier", "before", "prior_exits", "skill_xp",
           "character_xp", "lost", "start_hp", "end_hp")
KINDS = (None, "ambush", "site", "resource", "cache", "exit", "event")
RESULTS = (None, "victory", "knockout", "wounded_escape", "clean_escape")
LIMIT = 65536


def journal(j):
    """Yield wire fields with names for first-difference diagnostics."""
    for key in ("progress", "exits", "next_id"):
        yield key, j[key]
    check("gear counts", len(j["gear"]), 20)
    for i, count in enumerate(j["gear"]):
        yield f"gear[{1 + i // 5}].rarity[{1 + i % 5}]", count
    yield "node count", len(j["nodes"])
    for i, node in enumerate(j["nodes"]):
        check("node fields", len(node), 5)
        for name, value in zip(("id", "kind", "at", "remaining", "decayed"), node):
            yield f"node[{i}].{name}", value
    yield "site count", len(j["sites"])
    for i, site in enumerate(j["sites"]):
        for key in ("id", "at", "family", "size", "count"):
            yield f"site[{i}].{key}", site[key]
        check("slot fields", len(site["slots"]), 4 * site["count"])
        for k, value in enumerate(site["slots"]):
            name = ("mob", "role", "prefix", "room")[k % 4]
            yield f"site[{i}].slot[{k // 4}].{name}", value
    for key in SUMMARY:
        yield "summary." + key, j["summary"][key]
    check("drop counts", len(j["drops"]), 12)
    for i, amount in enumerate(j["drops"]):
        yield f"drops[{i}]", amount
    yield "event count", len(j["events"])
    for i, event in enumerate(j["events"]):
        check("event fields", len(event), 8)
        for name, value in zip(("turn", "kind", "a", "b", "c", "d", "e", "f"), event):
            yield f"event[{i}] {KINDS[event[1]]}.{name}", value


def encode(state):
    base = hunt_save(state)
    if "journey" not in state:
        return base
    tag, *fields = base.split()
    check("hunt prefix", (tag, len(fields)), (b"PR4", 249))
    for name, value in journal(state["journey"]):
        if type(value) is not int or value < 0:
            raise ValueError(f"{name} must be an unsigned integer, got {value!r}")
        fields.append(str(value).encode("ascii"))
    return b"PR5 " + b" ".join(fields) + b"\n"


def compare_bytes(actual, expected, state):
    if actual == expected:
        return
    for i, (got, want) in enumerate(zip_longest(actual.split(), expected.split()), -1):
        if got == want:
            continue
        label = "tag" if i < 0 else f"field {i}"
        if 72 <= i < 237:
            mob, offset = divmod(i - 72, 15)
            key = ("hp", "maximum", "damaged_at", "seen")[offset] if offset < 4 else f"kills[{offset - 4}]"
            label += f" mob[{mob}].{key}"
        elif i >= 249 and "journey" in state:
            names = [key for key, _ in journal(state["journey"])]
            label += " " + (names[i - 249] if i - 249 < len(names) else "trailing data")
        check(label, got, want)
    for i, (got, want) in enumerate(zip_longest(actual, expected)):
        if got != want:
            check(f"canonical formatting at byte {i}", got, want)


def size_refusal(games):
    # Reuse an accepted offer with more growth than one deposit. Adding
    # historical deposits can only increase the width of newly assigned IDs.
    source, step = next(
        (g["initial"], g["steps"][0]) for g in games
        if "journey" in g["initial"] and not g["steps"][0]["code"]
        and len(encode(g["steps"][0]["stored"])) > len(encode(g["initial"])) + 64
    )
    initial = deepcopy(source)
    j = initial["journey"]
    check("empty history", j["next_id"], 3)
    size = len(encode(initial))
    # Reserve space for the two growing decimal widths (node count and next_id).
    while size < LIMIT - 40:
        node = [j["next_id"], 0, j["summary"]["at"], 40, 0]
        j["nodes"].append(node)
        j["next_id"] += 1
        size += sum(len(str(n)) + 1 for n in node)
    check("near save limit", LIMIT - 40 <= len(encode(initial)) <= LIMIT, True)
    refusal = dict(action="explore", form=step["form"], stored=initial, status=400, code="CAMPAIGN_LIMIT")
    return dict(group="campaign-limit", initial=initial, steps=[refusal, refusal])


def record(counts, form, journey):
    counts["tiers"][form["tier"]] += 1
    for event in journey["events"]:
        counts["events"][KINDS[event[1]]] += 1
        if event[1] == 1:
            counts["outcomes"][RESULTS[event[5]]] += 1
            counts["roles"]["elite" if event[4] else "trash"] += 1
    refund = form["turns"] - journey["summary"]["spent"]
    counts["spend"]["partial" if refund else "full"] += 1


def replay(binary, assets, epoch, game, digest, counts):
    state = game["initial"]
    expected = encode(state)
    with fixture(expected) as save:
        previous = save.stat()
        with server(binary, assets, save.parent, epoch) as port:
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), expected, state)
            with preserved(save):
                ok(request(port, "/explore"))
            for index, step in enumerate(game["steps"], 1):
                form, code, action = step["form"], step["code"], step["action"]
                path = "/play/" + action
                try:
                    check("submitted revision", form["rev"], state["rev"] - int(code == "STALE_FORM"))
                    after = step["stored"]
                    check("projected revision", after["rev"], state["rev"] + int(not code))
                    projected = encode(after)
                    if code:
                        compare_bytes(projected, expected, state)
                        reject(port, save, path, form, step["status"], code)
                        counts["refused"][code] += 1
                    else:
                        check("accepted status", step["status"], 200)
                        check("published PR5", projected.startswith(b"PR5 ") and len(projected) <= LIMIT, True)
                        page = ok(request(port, path, form))
                        check("receipt revision", re.findall(r"\bSave ([0-9]+)\b", page), [str(after["rev"])])
                        expected = projected
                        counts["accepted"][action] += 1
                        if action == "explore":
                            record(counts, form, after["journey"])
                        else:
                            check("retained journey", after["journey"], state["journey"])
                    actual = before_history(save.read_bytes())
                    compare_bytes(actual, expected, after)
                    if not code:
                        with preserved(save):
                            ok(request(port, "/journey"))
                            ok(request(port, "/explore"))
                    digest.update((code or action).encode("ascii"))
                    digest.update(actual)
                    state = after
                except (AssertionError, OSError, ValueError) as error:
                    raise AssertionError(
                        f"{game['group']} step {index} {action} {form} ({code or 'success'}) {error}"
                    ) from error


def compare(binary, assets):
    raw = subprocess.run(
        ["node", "realm/checks/journey-reference.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, timeout=120,
    ).stdout
    oracle = json.loads(raw)
    games = oracle["games"]
    games.append(size_refusal(games))
    counts = {k: Counter() for k in ("accepted", "refused", "events", "outcomes", "tiers", "roles", "spend")}
    digest = sha256()
    for game in games:
        replay(binary, assets, oracle["epoch"], game, digest, counts)
    check("minimum journeys", counts["accepted"]["explore"] >= 100, True)
    check("tiers", set(counts["tiers"]), {1, 2, 3, 4})
    check("ambush roles", set(counts["roles"]), {"trash", "elite"})
    check("payments", set(counts["spend"]), {"full", "partial"})
    check("events", set(counts["events"]), set(KINDS[1:]))
    check("outcomes", set(counts["outcomes"]), set(RESULTS[1:]))
    check("refusals", set(counts["refused"]), {"STALE_FORM", "INVALID_TURNS", "INVALID_TIER",
          "WRONG_ZONE", "IS_RECOVERING", "INSUFFICIENT_TURNS", "STOCK_LIMIT", "CAMPAIGN_LIMIT"})
    return {
        "revision": oracle["revision"], "games": len(games), **counts,
        "submissions": sum(len(g["steps"]) for g in games),
        "oracle_sha256": sha256(raw.strip()).hexdigest(), "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: journey_compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
