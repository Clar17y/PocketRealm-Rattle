"""Prepare pinned Kessa saves offline, then optionally replay in private Linux games.

Use BINARY ASSETS or --reference-only. Select the local Git fixture with --game PATH.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from compare import ROOT, canonical, check, request
from field_compare import encode as field_save
from hunt_compare import compare_bytes
from journey_compare import LIMIT
from lifecycle import fixture, ok, preserved, reject
from pack_restart import packed
from upgrade import resume


STYLES = ("melee", "ranged", "magic")
STATUS = {"STALE_FORM": 409, "NOT_FOUND": 404}
CLAIM = "starter-weapon"


def prefix(tag, words):
    if any(type(n) is not int or n < 0 for n in words):
        raise ValueError(f"unsigned {tag} fields required")
    return (tag + " " + " ".join(map(str, words)) + " ").encode("ascii")


def encode(s):
    """Only direct hunts can have a non-default entry in these campaigns."""
    item = s.get("item")
    stored = [item["id"]] if item and item["stored"] else []
    if s.get("legacy"):
        check("unmigrated", s["next"], 1)
        return field_save(s, "PR1")
    inner = packed(s, gear=stored)
    if s["next"] == 1:
        check("before first grant", (item, "ranged" in s, "magic" in s), (None, False, False))
        return inner
    practice = [s[name][field] for name in STYLES[1:] for field in ("xp", "window", "reset_at", "points")]
    practice.append(0)  # No new Forest Edge exploration.
    rack = [s["next"], int(bool(item))]
    if item:
        kind = item["kind"]
        check("training template", 41 <= kind <= 43, True)
        identity = 1_000_000_000 + (s["next"]-2)*1000 + (kind-1)*5 + 1
        check("tracked serial", item["id"], identity)
        rack.extend([identity, item["current"], item["maximum"], int(item["worn"])])
    history = s.get("history")
    if history:
        check("saved entry", bool(s["last"][0]), True)
        form = [history["ranged"], history["magic"], 0]
        practice.extend([0] if form == [1, 1, 0] else [1, *form])
        rack.extend([1, history["kind"], *([0]*11)])
    else:
        practice.append(0)
        rack.append(0)
    raw = prefix("PR13", practice) + prefix("PR12", rack) + inner
    check("bounded canonical save", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
    return raw


def view(s, rounds=None):
    item = s.get("item")
    used = sum(bool(n) for key in ("stock", "goods", "extra") for n in s.get(key, ()))
    if "journey" in s:
        used += sum(s["journey"]["gear"])
    if item and not item["stored"] and not item["worn"]:
        used += 1
    report = None
    if "last" in s:
        name = STYLES[s["history"]["kind"]-41] if "history" in s else "melee"
        xp, character = s["last"][-2:]
        report = f"+{xp} {name.capitalize()} XP · +{character} character XP"
    return dict(rev=s["rev"], used=used, owned=item and item["id"], report=report, rounds=rounds)


def prepare(oracle):
    inputs, outputs = sha256(), sha256()
    games = []
    accepted, refused, kills, upgrades = Counter(), Counter(), Counter(), Counter()
    restarts = 0
    for game in oracle["games"]:
        group, s = game["group"], game["initial"]
        initial = expected = encode(s)
        before = page = view(s)
        inputs.update(canonical([group, oracle["epoch"]]).encode())
        inputs.update(initial)
        outputs.update(canonical(before).encode())
        steps = []
        for step in game["steps"]:
            action, form, code = step["action"], step["form"], step["code"]
            stale = code == "STALE_FORM"
            check("submitted revision", form["rev"], s["rev"]-int(stale))
            if stale:
                previous = steps[-1][0]
                check("exact retry", (action, form), (previous["action"], previous["form"]))
            restarts += step["restart"]
            inputs.update(canonical([step["restart"], action, form]).encode())
            check("publication", "after" in step, not code)
            if code:
                refused[code] += 1
                status = STATUS.get(code, 400)
            else:
                accepted[action] += 1
                status = 200
                after = step["after"]
                check("one revision", after["rev"], s["rev"]+1)
                rounds = page["rounds"]
                if action == "fight":
                    name = step["kill"]["name"]
                    kills[name] += 1
                    rounds = step["kill"]["rounds"]
                    check("recorded rounds", all(rounds) and len(rounds) > 0, True)
                    check("weapon skill", name, STYLES[s["item"]["kind"]-41])
                    xp, character = after["last"][-2:]
                    check("positive credits", xp > 0 and character > 0, True)
                    check("character award", after["character_xp"], s["character_xp"]+character)
                    for k in STYLES:
                        old = s.get(k, {"xp": 0, "points": 0})
                        check(k+" award", after[k]["xp"], old["xp"] + (xp if k == name else 0))
                        if k != name and k in s:
                            check(k+" untouched", after[k], old)
                    upgrades[name] += after[name]["points"] - s.get(name, {}).get("points", 0)
                else:
                    for k in (*STYLES, "last", "history", "attributes", "character_xp"):
                        if k in s:
                            check(k+" preserved", after[k], s[k])
                s = after
                expected = encode(s)
                page = view(s, rounds)
            outputs.update(canonical([status, code, page]).encode())
            outputs.update(expected)
            steps.append((step, status, expected, page))
        games.append((group, initial, before, steps))
    check("three styles", set(kills), set(STYLES))
    check("each earned one level", upgrades, Counter(STYLES))
    check("refusal coverage", set(refused), {"INVALID_FORM", "INVALID_STYLE", "ALREADY_CLAIMED",
          "STALE_FORM", "IS_RECOVERING", "ITEM_EQUIPPED", "NOT_SELLABLE", "NOT_FOUND"})
    summary = dict(revision=oracle["revision"], games=len(games), restarts=restarts,
                   submissions=sum(accepted.values())+sum(refused.values()), accepted=accepted,
                   refused=refused, kills=kills, upgrades=upgrades,
                   input_sha256=inputs.hexdigest(), output_sha256=outputs.hexdigest())
    return games, summary


def observe(port, save, page):
    with preserved(save):
        offers = ok(request(port, "/weapons"))
        check("available styles", offers.count('action="/play/starter-weapon"'), 0 if page["owned"] else 3)
        equipment = ok(request(port, "/equipment"))
        check("revision", re.findall(r"\bSave (\d+)\b", equipment), [str(page["rev"])])
        check("capacity", f'{page["used"]} / 24 slots used' in equipment, True)
        if page["owned"]:
            check("identified weapon", f'id="gear-{page["owned"]}"' in equipment, True)
        if page["report"]:
            log = ok(request(port, "/encounter"))
            check("historical XP", page["report"] in log, True)
            if page["rounds"]:
                rows = re.findall(r"<summary>Round (\d+) <span>(\d+) HP · (\d+) HP</span></summary>", log)
                check("historical combat", [list(map(int, row)) for row in rows], page["rounds"])


def replay(binary, assets, epoch, group, initial, before, steps):
    with fixture(initial) as save, ExitStack() as process:
        for i, (step, status, expected, page) in enumerate(steps, 1):
            path, form, code = "/play/"+step["action"], step["form"], step["code"]
            try:
                if i == 1 or step["restart"]:
                    process.close()
                    port = process.enter_context(resume(binary, assets, save, epoch))
                    observe(port, save, before)
                if code:
                    reject(port, save, path, form, status, code)
                else:
                    body = ok(request(port, path, form))
                    check("receipt revision", re.findall(r"\bSave (\d+)\b", body), [str(page["rev"])])
                    if step["action"] == CLAIM:
                        check("claim destination", "<h1>Equipment</h1>" in body, True)
                compare_bytes(save.read_bytes(), expected)
                observe(port, save, page)
                before = page
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"{group} step {i} {path} {form} ({code or 'success'}) {exc}") from exc


def compare(binary=None, assets=None, *, game=None):
    command = ["node", "realm/checks/kessa-reference.mjs"]
    if game is not None:
        command.extend(["--game", str(Path(game).resolve())])
    env = {"PATH": os.environ["PATH"]}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    raw = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, check=True, timeout=120).stdout
    oracle = json.loads(raw)
    games, summary = prepare(oracle)
    if binary is not None:
        for campaign in games:
            replay(binary, assets, oracle["epoch"], *campaign)
    return dict(summary, replayed=binary is not None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", nargs="?", type=Path)
    parser.add_argument("assets", nargs="?", type=Path)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--reference-only", action="store_true")
    args = parser.parse_args()
    if args.reference_only:
        if args.binary or args.assets:
            parser.error("omit BINARY ASSETS for --reference-only")
        print(canonical(compare(game=args.game)))
    elif not args.binary or not args.assets:
        parser.error("provide BINARY ASSETS or --reference-only")
    else:
        print(canonical(compare(args.binary.resolve(), args.assets.resolve(), game=args.game)))
