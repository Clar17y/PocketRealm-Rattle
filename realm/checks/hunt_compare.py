"""Compare fixed-clock direct encounters with the pinned route's PR4 projection.

The native process owns HTTP, revisions, save migration and atomic publication.
Only the oracle supplies game state and combat observations.
"""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from compare import ROOT, canonical, check, request, server, unchanged
from lifecycle import fixture, ok, preserved, reject
from work_compare import encode as workshop_save

OUTCOMES = ("victory", "defeat", "draw")


def encode(state):
    if "last" not in state:
        return workshop_save(state, "PR3" if "goods" in state else "PR2")
    base = workshop_save(state, "PR3").removeprefix(b"PR3 ").removesuffix(b"\n")
    check("workshop fields", len(base.split()), 63)
    fields = [state["melee"][k] for k in ("xp", "window", "reset_at", "points")]
    check("extra stacks", len(state["extra"]), 5)
    fields.extend(state["extra"])
    check("species", len(state["records"]), 11)
    for row in state["records"]:
        fields.extend(row[k] for k in ("hp", "maximum", "damaged_at", "mask"))
        check("prefix counters", len(row["kills"]), 11)
        fields.extend(row["kills"])
    check("last encounter", len(state["last"]), 12)
    fields.extend(state["last"])
    check("PR4 fields", 63 + len(fields), 249)
    if any(type(value) is not int or value < 0 for value in fields):
        raise ValueError("expected unsigned decimal encounter fields")
    return b"PR4 " + base + b" " + " ".join(map(str, fields)).encode("ascii") + b"\n"


def history_at(raw):
    # Newer records stay in the byte comparison even when a legacy
    # fixture predates fight summaries. Only look among leading records.
    start = 0
    while raw.startswith((b"PR52 ", b"PR53 ", b"PR54 ", b"PR55 "), start):
        space = raw.find(b" PR", start)
        if space < 0:
            return None
        start = space + 1
    return start if raw.startswith(b"PR51 ", start) else None


def before_history(raw):
    """Project a pre-salvage campaign onto its original wire format.

    These fixtures never salvage. Only a well-formed list of fights may
    precede the bytes they compare. Restart and refusal checks keep the
    entire file, and replay compares every new fight with the original.
    """
    start = history_at(raw)
    if start is None:
        return raw
    header, sep, rest = raw[start:].partition(b" PR")
    if not sep or not re.fullmatch(rb"PR51 0 0(?: (?:0|[1-9][0-9]*))+", header):
        raise ValueError("unexpected salvage record")
    fields = iter(map(int, header.split()[3:]))
    count = next(fields)
    if not 1 <= count <= 100:
        raise ValueError("history length")
    try:
        at = 0
        for i in range(count):
            time, source, outcome, rounds, xp, lost = [next(fields) for _ in range(6)]
            at = at - time if i else time
            if not 946684800000 <= at < 2**64 or xp >= 2**32 or lost >= 2**31:
                raise ValueError("fight fields")
            if source not in range(1, 5) or outcome not in range(1, 4):
                raise ValueError("fight type")
            foe, a, b = [next(fields) for _ in range(3)]
            if source == 4:
                if not 1 <= a <= b <= 4 or outcome == 3:
                    raise ValueError("room")
            elif a > 10 or b > 1 or (source == 1 and (b or (outcome == 3 and lost))):
                raise ValueError("creature")
            manual = next(fields) if source == 4 else 0
            if manual > 1 or not 1 <= rounds <= (1000 if manual else 100):
                raise ValueError("fight duration")
            loot = next(fields)
            if (outcome == 1 and lost) or (outcome != 1 and (xp or loot)):
                raise ValueError("fight rewards")
            for _ in range(loot):
                key, amount = next(fields), next(fields)
                if key >= 2**32 or not 0 < amount < 2**32:
                    raise ValueError("loot")
    except StopIteration as exc:
        raise ValueError("truncated fight") from exc
    if next(fields, None) is not None or rest.startswith(b"51 "):
        raise ValueError("unexpected history fields")
    return raw[:start] + b"PR" + rest


def newest(raw):
    """The length of the history, its newest fight from the time to the rank of the creature, and the loot by storage number."""
    count, *fields = map(int, raw[history_at(raw):].partition(b" PR")[0].split()[3:])
    loot = fields[10:10 + 2*fields[9]]
    return count, fields[:9], dict(zip(loot[::2], loot[1::2]))


def carried(state):
    """Every stack in the order of the storage numbers. Older states lack the later ones."""
    return state["stock"] + state.get("goods", [0]*7) + state.get("extra", [0]*5)


def fought(before, step, epoch, rounds):
    """The entry of a chosen fight in the history, from what the original changed."""
    result, after = step["result"], step["stored"]
    loot = {key: new - old for key, (old, new) in enumerate(zip(carried(before), carried(after)), 1) if new != old}
    creature, prefix = after["last"][1:3]
    return [epoch, 1, OUTCOMES.index(result["outcome"]) + 1, rounds, result["xp"], before["gold"] - after["gold"], creature, prefix, 0], loot


def compare_bytes(actual, expected):
    if history_at(expected) is None:
        actual = before_history(actual)
    if actual == expected:
        return
    for i, (got, want) in enumerate(zip(actual.split(), expected.split())):
        if got != want:
            check("format" if i == 0 else f"field {i - 1}", got, want)
    check("save bytes", actual, expected)


def verify_saves(expected, previous, changed=None):
    """Compare every file. Only `changed` was replaced, and the next check compares with its new state."""
    for path, raw in expected.items():
        if path == changed:
            current = path.stat()
            check("save replaced", current.st_ino != previous[path].st_ino, True)
            previous[path] = current
        else:
            unchanged(path, previous[path])
        compare_bytes(path.read_bytes(), raw)


def replay(binary, assets, epoch, game, rounds, digest, accepted, refused, outcomes):
    state, fights = game["initial"], 0
    rev, expected = state["rev"], encode(state)
    with fixture(expected) as save, server(binary, assets, save.parent, epoch) as port:
        compare_bytes(save.read_bytes(), expected)
        with preserved(save):
            ok(request(port, "/hunt"))
        for index, step in enumerate(game["steps"], 1):
            action, form, code = step["action"], step["form"], step["code"]
            path = "/play/" + action
            try:
                check("submitted revision", form["rev"], rev - int(code == "STALE_FORM"))
                projected = encode(step["stored"])
                if code:
                    compare_bytes(projected, expected)
                    reject(port, save, path, form, step["status"], code)
                    refused[code] += 1
                else:
                    check("accepted status", step["status"], 200)
                    page = ok(request(port, path, form))
                    rev += 1
                    check("receipt revision", re.findall(r"\bSave ([0-9]+)\b", page), [str(rev)])
                    expected = projected
                    check("published PR4", expected.startswith(b"PR4 "), True)
                    accepted[action] += 1
                    if action == "fight":
                        result = step["result"]
                        outcomes[result["flee"] or result["outcome"]] += 1
                        fights += 1
                        check("newest fight", newest(save.read_bytes()), (fights, *fought(state, step, epoch, next(rounds))))
                        with preserved(save):
                            ok(request(port, "/encounter"))
                state = step["stored"]
                check("projected revision", state["rev"], rev)
                actual = before_history(save.read_bytes())
                compare_bytes(actual, expected)
                digest.update((code or action).encode("ascii"))
                digest.update(actual)
            except (AssertionError, OSError, ValueError) as error:
                raise AssertionError(
                    f"{game['group']} step {index} {action} {form} ({code or 'success'}) {error}"
                ) from error


def compare(binary, assets):
    raw = subprocess.run(
        ["node", "realm/checks/hunt-reference.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, timeout=60,
    ).stdout
    transcript, rounds = raw.splitlines()
    oracle, rounds = json.loads(transcript), iter(json.loads(rounds))
    accepted, refused, outcomes = Counter(), Counter(), Counter()
    digest = sha256()
    for game in oracle["games"]:
        replay(binary, assets, oracle["epoch"], game, rounds, digest, accepted, refused, outcomes)
    summary = {
        "games": len(oracle["games"]), "submissions": sum(accepted.values()) + sum(refused.values()),
        "accepted": accepted, "refused": refused, "outcomes": outcomes,
    }
    check("case summary", summary, oracle["summary"])
    check("rounds of every fight", next(rounds, None), None)
    check("minimum fights", accepted["fight"] >= 120, True)
    check("outcomes", set(outcomes), {"victory", "draw", "knockout", "wounded_escape", "clean_escape"})
    check("refusals", set(refused), {"STALE_FORM", "INVALID_MOB", "INSUFFICIENT_TURNS",
                                     "IS_RECOVERING", "WRONG_ZONE", "STOCK_LIMIT"})
    return {
        "revision": oracle["revision"], **summary,
        "oracle_sha256": sha256(transcript).hexdigest(), "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: hunt_compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
