"""Compare complete PR5/PR6 saves against offline, fixed-clock site service cases."""

from collections import Counter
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
from journey_compare import encode as journey_save, journal, LIMIT
from lifecycle import error, fixture, ok, preserved


LOG = ("at", "id", "room", "total", "hp", "stamina", "mana", "level", "seed", "gold", "count",
       *(f"slot[{i}].{key}" for i in range(5) for key in ("mob", "prefix", "role")),
       "complete", "automatic", "elites", "known", "skill_xp", "character_xp")


def extension(state):
    """A zero log date omits the remaining fields. Store only changed sites."""
    yield "recipes", state["recipes"]
    log = state["roomLog"]
    check("room log length", len(log), len(LOG))
    if not log[0]:
        check("empty room replay", log, [0] * len(LOG))
    yield from zip(LOG, log if log[0] else log[:1])
    j = state["journey"]
    keys = ("killed", "decayed", "automatic")
    changed = [s for s in j["sites"] if any(s[key] for key in keys)]
    for name, value in journal(j):
        if name == "summary.at":
            yield "site status count", len(changed)
            for site in changed:
                for key in ("id", *keys):
                    yield f"site {site['id']}.{key}", site[key]
        yield name, value


def encode(state):
    if "roomLog" not in state:
        return journey_save(state)
    tag, *fields = hunt_save(state).split()
    check("base", (tag, len(fields)), (b"PR4", 249))
    for name, value in extension(state):
        if type(value) is not int or value < 0:
            raise ValueError(f"{name} must be unsigned, got {value!r}")
        fields.append(str(value).encode("ascii"))
    return b"PR6 " + b" ".join(fields) + b"\n"


def compare_bytes(actual, expected, state):
    if actual == expected:
        return
    for i, (got, want) in enumerate(zip_longest(actual.split(), expected.split()), -1):
        if got == want:
            continue
        label = "tag" if i == -1 else f"field {i}"
        if i >= 249:
            tail = extension(state) if "roomLog" in state else journal(state["journey"])
            names = [name for name, _ in tail]
            label += " " + (names[i-249] if i-249 < len(names) else "trailing data")
        check(label, got, want)
    for i, (got, want) in enumerate(zip_longest(actual, expected)):
        if got != want:
            check(f"format at byte {i}", got, want)


def record(counts, step):
    state = step["stored"]
    log = dict(zip(LOG, state["roomLog"]))
    result = step["result"]
    counts["outcomes"][result["outcome"]] += 1
    counts["layouts"][f"{result['family']}/{log['total']}"] += 1
    if result["loot"]:
        for key in ("recipe", "gear"):
            code = result["loot"][key]
            if code:
                counts["rewards"][f"{key}_{code}"] += 1
        if log["elites"]:
            counts["rewards"]["elite"] += 1
        if log["known"]:
            counts["rewards"]["already_known"] += 1
        if log["automatic"] < log["total"]:
            counts["rewards"]["skipped_room"] += 1
    elif result["outcome"] != "cleared":
        check("defeat XP", (log["skill_xp"], log["character_xp"]), (0, 0))
        if result["killed"]:
            counts["defeats"]["partial"] += 1
        else:
            counts["defeats"]["intact"] += 1
        if result["rounds"] == 100:
            counts["defeats"]["round_limit"] += 1


def replay(binary, assets, epoch, game, digest, counts):
    state = game["initial"]
    expected = encode(state)
    with fixture(expected) as save:
        previous = save.stat()
        with server(binary, assets, save.parent, epoch) as port:
            compare_bytes(save.read_bytes(), expected, state)
            unchanged(save, previous)
            with preserved(save):
                ok(request(port, "/sites"))
            for index, step in enumerate(game["steps"], 1):
                action, form, code = step["action"], step["form"], step["code"]
                after = step["stored"]
                try:
                    check("form revision", form["rev"], state["rev"] - int(code == "STALE_FORM"))
                    check("next revision", after["rev"], state["rev"] + int(not code))
                    projected = encode(after)
                    if code:
                        compare_bytes(projected, expected, state)
                    else:
                        check("PR6 publication", projected.startswith(b"PR6 ") and len(projected) <= LIMIT, True)
                    previous = save.stat()
                    response = request(port, "/play/" + action, form)
                    check("HTTP status", response[0], step["status"])
                    actual = before_history(save.read_bytes())
                    compare_bytes(actual, projected, after)
                    if code:
                        error(response, step["status"], code)
                        unchanged(save, previous)
                        counts["refused"][code] += 1
                    else:
                        page = ok(response)
                        check("receipt revision", re.findall(r"\bSave ([0-9]+)\b", page), [str(after["rev"])])
                        counts["accepted"][action] += 1
                        if action == "room":
                            record(counts, step)
                        with preserved(save):
                            ok(request(port, "/sites"))
                            ok(request(port, "/journey"))
                            if after["roomLog"][0]:
                                ok(request(port, "/room-log"))
                    check("no abandoned save", list(save.parent.glob(".realm.save.tmp.*")), [])
                    digest.update((code or action).encode("ascii"))
                    digest.update(actual)
                    state, expected = after, projected
                except (AssertionError, OSError, ValueError) as exc:
                    raise AssertionError(f"step {index} {action} {form} ({code or 'success'}) {exc}") from exc


def compare(binary, assets):
    raw = subprocess.run(
        ["node", "realm/checks/site-reference.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=120,
    ).stdout
    oracle = json.loads(raw)
    games = oracle["games"]
    counts = {key: Counter() for key in ("accepted", "refused", "outcomes", "layouts", "rewards", "defeats")}
    digest = sha256()
    for game in games:
        try:
            replay(binary, assets, oracle["epoch"], game, digest, counts)
        except (AssertionError, OSError, ValueError) as exc:
            raise AssertionError(f"{game['group']} {exc}") from exc
    check("minimum campaigns", len(games) >= 100, True)
    check("layouts", set(counts["layouts"]), {f"{f}/{r}" for f in range(3) for r in (1, 2)})
    check("outcomes", set(counts["outcomes"]), {"cleared", "site_cleared",
          "knockout", "wounded_escape", "clean_escape"})
    check("defeats", set(counts["defeats"]), {"partial", "intact", "round_limit"})
    rewards = {f"{k}_{i}" for k in ("gear", "recipe") for i in range(1, 5)}
    check("rewards", set(counts["rewards"]), rewards | {"elite", "already_known", "skipped_room"})
    check("refusals", set(counts["refused"]), {"STALE_FORM", "NOT_FOUND", "SITE_DECAYED",
          "INSUFFICIENT_TURNS", "STOCK_LIMIT", "WRONG_ZONE", "IS_RECOVERING", "NO_HP"})
    return {
        "revision": oracle["revision"], "games": len(games), **counts,
        "submissions": sum(len(g["steps"]) for g in games),
        "oracle_sha256": sha256(raw.strip()).hexdigest(), "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: site_compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
