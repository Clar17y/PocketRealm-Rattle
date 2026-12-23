"""Compare automatic room campaigns against isolated Linux HTTP games.

Run with BINARY ASSET_DIR or --reference-only. Use --game PATH for a local
Git fixture. --sample limits reference-only checks to the lifecycle cases.
Node computes the entire selected transcript before the first game opens.

Python models wire layout, receipts and publication. The synthetic discovery
journal is a precondition. No route simulation, shared events, potions, gear
breakage, capacity overflow or premium time. See vault-world.mjs for services.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess

from compare import ROOT, canonical, check, request
from gear_restart import supplies
from hunt_compare import compare_bytes
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from pack_restart import packed
from upgrade import resume
from world_compare import TRACKS, prefix


HEAD = ("at", "id", "zone", "family", "room", "total", "hp", "stamina", "mana", "level", "mask",
        "seed", "gold")
TAIL = ("complete", "automatic", "elites", "minis", "known", "skill_xp", "character_xp")
STATUS = {"STALE_FORM": 409, "NOT_FOUND": 404, "SITE_DECAYED": 410}


def pr10(inner, last, *, touched=(), recipes=0, latest=1):
    """Wrap PR9 bytes. Supply attempt fields by name and (mob, role, prefix)
    triples in combat order. Status rows are (id, killed, decayed, automatic).
    """
    check("world wrapper", inner.startswith(b"PR9 "), True)
    rows = sorted(touched)
    check("distinct statuses", len({r[0] for r in rows}), len(rows))
    values = [latest, recipes, len(rows)]
    for row in rows:
        check("status width", len(row), 4)
        values.extend(row)
    party = last["party"]
    values.extend(last[k] for k in HEAD)
    values.append(len(party))
    for slot in party:
        check("combat triple", len(slot), 3)
        values.extend(slot)
    values.extend(last[k] for k in TAIL)
    if any(type(v) is not int or not 0 <= v < 2**64 for v in values):
        raise ValueError("expected unsigned PR10 fields")
    return b"PR10 " + " ".join(map(str, values)).encode("ascii") + b" " + inner


def _world(old, zone, previous, home, journey, sites, next_id, goods):
    origin, at = journey["from"], journey["at"]
    old["zone"] = int(zone not in (0, 7))
    old["previous"] = 2 if previous == 11 else 1 - old["zone"]
    old["discovered_at"] = at - 60_000
    j = old["journey"]
    prior_id = old.get("roomLog", [0, 0])[1]
    j.update(progress=20_000, exits=3, sites=[], events=[], next_id=max(3, prior_id+1))
    j["summary"].update(at=at, tier=3, before=19_900, prior_exits=3)
    progress = [journey["after"] if z == origin else 0 for z in TRACKS]
    return prefix(zone, previous, home, 2047, progress=progress, next_id=next_id, recent=1,
                  sites=sites, goods=sorted(goods), journey=journey) + packed(old)


def pr9(slots=((11, 0, 0, 1), (11, 0, 0, 1)), *, zone=2, previous=1, home=0, family=3,
        at=NOW, goods=(), **hero):
    """Build an unplayed single tier-one discovery #3. Defaults are two
    Young Wolves at revision 37. Slots are (mob, role, prefix, room).
    Override supplies() fields via hero and pass PR9 wire rows via goods.
    """
    old = supplies()
    old.update(hero)
    size = min(2, slots[-1][3] - 1)
    row = [3, zone, at, family, size, len(slots), *(n for slot in slots for n in slot)]
    journey = dict(at=at, to=zone, end=zone, offered=100, spent=100, level=1, tier=1,
                   before=0, after=100, revealed=0, skill_xp=0, character_xp=0, lost=0,
                   start_hp=125, end_hp=125, drops=[], events=[[3, 30, 3, family, size, len(slots)]])
    journey["from"] = zone
    return _world(old, zone, previous, home, journey, [row], 4, goods)


def encode(s):
    """Project a complete Node snapshot without mutating the fixture."""
    old = supplies()
    old.update({k: s[k] for k in ("rev", "turns", "hp", "stamina", "mana", "seed", "gold", "recovery",
                                   "melee", "character_xp", "attributes")})
    old.update(turn_at=s["time"], hp_at=s["time"], stamina_at=s["time"], mana_at=s["time"], goods=[0]*7)
    j = old["journey"]
    if s["mask"]:
        check("full kit", s["mask"], 15)
        armor, weapon = s["wear"]
        edits = [[i, 6000-armor, 60] for i in (1, 6, 11) if armor]
        if weapon:
            edits.append([16, 9000-weapon, 90])
        old.update(gear=dict(slots=[1, 6, 11, 16], masks=[0]*3, edits=edits), recipes=0, roomLog=[0]*32)
    else:
        j["gear"] = [0]*20
    if "forest" in s:
        f = s["forest"]
        old.update(recipes=1, roomLog=[
            s["journey"]["at"], 3, 1, 1, 125, 103, 53, 100, f["seed"], 119, 2,
            1, 0, 0, 1, 0, 0, *([0]*9), 1, 1, 0, 0, f["xp"], f["character"]])
    goods = []
    for key, qty in s["stacks"].items():
        i = int(key)
        if i < 5:
            old["extra"][i] = qty
        elif i < 11:
            old["stock"][i-5] = qty
        elif i == 11:
            old["goods"][2] = qty
        else:
            goods.append((i-12, qty, 0))
    for piece, qty in s["gear"].items():
        offset = (int(piece)-1)*5
        if offset < 20:
            j["gear"][offset] += qty
        else:
            goods.append((88+offset-20, qty, 0))
    sites, touched = [], []
    for d in s["sites"]:
        slots = d["slots"]
        sites.append([d["id"], d["zone"], d["at"], d["family"], d["size"], len(slots),
                      *(n for slot in slots for n in slot)])
        if any(d["status"]):
            touched.append((d["id"], *d["status"]))
    inner = _world(old, s["zone"], s["previous"], s["home"], s["journey"], sites, s["next_id"], goods)
    if "last" not in s:
        check("untouched", touched, [])
        return inner
    # The original fixture tracks its starter recipe separately. The
    # PR10 header records the merged snapshot at the latest world fight.
    learned = s["recipes"] | (1 if "forest" in s else 0)
    return pr10(inner, s["last"], touched=touched, recipes=learned)


def prepare(oracle):
    check("clock", oracle["epoch"], NOW)
    inputs, outputs = sha256(), sha256()
    counts = {k: Counter() for k in ("accepted", "refused", "zones", "rooms", "outcomes", "rewards")}
    games = []
    restarts = partial = 0
    for game in oracle["games"]:
        state = game["initial"]
        raw = expected = encode(state)
        check("unplayed", raw.startswith(b"PR9 "), True)
        inputs.update(raw)
        steps = []
        for step in game["steps"]:
            action, form, code = step["action"], step["form"], step["code"]
            check("revision", form["rev"], state["rev"] - int(code == "STALE_FORM"))
            if code == "STALE_FORM":
                previous = steps[-1][0]
                check("duplicate submission", (action, form), (previous["action"], previous["form"]))
            restarts += step["restart"]
            inputs.update(canonical([step["now"], step["restart"], action, form]).encode("ascii"))
            result = step["result"]
            if code:
                check("refusal", (step["stored"], result), (None, None))
                counts["refused"][code] += 1
                status = STATUS.get(code, 400)
            else:
                after = step["stored"]
                status = 200
                check("commit", after["rev"], state["rev"] + 1)
                counts["accepted"][action] += 1
                if action == "world-room":
                    b = after["last"]
                    check("price", state["turns"] - after["turns"], 50*len(b["party"]))
                    check("room identity", (b["id"], b["at"]), (form["site"], step["now"]))
                    counts["zones"][b["zone"]] += 1
                    counts["rooms"][b["total"]] += 1
                    counts["outcomes"][result["outcome"]] += 1
                    if result["outcome"] not in ("cleared", "site_cleared"):
                        partial += int(bool(result["killed"]))
                        check("defeat XP", (b["skill_xp"], b["character_xp"]), (0, 0))
                    loot = result["loot"]
                    check("final only", bool(loot), bool(b["complete"]))
                    if loot:
                        for key in ("recipe", "gear"):
                            if loot[key]:
                                counts["rewards"][key] += 1
                        counts["rewards"]["merged"] += int(loot["writes"] > len(loot["materials"]))
                        counts["rewards"]["skipped"] += int(b["automatic"] < b["total"])
                    else:
                        for key in ("gear", "stacks", "recipes"):
                            check("no early " + key, after[key], state[key])
                else:
                    check("retained history", after.get("last"), state.get("last"))
                state = after
                expected = encode(state)
                check("publication", expected.startswith(b"PR10 " if "last" in state else b"PR9 "), True)
                check("size", len(expected) <= LIMIT, True)
            outputs.update(canonical([status, code, result]).encode("ascii"))
            outputs.update(expected)
            steps.append((step, status, expected))
        games.append((game["group"], raw, steps))
    if not oracle["sample"]:
        check("zones", set(counts["zones"]), set(TRACKS))
        check("room counts", set(counts["rooms"]), {1, 2, 3, 4})
    check("partial defeats", partial >= 3, True)
    check("outcomes", set(counts["outcomes"]),
          {"site_cleared", "cleared", "knockout", "wounded_escape", "clean_escape"})
    check("refusals", set(counts["refused"]), {"STALE_FORM", "NOT_FOUND", "SITE_DECAYED",
          "INSUFFICIENT_TURNS", "IS_RECOVERING", "WRONG_ZONE", "NO_HP"})
    for key in ("recipe", "gear", "merged", "skipped"):
        check("reward " + key, counts["rewards"][key] > 0, True)
    summary = dict(revision=oracle["revision"], sample=oracle["sample"], games=len(games),
                   submissions=sum(len(steps) for _, _, steps in games), restarts=restarts, partial=partial,
                   input_sha256=inputs.hexdigest(), output_sha256=outputs.hexdigest(), **counts)
    return games, summary


def receipt(page, attempt, result):
    """Match the original round log and ordered, merged material grants."""
    content = unescape(re.sub(r"<[^>]*>", " ", page.split("<aside", 1)[0]))
    text = " ".join(content.split())
    for phrase in (f"Site #{attempt['id']}", f"Room {attempt['room']} of {attempt['total']}",
                   f"Spent {50*len(attempt['party'])} turns"):
        check("room receipt " + phrase, phrase in text, True)
    rounds = re.findall(r"\bRound (\d+) (\d+) HP\b", text)
    check("round HP", [(int(i), int(hp)) for i, hp in rounds], list(enumerate(result["history"], 1)))
    if result["outcome"] in ("cleared", "site_cleared"):
        for key, label in (("skill_xp", "Melee"), ("character_xp", "character")):
            check(label + " XP", f"+{attempt[key]:,} {label} XP" in text, True)
    loot = result["loot"]
    materials = loot["materials"] if loot else []
    if loot and (loot["gear"] or loot["recipe"]):
        check("advanced piece", loot["piece"] in text, True)
    end = 0
    for name, quantity in materials:
        phrase = f"{quantity:,} × {name}"
        hits = list(re.finditer(r"([\d,]+) × " + re.escape(name) + r"\b", text))
        check("merged grant " + name, [m.group(0) for m in hits], [phrase])
        check("ordered grant " + name, hits[0].start() >= end, True)
        end = hits[0].end()


def replay(binary, assets, raw, steps):
    history = None
    with fixture(raw) as save, ExitStack() as process:
        for i, (step, status, expected) in enumerate(steps, 1):
            path, form, code = "/play/" + step["action"], step["form"], step["code"]
            try:
                if i == 1 or step["restart"]:
                    process.close()
                    port = process.enter_context(resume(binary, assets, save, step["now"]))
                    with preserved(save):
                        ok(request(port, "/sites"))
                        if history:
                            receipt(ok(request(port, "/room-log")), *history)
                if code:
                    reject(port, save, path, form, status, code)
                else:
                    page = ok(request(port, path, form))
                    compare_bytes(save.read_bytes(), expected)
                    check("receipt revision", re.findall(r"\bSave (\d+)\b", page), [str(form["rev"]+1)])
                    if step["result"]:
                        history = step["stored"]["last"], step["result"]
                        receipt(page, *history)
                    with preserved(save):
                        ok(request(port, "/sites"))
                        if history:
                            receipt(ok(request(port, "/room-log")), *history)
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"step {i} {path} {form} ({code or 'success'}) {exc}") from exc


def compare(binary=None, assets=None, *, game=None, sample=False):
    command = ["node", "realm/checks/vault-world.mjs"]
    if game is not None:
        command.extend(["--game", str(Path(game).resolve())])
    if sample:
        if binary is not None:
            raise ValueError("sample is reference-only")
        command.append("--sample")
    env = {"PATH": os.environ["PATH"]}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    raw = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, check=True, timeout=120).stdout
    games, summary = prepare(json.loads(raw))
    check("case selection", summary["sample"], sample)
    if binary is not None:
        for group, initial, steps in games:
            try:
                replay(binary, assets, initial, steps)
            except (AssertionError, OSError, ValueError) as exc:
                raise AssertionError(f"{group} {exc}") from exc
    return dict(summary, replayed=binary is not None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", nargs="?", type=Path)
    parser.add_argument("assets", nargs="?", type=Path)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    if args.reference_only:
        if args.binary or args.assets:
            parser.error("omit BINARY ASSET_DIR for --reference-only")
        print(canonical(compare(game=args.game, sample=args.sample)))
    else:
        if not args.binary or not args.assets or args.sample:
            parser.error("provide BINARY ASSET_DIR or --reference-only [--sample]")
        print(canonical(compare(args.binary.resolve(), args.assets.resolve(), game=args.game)))
