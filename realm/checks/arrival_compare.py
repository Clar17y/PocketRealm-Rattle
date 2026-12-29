"""Compare pinned creation and passive reads with private Linux campaigns.

Use BINARY ASSETS or --reference-only, optionally with --game PATH. All
expected bytes and views are prepared before starting a server. The oracle
owns first-day values. Wire IDs, revisions and later actions are local checks.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from build_compare import NAMES
from compare import ROOT, canonical, check, encode as root_save, request, server, unchanged
from hunt_compare import compare_bytes, encode as hunt_save
from kessa_compare import CLAIM, prefix
from lifecycle import HERO, NOW, error, fixture, ok, preserved
from work_bench import town


BUCKLER = 1_000_000_676  # common template 136, serial 1
BOW = 1_000_001_206      # common template 42, serial 2
CREATE = "/play/create"


def reference(game=None):
    command = ["node", "realm/checks/arrival-reference.mjs"]
    if game is not None:
        command.extend(["--game", str(Path(game).resolve())])
    env = {"PATH": os.environ["PATH"]}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    raw = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, check=True, timeout=120).stdout
    return json.loads(raw)


def initial(o, name=None):
    """Project one named creation onto the existing field, workshop and hunt layout."""
    name = o["name"] if name is None else name
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", name):
        raise ValueError("invalid local character name")
    check("clock", o["timestamp"], NOW)
    check("zones", [z["id"] for z in o["discovered"]], ["zones.millbrook", "zones.forestEdge"])
    check("route", [o["previous"], o["location"]], o["discovered"])
    bank = o["turns"]
    hero = dict(turns=bank["stored"], carry=bank["storedCarry"], turn_at=bank["lastRegenAt"],
                champion_until=0, recovery=o["hp"]["recoveryCost"] or 0)
    for key in ("hp", "stamina", "mana"):
        hero[key] = o[key]["stored"]
        hero[key + "_at"] = o[key]["lastRegenAt"]
    s = town(hero, 1)
    s.update(name=name, tutorial=o["tutorial"]["step"], stats=o["attributes"].copy(),
             zone=1, discovered_at=o["timestamp"], gold=o["gold"], character_xp=o["xp"],
             attributes=o["unspent"], extra=[0]*5, last=[0]*12,
             records=[dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0]*11) for _ in range(11)])
    skills = {r["name"]: dict(xp=r["xp"], window=r["dailyXpGained"],
                              reset_at=r["lastXpResetAt"], points=0) for r in o["skills"]}
    s["skills"] = [skills[k] for k in ("mining", "woodcutting", "foraging")]
    s["work"] = [skills[k] for k in ("refining", "alchemy")]
    s["melee"] = skills["melee"]
    s["practice"] = [skills[k][field] for k in ("ranged", "magic")
                     for field in ("xp", "window", "reset_at", "points")]
    for i, node in enumerate(o["nodes"]):
        s["nodes"][i] = dict(remaining=node["remainingCapacity"], decayed=node["decayedCapacity"])
    site, = o["sites"]
    mob, = site["mobs"]
    check("site keys", (site["familyId"], site["size"], mob["mobTemplateId"], mob["role"], mob["prefix"]),
          ("families.vermin", "small", "mobs.fieldMouse", "trash", None))
    s["site"] = [3, site["discoveredAt"], 0, 0, 1, 1, 0, 0, mob["room"]]
    item, = o["equipment"]["equipped"]
    check("off hand", (item["template"]["id"], item["rarity"], item["inStash"]),
          ("starter_wayfinder_buckler", "common", False))
    s["rack"] = [[BUCKLER, item["currentDurability"] * 100, item["maxDurability"], 1]]
    return s


def encode(s):
    """PR14 with no past fights, rooms or journeys, including after first spend."""
    tag, inner = hunt_save(s).rstrip(b"\n").split(b" ", 1)
    check("hunt layout", tag, b"PR4")
    # The old journey helper requires a report. Here a single zero follows
    # the singleton site, with no invented events, drops or historical build.
    journal = [0, 0, 4, *([0]*20), 0, 1, *s["site"], 0]
    rack = s["rack"]
    stats = [s["stats"][k] for k in NAMES]
    return (f'PR14 {s["name"]} {NOW} {s["tutorial"]} '.encode("ascii")
            + prefix("PR13", [*s["practice"], 0, 0])
            + prefix("PR12", [len(rack)+1, len(rack), *(n for item in rack for n in item), 0])
            + (prefix("PR11", [*stats, 0]) if any(stats) else b"")
            + b"PR5 " + inner + b" " + b" ".join(str(n).encode("ascii") for n in journal) + b"\n")


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def api(o, s, read):
    # No action here changes pool maxima, regen clocks or combat skill levels.
    resources = {}
    for key in ("stamina", "mana"):
        pool = o[key]
        resources[key] = dict(current=read[key], **{k: pool[k] for k in
                              ("max", "regenPerRound", "regenPerSecond", "restHealPerTurn")})
        resources["last" + key.title() + "RegenAt"] = iso(s[key + "_at"])
    hp = o["hp"]
    turns, wait = read["turns"], o["turns"]["timeToCapMs"]
    if s["turn_at"] != NOW:  # Gather and its reload are both at the final oracle instant.
        turns = s["turns"]
        wait = (o["turns"]["cap"] - turns) * 1000
    return {
        "player/attributes": dict(characterLevel=o["level"], characterXp=s["character_xp"],
                                  attributes=s["stats"], attributePoints=s["attributes"]),
        "hp": dict(currentHp=read["hp"], maxHp=hp["max"], regenPerSecond=hp["regenPerSecond"],
                   lastHpRegenAt=iso(s["hp_at"]), isRecovering=hp["isRecovering"], recoveryCost=hp["recoveryCost"]),
        "resources": resources,
        "turns": dict(currentTurns=turns, timeToCapMs=wait, lastRegenAt=iso(s["turn_at"])),
    }


def prepare(o):
    reads = o["projections"]
    check("projection times", [r["seconds"] for r in reads], [0, 1, 10, 60])
    first, other = o["name"], o["name"].lower()
    states = {name: initial(o, name) for name in (other, first)}
    check("case-sensitive names", len(states), 2)
    rounds = []
    digest = sha256()

    def observe(s, path=None, form=None):
        raw, view = encode(s), api(o, s, read)
        digest.update(canonical([now, path, form, view]).encode())
        digest.update(raw)
        steps.append((s, path, form, raw, view))

    for read in reads:
        now = NOW + 1000 * read["seconds"]
        steps = []
        rounds.append((now, steps))
        for s in states.values():
            if now == NOW:
                observe(s, CREATE, dict(name=s["name"]))
            else:
                observe(s)

    def act(name, action, **controls):
        before = states[name]
        after = deepcopy(before)
        after["rev"] += 1
        if action == "tutorial":
            after["tutorial"] = controls["step"]
        elif action == CLAIM:
            after["rack"].append([BOW, 7000, 70, 0])
        elif action == "allocate":
            after["stats"][NAMES[controls["attribute"]]] += controls["points"]
            after["attributes"] -= controls["points"]
        else:
            # Same single mining roll as field_bench, but starting above the free cap.
            check("first gather", (action, controls), ("gather", dict(node=0, turns=30)))
            after.update(turns=read["turns"]-30, turn_at=now, carry=read["carry"], character_xp=1)
            after["nodes"][0]["remaining"] -= 1
            after["skills"][0].update(xp=5, window=5)
            after["stock"][0] = 1
            after["seed"] = (before["seed"] * 1_664_525 + 1_013_904_223) % 2**32
            after["stock"][3] = int(after["seed"] / 2**32 < .03)
        states[name] = after
        observe(after, f"/c/{name}/play/{action}", dict(player=name, rev=before["rev"], **controls))

    act(first, "tutorial", step=1)
    act(other, "tutorial", step=14)
    act(first, CLAIM, style=1)
    act(first, "allocate", attribute=1, points=2)
    act(first, "allocate", attribute=2, points=3)
    act(other, "gather", node=0, turns=30)
    check("last point without Vitality", (states[first]["attributes"], states[first]["stats"]["vitality"]), (0, 0))
    steps = []
    rounds.append((now, steps))
    for s in states.values():
        observe(s)
    return rounds, dict(revision=o["revision"], games=len(states), projections=len(reads),
                        skills=len(o["skills"]), restarts=len(rounds)-1,
                        snapshots=sum(len(batch) for _, batch in rounds),
                        writes=sum(path is not None for _, batch in rounds for _, path, *_ in batch),
                        oracle_sha256=sha256(canonical(o).encode()).hexdigest(),
                        initial_sha256=sha256(encode(initial(o))).hexdigest(), output_sha256=digest.hexdigest())


def identity(page, s):
    name = s["name"]
    check("revision", re.findall(r"\bSave (\d+)\b", page), [str(s["rev"])])
    check("named page", f'href="/c/{name}/character">{name}</a>' in page, True)
    for action, body in re.findall(r'<form [^>]*action="([^"]+)"[^>]*>(.*?)</form>', page, re.S):
        check("form destination", action.startswith(f"/c/{name}/play/"), True)
        fields = re.findall(r'name="(\w+)" value="([^"]*)"', body)
        check(action, fields[:2], [("player", name), ("rev", str(s["rev"]))])


def snapshot(send, o, s, view):
    base = "/c/" + s["name"]
    for route, expected in view.items():
        path = base + "/api/v1/" + route
        check(path, canonical(json.loads(ok(send(path)))), canonical(expected))

    def page(route):
        html = ok(send(base + route))
        identity(html, s)
        return html

    home = page("/")
    check("current location", f'<h1>{o["location"]["name"]}</h1>' in home, True)
    check("turn bank", f'{view["turns"]["currentTurns"]:,} <span>/ {o["turns"]["cap"]:,}</span>' in home, True)
    check("deposits", re.findall(r'id="spot-(\d+)">[^<]*<img [^>]*>\s*<div><h2>([^<]+)</h2>.*?<br>(\d+) remaining', home),
          [(str(i), node["resourceType"], str(s["nodes"][i]["remaining"])) for i, node in enumerate(o["nodes"])])
    check("gather offers", re.findall(r'name="node" value="(\d+)"', home), ["0", "1"])
    claimed = len(s["rack"]) == 2
    choices = {0: ["1", "14"], 1: ["2", "14"] if claimed else ["14"], 14: []}
    check("guide choices", re.findall(r'name="step" value="(\d+)"', home), choices[s["tutorial"]])
    check("discovered", re.findall(r'id="place-(\d+)"><h3>([^·]+) ·', page("/map")),
          [(str(i), zone["name"]) for i, zone in enumerate(o["discovered"])])
    sites = page("/sites")
    check("singleton site", re.findall(r'id="site-(\d+)"', sites), ["3"])
    check("one mouse", sites.count(o["sites"][0]["mobs"][0]["name"]), 1)
    check("site name", o["sites"][0]["name"] in sites, True)
    check("site forms", re.findall(rf'action="{base}/play/([a-z-]+)"[^>]*>(?:(?!</form>)[\s\S])*?name="site" value="(\d+)"', sites),
          [("room", "3"), ("site-start", "3"), ("abandon", "3")])
    check("empty journey", "<h1>No journeys yet</h1>" in page("/journey"), True)
    check("empty hunt", "<h1>No encounters yet</h1>" in page("/encounter"), True)

    character = page("/character")
    for key, label in (("hp", "HP"), ("stamina", "stamina"), ("mana", "mana")):
        current = view["hp"]["currentHp"] if key == "hp" else view["resources"][key]["current"]
        check(label, f'{current} / {o[key]["max"]} {label}' in character, True)
    check("attributes", re.findall(r"<h3>(\w+)</h3><strong>(\d+)</strong>", character),
          [(k.title(), str(s["stats"][k])) for k in NAMES])
    check("allocation offers", character.count(f'action="{base}/play/allocate"'), 6 if s["attributes"] else 0)
    stats = o["equipment"]["stats"]
    check("unarmed accuracy", f'Accuracy <b>{stats["accuracy"] + s["stats"]["strength"]}</b>' in character, True)
    check("gear health", f'HP bonus <b>+{stats["health"]}</b>' in character, True)
    rows = re.findall(r"<h2>(\w+) · Level (\d+)</h2>\s*<p>(\d+) XP · (\d+) talent points? earned", page("/skills"))
    check("skill ledger", sorted(rows), sorted(
        (r["name"].title(), str(r["level"]), str(s["skills"][0]["xp"] if r["name"] == "mining" else r["xp"]), "0")
        for r in o["skills"]))

    equipment = page("/equipment")
    check("owned gear", re.findall(r'id="gear-(\d+)"', equipment), [str(row[0]) for row in s["rack"]])
    check("worn buckler", 'name="slot" value="102"' in equipment, True)
    check("catalog", 'id="template-136" class="owned"' in page("/catalog"), True)
    check("durability", re.findall(r"Durability <b>([\d.]+ / \d+)</b>", equipment),
          [f"{current/100:.2f} / {maximum}" for _, current, maximum, _ in s["rack"]])
    check("Kessa offers", page("/weapons").count(f'action="{base}/play/{CLAIM}"'), 0 if claimed else 3)
    used = sum(bool(n) for n in s["stock"]) + int(claimed)
    inventory = page("/inventory")
    check("inventory", f"{used} / 24 slots used" in inventory, True)
    check("off hand item", f'{o["equipment"]["equipped"][0]["template"]["name"]} #{BUCKLER}' in equipment, True)
    for index, label in ((0, "Copper Ore"), (1, "Oak Log"), (3, "Rough Ruby")):
        check(label, label in inventory, bool(s["stock"][index]))


def replay(binary, assets, o, rounds):
    digest = sha256()
    saves = {}

    def send(path, form=None):
        status, body = request(port, path, form)
        digest.update(canonical([now, path, form, status, len(body)]).encode())
        digest.update(body)
        return status, body

    def verify():
        check("named files", sorted(root.parent.glob("character-*.save")), sorted(saves))
        for file, (previous, raw) in saves.items():
            unchanged(file, previous)
            compare_bytes(file.read_bytes(), raw)

    def roster():
        html = ok(send("/characters"))
        check("creation form", html.count(f'action="{CREATE}"'), 1)
        check("roster", re.findall(r'href="/c/([^/"]+)/"', html),
              sorted(file.stem.removeprefix("character-") for file in saves))
        verify()

    with fixture(root_save(17, HERO, epoch=NOW)) as root, preserved(root):
        for now, steps in rounds:
            with server(binary, assets, root.parent, now) as port:
                roster()
                if now == NOW:
                    error(send(CREATE, dict(name="xy")), 400, "INVALID_NAME")
                    roster()
                for s, path, form, raw, view in steps:
                    name = s["name"]
                    file = root.parent / f"character-{name}.save"
                    try:
                        if path:
                            receipt = ok(send(path, form))
                            identity(receipt, s)
                            if path == CREATE:
                                check("created at Forest Edge", f'<h1>{o["location"]["name"]}</h1>' in receipt, True)
                            actual = file.read_bytes()
                            check("no fights or salvage on arrival", b"PR51" in actual.split(), False)
                            compare_bytes(actual, raw)
                            digest.update(actual)
                            saves[file] = file.stat(), raw
                        else:
                            check("reloaded projection", saves[file][1], raw)
                        verify()
                        snapshot(send, o, s, view)
                        if path and path.endswith("/" + CLAIM):
                            error(send(path, form), 409, "STALE_FORM")
                        verify()
                    except (AssertionError, OSError, ValueError) as exc:
                        raise AssertionError(f"{name} at {now} {path or 'read'} {form}: {exc}") from exc
                if now == NOW:
                    name = o["name"]
                    error(send(CREATE, dict(name=name)), 409, "NAME_TAKEN")
                    error(send(f"/c/{name}/play/tutorial", dict(player=name.lower(), rev=1, step=1)),
                          400, "WRONG_CHARACTER")
                roster()
            verify()
    return digest.hexdigest()


def compare(binary=None, assets=None, *, game=None):
    oracle = reference(game)
    rounds, summary = prepare(oracle)
    if binary is not None:
        summary["replay_sha256"] = replay(binary, assets, oracle, rounds)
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
