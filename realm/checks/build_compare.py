"""Compare character campaigns against isolated Linux HTTP games.

Run with BINARY ASSETS or --reference-only. Use --game PATH to select a
local Git object store. Compute all service projections and save bytes before
launching a game. Revisions, transport, integer storage and PR11 are local.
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

from compare import FIELDS, ROOT, canonical, check, request, server
from field_compare import encode as field_save
from gear_restart import dressed, supplies
from hunt_bench import mouse
from hunt_compare import compare_bytes
from hunt_restart import patch
from lifecycle import HERO, NOW, fixture, ok, preserved, reject
from pack_restart import packed
from site_bench import schedule as forest_rooms
from upgrade import resume
from vault_bench import schedule as world_rooms
from work_bench import town


STARTER = (5, 0, 0, 0, 0, 0)
NAMES = ("vitality", "strength", "dexterity", "intelligence", "luck", "evasion")


def prefix(current, histories=()):
    """Return bytes to prepend to a complete older save, or b'' for starter.

    Pass six stats in NAMES order. histories maps mask bits 1, 2, 4, 8, 16,
    32, 64 to retained stats for hunt, room, journey, world hunt, travel,
    world journey and world room. Omit absent records or pass None.
    """
    def profile(row):
        row = tuple(row)
        if len(row) != 6 or any(type(v) is not int or v < 0 for v in row) or row[0] < 5 or sum(row) > 104:
            raise ValueError("invalid character stats")
        return row

    current = profile(current)
    mask, words = 0, []
    for bit, values in sorted(dict(histories).items()):
        if type(bit) is not int or bit not in (1, 2, 4, 8, 16, 32, 64):
            raise ValueError("invalid history bit")
        if values is None:
            continue
        past = profile(values)
        if any(old > new for old, new in zip(past, current)):
            raise ValueError("history exceeds current stats")
        if past != STARTER:
            mask |= bit
            words.extend(past)
    if current == STARTER:
        return b""
    return b"PR11 " + " ".join(map(str, (*current, mask, *words))).encode("ascii") + b" "


def legacy():
    """Reuse playable histories and inventory layouts from existing checks."""
    hunt = supplies()
    del hunt["journey"]
    seed, _, _, _ = mouse(7315)
    hunt["last"] = [NOW, 1, 0, 125, 103, 53, 1, 0, seed, 0, 4, 1]
    hunt["records"][1]["mask"] = 1
    hunt["records"][1]["kills"][0] = 1
    journey, rooms, _ = forest_rooms()
    equipped = dressed()
    equipped["journey"]["gear"][0] += 24  # 25 backpack slots used including potions
    removed = dressed()
    removed["gear"]["slots"] = [0]*4  # stored HP can exceed effective HP
    world, cycles, _ = world_rooms()
    return {
        3: packed(town(HERO, 37)), 4: packed(hunt), 5: journey, 6: rooms[0].save,
        7: packed(equipped), 8: packed(removed, stacks=[(3, 2, 0)]),
        9: world.save, 10: cycles[0]["room"].save,
    }


def encode(s, templates):
    version = s["format"]
    if version <= 2:
        forest = s["forest"]
        state = dict(s, bout=[0]*5, zone=int(forest), previous=0, discovered_at=NOW if forest else 0,
                     gold=0, nodes=[dict(remaining=80-n if forest else 0, decayed=0) for n in s["stock"][:3]])
        inner = field_save(state, f"PR{version}")
    else:
        # These scenarios only touch the shared player fields. PR8..10
        # wrap PR7. Preserve every other byte, including starter histories.
        base = templates[version]
        tag = f"PR{min(version, 7)} ".encode()
        outer, sep, tail = base.partition(tag)
        check("inner tag", sep, tag)
        fields = {i: s[k] for i, k in enumerate(("rev", *FIELDS))}
        fields.update({22: s["character_xp"], 23: s["attributes"]})
        inner = outer + patch(sep + tail, fields)
    check("save version", inner.split(b" ", 1)[0], f"PR{version}".encode())
    check("budget", sum(s["stats"]) + s["attributes"] <= 104, True)
    return prefix(s["stats"]) + inner


def prepare(oracle):
    check("clock", oracle["epoch"], NOW)
    check("attributes", tuple(oracle["names"]), NAMES)
    templates = legacy()
    inputs, outputs = sha256(), sha256()
    accepted, refused, points = Counter(), Counter(), Counter()
    games = []
    spent = earned = restarts = 0
    for game in oracle["games"]:
        group, state = game["group"], game["initial"]
        initial = expected = encode(state, templates)
        check("no initial allocation", tuple(state["stats"]), STARTER)
        inputs.update(canonical([group, NOW]).encode())
        inputs.update(initial)
        outputs.update(canonical(game["before"]).encode())
        steps = []
        for step in game["steps"]:
            action, form, code = step["action"], step["form"], step["code"]
            after = step["stored"]
            stale = code == "STALE_FORM"
            check("revision", form["rev"], state["rev"] - int(stale))
            check("status", step["status"], 409 if stale else 400 if code else 200)
            if stale:
                previous = steps[-1][0]
                check("retry", (action, form), (previous["action"], previous["form"]))
            if code:
                check("unchanged on refusal", after, state)
                refused[code] += 1
            else:
                check("single write", after["rev"], state["rev"] + 1)
                if action == "allocate":
                    index, amount = form["attribute"], form["points"]
                    stats = state["stats"].copy()
                    stats[index] += amount
                    check("only stats and balance", after, dict(state, rev=after["rev"], stats=stats,
                          attributes=state["attributes"] - amount))
                    points[NAMES[index]] += amount
                else:
                    check("retained stats", after["stats"], state["stats"])
                    earned += after["attributes"] - state["attributes"]
                accepted[action] += 1
                spent += step["spent"]
                expected = encode(after, templates)
            restarts += int(step["reopened"] is not None)
            inputs.update(canonical([step["now"], action, form]).encode())
            outputs.update(canonical([step[k] for k in ("reopened", "status", "code", "spent", "after")]).encode())
            outputs.update(expected)
            steps.append((step, expected))
            state = after
        games.append((group, initial, game["before"], steps))
    check("formats", {g["initial"]["format"] for g in oracle["games"]}, set(range(1, 11)))
    check("all stats", set(points), set(NAMES))
    check("earned points", earned, 4)
    check("refusals", set(refused), {"STALE_FORM", "INVALID_FORM", "INVALID_ATTRIBUTE", "INVALID_POINTS",
          "INSUFFICIENT_ATTRIBUTE_POINTS", "FULLY_RESTED", "IS_RECOVERING", "NOT_RECOVERING", "INSUFFICIENT_TURNS"})
    summary = dict(revision=oracle["revision"], games=len(games),
                   submissions=sum(accepted.values()) + sum(refused.values()),
                   accepted=accepted, refused=refused, points_spent=points, points_earned=earned,
                   turns_spent=spent, restarts=restarts,
                   input_sha256=inputs.hexdigest(), output_sha256=outputs.hexdigest())
    return games, summary


def snapshot(port, save, expected, view):
    with preserved(save):
        compare_bytes(save.read_bytes(), expected)
        for route, value in view["api"].items():
            path = "/api/v1/" + route
            check(path, canonical(json.loads(ok(request(port, path)))), canonical(value))
        page = ok(request(port, "/character"))
        player, hp = view["api"]["player/attributes"], view["api"]["hp"]
        check("character stats", re.findall(r"<h3>(\w+)</h3><strong>(\d+)</strong>", page),
              [(k.title(), str(player["attributes"][k])) for k in NAMES])
        check("spend forms", page.count('action="/play/allocate"'), 6 if player["attributePoints"] else 0)
        for label, value in view["melee"].items():
            check(label, f"{label} <b>{value}</b>" in page, True)
        next_xp = view["next"]
        for phrase in (f"at {next_xp:,} XP" if next_xp else "Maximum level reached",
                       f"{hp['currentHp']} / {hp['maxHp']} HP", f"{hp['regenPerSecond']:.2f} HP per second",
                       f"{view['heal']:.1f} HP per rest turn"):
            check(phrase, phrase in page, True)


def replay(binary, assets, group, initial, before, steps):
    fresh = group == "earned"
    with fixture(None if fresh else initial) as save, ExitStack() as process:
        port = process.enter_context(server(binary, assets, save.parent, NOW) if fresh else
                                     resume(binary, assets, save, NOW))
        snapshot(port, save, initial, before)
        prior = initial
        for i, (step, expected) in enumerate(steps, 1):
            action, form, code = step["action"], step["form"], step["code"]
            path = "/play/" + action
            try:
                if step["reopened"]:
                    process.close()
                    port = process.enter_context(resume(binary, assets, save, step["now"]))
                    snapshot(port, save, prior, step["reopened"])
                if code:
                    reject(port, save, path, form, step["status"], code)
                else:
                    page = ok(request(port, path, form))
                    check("receipt revision", f'<span>Save {form["rev"]+1}</span>' in page, True)
                    if action == "allocate":
                        name = NAMES[form["attribute"]].title()
                        state = step["stored"]
                        value = state["stats"][form["attribute"]]
                        receipt = f'+{form["points"]} {name} · New total {value} · {state["attributes"]} unspent'
                        check("character response", "<h1>Character</h1>" in page, True)
                        check("allocation receipt", receipt in page, True)
                snapshot(port, save, expected, step["after"])
                prior = expected
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"step {i} {path} {form} ({code or 'success'}) {exc}") from exc


def compare(binary=None, assets=None, *, game=None):
    command = ["node", "realm/checks/build-reference.mjs"]
    if game is not None:
        command.extend(["--game", str(Path(game).resolve())])
    env = {"PATH": os.environ["PATH"]}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    raw = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, check=True, timeout=120).stdout
    games, summary = prepare(json.loads(raw))
    if binary is not None:
        for group, initial, before, steps in games:
            try:
                replay(binary, assets, group, initial, before, steps)
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"{group} {exc}") from exc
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
    else:
        if not args.binary or not args.assets:
            parser.error("provide BINARY ASSETS or --reference-only")
        print(canonical(compare(args.binary.resolve(), args.assets.resolve(), game=args.game)))
