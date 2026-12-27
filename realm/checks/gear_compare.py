"""Compare service-derived campaigns with private, fixed-clock Linux games."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from compare import ROOT, canonical, check, request, server, unchanged
from hunt_compare import before_history, compare_bytes
from journey_compare import LIMIT
from lifecycle import error, fixture, ok, preserved
from site_compare import encode as site_save


def encode(state):
    """Insert PR7's instance state between the PR4 prefix and PR6 room header."""
    raw = site_save(state)
    if "gear" not in state:
        return raw
    tag, *fields = raw.split()
    check("room header", tag, b"PR6")
    gear = state["gear"]
    slots, masks, edits = gear["slots"], gear["masks"], gear["edits"]
    check("slot count", len(slots), 4)
    check("replay masks", len(masks), 3)
    check("edit order", [e[0] for e in edits], sorted({e[0] for e in edits}))
    values = [*slots, *masks, len(edits)]
    for identity, current, maximum in edits:
        values.extend((identity, current, maximum))
    if any(type(v) is not int or not 0 <= v <= 0xffffffff for v in values):
        raise ValueError("expected unsigned equipment fields")
    fields[249:249] = [str(v).encode("ascii") for v in values]
    return b"PR7 " + b" ".join(fields) + b"\n"


def snapshot(port, save, view, history):
    with preserved(save):
        ok(request(port, "/equipment"))
        status, body = request(port, "/api/v1/hp")
        check("HP status", status, 200)
        check("HP projection", json.loads(body), view["hp"])
        if history:
            page = ok(request(port, "/encounter"))
            rows = re.findall(r"<summary>Round (\d+) <span>(\d+) HP · (\d+) HP</span></summary>", page)
            check("retained encounter", [list(map(int, row)) for row in rows], history)


def record(counts, action, result):
    counts["accepted"][action] += 1
    if action == "repair":
        kind = "destroyed" if result.get("destroyed") else "refilled" if result["spent"] else "full"
        counts["repairs"][kind] += 1
        counts["costs"][result["spent"]] += 1
    elif action == "sell-gear":
        counts["prices"][result["goldEarned"]] += 1
    elif action == "fight":
        counts["outcomes"][result["outcome"]] += 1
        counts["wear"]["enhanced" if result["mult"] > 1 else "ordinary"] += 1
        for key in ("warnings", "breaks"):
            counts["wear"][key] += len(result[key])
        for key in ("playerHitsLanded", "mobHitsLanded"):
            counts["wear"][key] += result[key]


def replay(binary, assets, epoch, game, digest, counts):
    state, view = game["initial"], game["before"]
    expected, history = encode(state), None
    counts["starts"][expected[:3].decode("ascii")] += 1
    with fixture(expected) as save:
        previous = save.stat()
        with server(binary, assets, save.parent, epoch) as port:
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), expected)
            snapshot(port, save, view, history)
            for index, step in enumerate(game["steps"], 1):
                action, form, code = step["action"], step["form"], step["code"]
                after = step["stored"]
                try:
                    check("form revision", form["rev"], state["rev"] - int(code == "STALE_FORM"))
                    free = not code and action == "repair" and step["result"]["spent"] == 0
                    publish = not code and not free
                    check("revision", after["rev"], state["rev"] + int(publish))
                    projected = encode(after)
                    if publish:
                        check("PR7 publication", projected.startswith(b"PR7 ") and len(projected) <= LIMIT, True)
                    else:
                        compare_bytes(projected, expected)
                    previous = save.stat()
                    response = request(port, "/play/" + action, form)
                    check("status", response[0], step["status"])
                    actual = before_history(save.read_bytes())
                    compare_bytes(actual, projected)
                    if not publish:
                        unchanged(save, previous)
                    if code:
                        error(response, step["status"], code)
                        counts["refused"][code] += 1
                    else:
                        page = ok(response)
                        check("receipt revision", re.findall(r"\bSave ([0-9]+)\b", page), [str(after["rev"])])
                        result = step["result"]
                        record(counts, action, result)
                        view = result["view"]
                        if action == "fight":
                            history = result["history"]
                    snapshot(port, save, view, history)
                    digest.update(canonical([action, form, response[0], code]).encode("ascii"))
                    digest.update(actual)
                    state, expected = after, projected
                except (AssertionError, OSError, ValueError) as exc:
                    raise AssertionError(f"step {index} {action} {form} ({code or 'success'}) {exc}") from exc


def compare(binary, assets):
    raw = subprocess.run(
        ["node", "realm/checks/gear-reference.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=120,
    ).stdout
    oracle = json.loads(raw)
    counts = {name: Counter() for name in (
        "starts", "accepted", "refused", "repairs", "costs", "prices", "outcomes", "wear")}
    digest = sha256()
    games = oracle["games"]
    for game in games:
        try:
            replay(binary, assets, oracle["epoch"], game, digest, counts)
        except (AssertionError, OSError, ValueError) as exc:
            raise AssertionError(f"{game['group']} {exc}") from exc
    total = sum(counts["accepted"].values()) + sum(counts["refused"].values())
    check("submissions", total, oracle["submissions"])
    check("minimum submissions", total >= 100, True)
    check("versions", set(counts["starts"]), {"PR5", "PR6", "PR7"})
    check("actions", set(counts["accepted"]), {"equip", "unequip", "sell-gear", "repair", "fight", "recover"})
    check("refusals", set(counts["refused"]), {
        "STALE_FORM", "INVALID_SLOT", "NOT_FOUND", "ITEM_EQUIPPED", "NOT_SELLABLE", "NOT_IN_TOWN",
        "INSUFFICIENT_LEVEL", "INSUFFICIENT_TURNS", "IS_RECOVERING", "GOLD_LIMIT"})
    check("repairs", set(counts["repairs"]), {"full", "refilled", "destroyed"})
    check("repair costs", set(counts["costs"]), {0, 50, 75, 113})
    check("combat", {"victory", "knockout"} <= counts["outcomes"].keys(), True)
    for key in ("ordinary", "enhanced", "warnings", "breaks", "playerHitsLanded", "mobHitsLanded"):
        check(key, counts["wear"][key] > 0, True)
    return {
        "revision": oracle["revision"], "names": oracle["names"], "games": len(games),
        "submissions": total, **counts, "input_sha256": sha256(raw.strip()).hexdigest(),
        "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: gear_compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
