"""Replay equipment projections in isolated fixed-clock Linux games.

Use BINARY ASSETS or --reference-only [--game PATH]. Node runs the pinned
services and Python prepares every expected save and view before HTTP starts.
All combat precedes the first activation, so PR12 has no retained outfits.
"""
import argparse
from collections import Counter
from contextlib import ExitStack, nullcontext
from hashlib import sha256
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess

from build_compare import prefix as profile
from compare import ROOT, canonical, check, request
from gear_restart import supplies
from hunt_compare import compare_bytes
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from pack_restart import packed
from upgrade import resume
from vault_world import encode as room_save
from world_compare import BASE, prefix


STATUS = {"STALE_FORM": 409, "NOT_FOUND": 404}
BONUSES = {"attack": "attack", "armor": "armor", "health": "health", "dodge": "dodge",
           "accuracy": "accuracy", "magicDefence": "magic defense", "rangedPower": "ranged power",
           "magicPower": "magic power", "luck": "luck", "critChance": "critical chance",
           "critDamage": "critical damage"}


def encode(view):
    s = view["state"]
    points = view["profile"]["attributePoints"]
    old, rack = s["items"][:4], s["items"][4:]
    check("legacy IDs", [r["id"] for r in old], [1, 6, 11, 16])
    goods = sorted([r["id"]-BASE, r["count"], r["stash"]] for r in s["goods"] if r["count"] or r["stash"])
    stored = sorted(r["id"] for r in s["items"] if r["stored"])
    if "vault" in s:
        # The chest award leaves PR10 and the worn starter kit intact.
        check("common chest only", goods in ([], [[233, 1, 0]]), True)
        inner = room_save(dict(s["vault"], rev=s["rev"], character_xp=s["xp"], attributes=points,
                               gear={"34": 1} if goods else {}))
    else:
        hero = supplies()
        hero.update({k: s[k] for k in ("rev", "turns", "gold", "seed", "hp")})
        hero.update(zone=0, previous=1, character_xp=s["xp"], attributes=points, stamina=103, goods=[0]*7)
        hero["melee"].update(xp=s["meleeXp"], points=view["melee"]-1)
        journal = hero["journey"]
        journal.update(progress=20_000, exits=3, next_id=3, sites=[], events=[])
        journal["summary"].update(tier=3, before=19_900, prior_exits=3)
        if s["legacy"]:
            slots = [r["id"] if r["worn"] else 0 for r in old]
            hero.update(gear=dict(slots=slots, masks=[0]*3, edits=[]), recipes=0, roomLog=[0]*32)
        inner = prefix(0, 1, 0, 2047, goods=goods) + packed(hero, gear=stored)

    outer = b""
    if s["next"] > 1:
        words = [s["next"], len(rack)]
        previous = 0
        for r in rack:
            serial, suffix = divmod(r["id"]-1_000_000_000, 1000)
            check("tracked template", suffix, (r["kind"]-1)*5+r["rank"])
            check("unique increasing serials", previous < serial+1 < s["next"], True)
            previous = serial+1
            words.extend((r["id"], r["current"], r["maximum"], int(r["worn"])))
        outer = b"PR12 " + " ".join(map(str, words)).encode("ascii") + b" 0 "
    else:
        check("no activated items", rack, [])
    raw = outer + profile(s["stats"]) + inner
    check("bounded canonical save", len(raw) <= LIMIT and raw.endswith(b"\n") and raw.count(b"\n") == 1, True)
    return raw


def percent(n):
    return f"{round(n*100)}%"


def display(oracle, view):
    """Build independent expectations for the HUD, each item and its controls."""
    s, c, b, hp = view["state"], view["combat"], view["totals"], view["hp"]
    slots = [name.replace("_", " ").capitalize() for name in oracle["slots"]]
    labels = {"Attack": c["attack"], "Accuracy": c["accuracy"],
              "Base damage": f"{c['damageMin']}–{c['damageMax']}", "Armor": c["defence"],
              "Dodge": c["dodge"], "HP bonus": f"+{b['health']}", "Avoidance": view["avoid"], "Speed": c["speed"]}
    if any(r["worn"] and r["current"] for r in s["items"][4:]):
        labels.update({"Critical chance": "+"+percent(b["critChance"]), "Critical damage": "+"+percent(b["critDamage"]),
                       "Magic defense": b["magicDefence"], "Gear luck": f"+{b['luck']}"})
    phrases = [f"{hp['currentHp']} / {hp['maxHp']} HP", f"{view['used']} / {view['capacity']} slots used",
               f"Attack combines Melee {view['melee']} + Strength {s['stats'][1]} + gear {b['attack']}.",
               f"{s['turns']:,} turns · {s['gold']:,} gold"]
    cards, occupied = {}, set()
    for r in [*s["items"], *s["goods"]]:
        if not r.get("count", 1):
            continue
        identity, kind = r["id"], r["kind"]
        t = oracle["templates"][kind-1]
        slot = t["slot"]
        rank = oracle["rarities"][r["rank"]-1].capitalize()
        name = t["name"] if "count" in r else f"{t['name']} #{identity}"
        maximum = r.get("maximum", t["maximum"])
        current = r.get("current", maximum*100)
        parts = [f"<small>{slots[slot-1]} · {rank}</small><h3>{name}</h3>",
                 f"Requires {t['skill'].capitalize()} {t['required']}",
                 f"Durability <b>{current//100}.{current%100:02} / {maximum}</b>"]
        if "count" in r:
            parts.append(f"Pristine × {r['count']} · One copy per action.")
        if r.get("stored"):
            parts.append("Equipped from stash" if r["worn"] else "In stash")
        if not current:
            parts.append("Broken · No bonuses until repaired")
        for key, value in t["stats"].items():
            if value:
                amount = percent(value) if key.startswith("crit") else value
                parts.append(f"<span>+{amount} {BONUSES[key]}</span>")
        controls = []
        if r.get("worn"):
            check("unique slot", slot in occupied, False)
            occupied.add(slot)
            controls.append(("unequip", str(s["rev"]), "slot", str(kind if kind <= 4 else 100+slot)))
        elif view["gates"][str(kind)] == "OK":
            controls.append(("equip", str(s["rev"]), "item", str(identity)))
        elif t["skill"] in ("magic", "ranged"):
            # Keep the historical transcript stable. The active game
            # explains how to train these skills on the same card.
            parts.append(f"{t['skill'].capitalize()} is locked at level 1.")
        else:
            parts.append("before equipping.")
        cards[str(identity)] = (parts, controls)
    empty = [str(i) for i in range(1, 13) if i not in occupied]
    return dict(rev=s["rev"], hp=hp, profile=view["profile"], labels=labels, phrases=phrases,
                cards=cards, empty=empty)


def prepare(oracle):
    check("clock", oracle["epoch"], NOW)
    inputs, outputs = sha256(), sha256()
    accepted, refused = Counter(), Counter()
    games, eligible, below, locked = [], set(), set(), set()
    restarts = 0
    for game in oracle["games"]:
        group, view = game["group"], game["initial"]
        initial = expected = encode(view)
        before = page = display(oracle, view)
        inputs.update(canonical([group, NOW]).encode())
        inputs.update(initial)
        outputs.update(canonical(before).encode())
        steps = []
        for step in game["steps"]:
            action, form, code = step["action"], step["form"], step["code"]
            check("revision", form["rev"], page["rev"]-int(code == "STALE_FORM"))
            if code == "STALE_FORM":
                previous = steps[-1][0]
                check("resubmit", (action, form), (previous["action"], previous["form"]))
            if group.endswith(("-equal", "-below")) or group == "locked":
                kind = 5 + (form["item"]-BASE-88)//5
                if group == "locked":
                    locked.add(kind)
                elif group.endswith("-below"):
                    below.add(kind)
                else:
                    eligible.add(kind)
                check("service gate", code or "OK", view["gates"][str(kind)])
            restarts += step["restart"]
            inputs.update(canonical([step["restart"], action, form]).encode())
            if code:
                refused[code] += 1
                status = STATUS.get(code, 400)
            else:
                accepted[action] += 1
                status = 200
            check("publication", "after" in step, not code and step.get("cost") != 0)
            if "after" in step:
                view = step["after"]
                expected = encode(view)
                page = display(oracle, view)
                check("one commit", page["rev"], form["rev"]+1)
                if action == "sell-gear" and form["item"] >= 1_000_000_000:
                    check("retain empty rack", expected.startswith(b"PR12 2 0 0 PR9 "), True)
            receipt = ""
            if "equipped" in step:
                receipt = f"#{step['equipped']}</div>"
            elif "cost" in step:
                receipt = (f"Spent {step['cost']} turns" if step["cost"] else
                           "already at full durability · No turns spent")
            elif "gold" in step:
                receipt = f"+{step['gold']} gold"
            elif "loot" in step:
                receipt = step["loot"]
            outputs.update(canonical([status, code, receipt, page]).encode())
            outputs.update(expected)
            steps.append((step, status, receipt, expected, page))
        games.append((group, initial, before, steps))
    check("below vs equal", below, eligible)
    check("every advanced drop", eligible | locked, set(range(5, 37)))
    check("gated", (len(eligible), sorted(locked)), (24, [10, 11, 21, 22, 30, 31, 32, 35]))
    pages = [p for _, _, _, steps in games for *_, p in steps]
    check("all reachable slots", min(len(p["empty"]) for p in pages), 2)
    check("peak HP bonus", max(int(p["labels"]["HP bonus"]) for p in pages), 32)
    summary = dict(revision=oracle["revision"], games=len(games), submissions=len(pages), restarts=restarts,
                   eligible=len(eligible), below=len(below), locked=len(locked), accepted=accepted, refused=refused,
                   input_sha256=inputs.hexdigest(), output_sha256=outputs.hexdigest())
    return games, summary


def observe(port, save, view):
    with preserved(save):
        for path, key in (("hp", "hp"), ("player/attributes", "profile")):
            check(path, json.loads(ok(request(port, "/api/v1/"+path))), view[key])
        page = unescape(ok(request(port, "/equipment")))
        check("revision", re.findall(r"\bSave (\d+)\b", page), [str(view["rev"])])
        for phrase in view["phrases"]:
            check(phrase, phrase in page, True)
        for name, value in view["labels"].items():
            check(name, re.findall(r"<span>"+name+r" <b>([^<]+)</b></span>", page), [str(value)])
        check("empty slots", re.findall(r'href="/catalog#slot-(\d+)"', page), view["empty"])
        cards = re.findall(r'<article class="piece" id="gear-(\d+)">(.*?)</article>', page, re.S)
        check("inventory IDs", sorted(key for key, _ in cards), sorted(view["cards"]))
        for key, html in cards:
            parts, controls = view["cards"][key]
            for part in parts:
                if part in ("Ranged is locked at level 1.", "Magic is locked at level 1."):
                    requirement = parts[1].removeprefix("Requires ")
                    check("skill gate", requirement.split()[0], part.split()[0])
                    check("no obsolete lock message", part in html, False)
                    part = f"Train with a matching weapon to reach {requirement} before equipping."
                check(f"gear {key} {part}", part in html, True)
            actual = re.findall(r'action="/play/(equip|unequip)">\s*<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0">'
                                r'<input type="hidden" name="(item|slot)" value="(\d+)">', html)
            check(f"gear {key} controls", actual, controls)


def replay(binary, assets, initial, before, steps):
    with fixture(initial) as save, ExitStack() as process:
        for i, (step, status, receipt, expected, page) in enumerate(steps, 1):
            path, form, code = "/play/"+step["action"], step["form"], step["code"]
            try:
                if i == 1 or step["restart"]:
                    process.close()
                    port = process.enter_context(resume(binary, assets, save, NOW))
                    observe(port, save, before)
                if code:
                    reject(port, save, path, form, status, code)
                else:
                    with preserved(save) if step.get("cost") == 0 else nullcontext():
                        body = unescape(ok(request(port, path, form)))
                    check("receipt revision", re.findall(r"\bSave (\d+)\b", body), [str(page["rev"])])
                    if receipt:
                        check("receipt "+receipt, receipt in body, True)
                compare_bytes(save.read_bytes(), expected)
                observe(port, save, page)
                before = page
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"step {i} {path} {form} ({code or 'success'}) {exc}") from exc


def compare(binary=None, assets=None, *, game=None):
    command = ["node", "realm/checks/outfit-world.mjs"]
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
                replay(binary, assets, initial, before, steps)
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
    elif not args.binary or not args.assets:
        parser.error("provide BINARY ASSETS or --reference-only")
    else:
        print(canonical(compare(args.binary.resolve(), args.assets.resolve(), game=args.game)))
