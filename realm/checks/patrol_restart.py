"""Offline PR20 projections and fixed-clock Linux HTTP checks.

python3 -B realm/checks/patrol_restart.py --reference-only [--game PATH]
python3 -B realm/checks/patrol_restart.py BINARY ASSETS [--game PATH]

The bag, known paths, prior progress, levels and equipment are synthetic.
Resolve the entire original-engine transcript before launching a local server.
Inventory always fits except for explicitly rejected proposals.
"""
import argparse
from collections import Counter
from contextlib import ExitStack, nullcontext
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from arrival_restart import BUCKLER, FIRST, ROOT as ROOT_SAVE, SECOND, scoped, sibling, unread, untouched
from artisan_restart import PIN, ledger
from build_restart import journal, player
from compare import ROOT, canonical, check, request
from gear_restart import REMOVE
from hunt_compare import compare_bytes
from hunt_restart import patch
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, refused_start, reject
from outfit_restart import logs_match, rack, tracked, worn
from pack_restart import packed
from rotations_restart import POST, Editor, library, record, slot
from site_bench import initial
from styles_restart import practice
from talents_restart import BUY, RESET, book, race
from upgrade import resume
from world_compare import BASE, prefix
from world_restart import EXPLORE, TRAVEL


LANES = ("forest", "world", "travel")
PROFILE_BITS = dict(forest=4, world=32, travel=16)
LOCAL_KEYS = (14, 15, 16, 17, 18, 1, 2, 3, 4, 5, 6, 9)


def reference(game):
    if game is None:
        game = ROOT / "game" if (ROOT / "game" / ".git").exists() else ROOT.parent / "turns-lab"
    command = ["node", Path(__file__).with_name("patrol-plans.mjs"), "--game", game]
    data = json.loads(subprocess.check_output(command, stdin=subprocess.DEVNULL, timeout=120))
    check("original revision", data["revision"], PIN)
    return data


def archive(start, trip):
    fights = trip["fights"]
    if not fights:
        return "0"
    steps = record(1, "Patrol", *(slot(i) for i in start["actions"])).split(" ", 4)[4]
    fire = int(34 in start["actions"] and not trip["reset"])
    words = [len(fights), start["stamina"], start["mana"], start["gold"], 0, 0, fire, 0,
             *start["stock"], steps]
    for f in fights:
        words.extend([f["seed"], *f["paid"]])
    return " ".join(map(str, words))


def history(rows):
    if not rows:
        return b""
    flags = sum(1 << i for i, lane in enumerate(LANES) if lane in rows)
    body = " ".join(rows[lane] for lane in LANES if lane in rows)
    return f"PR20 {flags} {body} ".encode("ascii")


def skill(player, index):
    return player["xp"][index], player["windows"][index], NOW, player["levels"][index]-1


@dataclass
class Step:
    path: str
    form: dict
    raw: bytes
    trip: dict | None = None


class Campaign:
    """Project the three independent reports over a quiet Forest Edge PR5."""
    experience = range(80, 270)  # The character stays at level two.

    def __init__(self, game, sword, automatic=False):
        self.name = "automatic" if automatic else game["name"]
        p = self.player = game["initial"]
        self.owner = FIRST if p["named"] else ""
        self.sword = sword
        self.steps = []
        self.slots = []
        self.fire = False
        self.equipped = bool(p["weapon"])
        self.practice = self.equipped
        self.opening = 0
        self.forms, self.gear, self.rows = {}, {}, {}
        self.entries, self.goods = {}, Counter()
        self.world = game["trips"][0]["lane"] == "world"
        self.position = (2, 1)
        self.travel = self.remote = None
        self.older = 1
        s = self.base = initial()
        # One millisecond earns no resource. Exploration still writes all
        # three clocks, unlike a paid trip that encounters no opponents.
        s.update(hp_at=NOW-1, stamina_at=NOW-1, mana_at=NOW-1)
        j = s["journey"]
        j.update(progress=30000, exits=3, sites=[], next_id=3, events=[])
        j["summary"].update(before=29900, prior_exits=3, tier=4)
        if self.owner:
            s.update(attributes=6, discovered_at=NOW, hp_at=NOW, stamina_at=NOW, mana_at=NOW)
            for node, count in zip(s["nodes"], (6, 6, 0)):
                node["remaining"] = count
            j.update(next_id=4, sites=[dict(id=3, at=NOW, family=0, size=0, count=1, slots=[1, 0, 0, 1])])
            j["summary"].update(start_hp=100, end_hp=100)
        self.before = self.encode()
        if not automatic:
            if 34 in p["actions"]:
                self.fire = True
                self.post(BUY, node=36)
            for action in p["actions"]:
                self.slots.append(slot(action))
                if len(self.slots) == 1:
                    self.post(POST+"new", name="Patrol", **self.slots[-1])
                else:
                    self.post(POST+"add", id=1, **self.slots[-1])
        for t in game["trips"]:
            if t["reset"] and self.fire:
                self.reset()
            self.play(t)
        if self.name in ("legacy", "named"):
            if self.fire:
                self.reset()
            if self.equipped:
                self.equipped = False
                self.post(REMOVE, slot=101)
            self.slots = [slot(3)]
            self.post(POST+"set", id=1, **self.slots[0])

    def reset(self):
        self.fire = False
        self.base["turns"] -= 50000
        self.post(RESET)

    def post(self, path, trip=None, **fields):
        form = dict(rev=self.base["rev"], **fields)
        if self.owner:
            path = f"/c/{self.owner}" + path
            form = dict(player=self.owner, **form)
        self.base["rev"] += 1
        self.steps.append(Step(path, form, self.encode(), trip))

    def encode(self):
        p, s = self.player, self.base
        s.update({k: p[k] for k in ("hp", "stamina", "mana", "seed", "gold")})
        s["melee"] = dict(zip(("xp", "window", "reset_at", "points"), skill(p, 0)))
        check("other potions", p["stock"][2:], [0]*11+[2 if p["crafted"] else 0])
        s["goods"][2:4] = p["stock"][:2]
        head = history(self.rows)
        if p["crafted"]:
            head += b"PR19 1 " + ledger([(4, 15, 15, NOW, 0)], [(BASE+280, 2, 0, 0)])
        if self.slots:
            head += library(2, 1, record(1, "Patrol", *self.slots))
        if self.fire:
            head += book(36)
        if self.owner:
            head += f"PR14 {self.owner} {NOW} 0 ".encode()
        if self.practice:
            head += practice(skill(p, 1), skill(p, 2), self.opening, self.forms)
        if self.owner:
            bow = (tracked(2, 42), p["condition"], 70, int(self.equipped))
            head += rack(3, [(*BUCKLER[:3], 0), bow], self.gear)
        if p["crafted"]:
            blade = (tracked(1, self.sword["kind"]), p["condition"], self.sword["maximum"], 3, self.sword["code"])
            head += rack(2, [blade], self.gear)
        if self.world:
            entries = [[mob, r["hp"], r["maximum"], r["damaged_at"], r["mask"], *r["kills"]]
                       for mob, r in sorted(self.entries.items())]
            goods = [[k, n, 0] for k, n in sorted(self.goods.items())]
            head += prefix(*self.position, 0, 15, progress=[p.get("progress", 0)]+[0]*7,
                           recent=int(self.remote is not None), goods=goods, entries=entries,
                           trip=self.travel, journey=self.remote)
        raw = head + packed(s, stacks=[(9, 3, self.older)])
        check("campaign bound", len(raw) <= LIMIT, True)
        return raw

    def play(self, t):
        s, start, end = self.base, self.player, t["end"]
        lane, fights = t["lane"], t["fights"]
        check("departure", t["levels"], start["levels"])
        check("gold", start["gold"]-t["lost"], end["gold"])
        check("budget", s["turns"] >= t["offered"], True)
        stopped = fights and fights[-1]["result"] != 1
        check("net charge", t["spent"], fights[-1]["turn"] if stopped else t["offered"])
        check("floor each grant", t["character"], sum(n*3//10 for f in fights for n in f["paid"]))
        for i in range(3):
            paid = sum(f["paid"][i] for f in fights)
            for key in ("xp", "windows"):
                check(key, end[key][i], start[key][i]+paid)
        if self.slots:
            self.rows[lane] = archive(start, t)
            self.practice = True
        else:
            check("automatic control is quiet", fights, [])
        bit = PROFILE_BITS[lane]
        weapon = start["weapon"]
        broken = weapon if not start["condition"] else 0
        form = (*t["levels"][1:], broken)
        if form != (1, 1, 0):
            self.forms[bit] = form
        if weapon and not broken:
            self.gear[bit] = worn(self.sword["code"] if start["crafted"] else weapon)
        drops, events = Counter(), []
        for f in fights:
            mob, variant = f["mob"], f["prefix"]
            row = s["records"][mob] if mob < 11 else self.entries.setdefault(
                mob, dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0]*11))
            row["mask"] |= 1 << variant
            if f["result"] == 1:
                row["kills"][variant] += 1
            elif lane != "travel" and 0 < f["enemy"] < f["maximum"]:
                row.update(hp=f["enemy"], maximum=f["maximum"], damaged_at=NOW)
            for i, n in zip(f["loot"][::2], f["loot"][1::2]):
                drops[i] += n
                if i < 5:
                    s["extra"][i] += n
                elif i < 11:
                    s["stock"][i-5] += n
                elif i > 11:
                    self.goods[i-12] += n
            events.append([1, f["turn"], mob, variant, f["elite"], f["result"], f["rounds"], f["hp"]])
        used = sum(f["consumed"][0] for f in fights)
        check("departure stock", used <= start["stock"][0], True)
        check("carried stock", end["stock"], [start["stock"][0]-used+drops[11], *start["stock"][1:]])
        self.older = max(0, self.older-used)
        s["turns"] -= t["spent"]
        if fights or lane != "travel":
            s.update(hp_at=NOW, stamina_at=NOW, mana_at=NOW)
        s["character_xp"] += t["character"]
        check("character level", s["character_xp"] in self.experience, True)
        if not end["hp"]:
            s.update(recovery=t.get("maximum", 125), zone=0, previous=2)
            self.position = (0, 11)
        self.player = end
        summary = dict(at=NOW, before=t["before"], offered=t["offered"], spent=t["spent"], tier=t["tier"],
                       lost=t["lost"], start_hp=start["hp"], end_hp=end["hp"], character_xp=t["character"],
                       skill_xp=sum(sum(f["paid"]) for f in fights))
        if lane == "forest":
            self.opening = t["levels"][0] if self.practice else 0
            s["journey"].update(progress=t["after"], summary=dict(summary, prior_exits=3),
                                events=[[turn, kind, *rest] for kind, turn, *rest in events],
                                drops=[drops[i] for i in range(12)])
        else:
            self.world = True
            rewards = [[LOCAL_KEYS[i] if i < 12 else BASE+i-12, n] for i, n in drops.items()]
            log = dict(summary, level=t["levels"][0], after=t["after"], revealed=0, events=events,
                       drops=rewards, end=self.position[0], **{"from": 1 if lane == "travel" else 2, "to": 2})
            if lane == "travel":
                self.travel = log
                self.post(TRAVEL, t, destination=2)
                return
            self.remote = log
        self.post(EXPLORE, t, tier=t["tier"], turns=t["offered"])


def browsed(path, form):
    """What the browser sends. An exploration also says what to look for, here nothing."""
    if not path.endswith(EXPLORE):
        return form
    *others, turns = form.items()
    return dict([*others, ("focus", 0), turns])


def check_form(port, game, step):
    travel = step.path.endswith(TRAVEL)
    form = browsed(step.path, step.form)
    path = (f"/c/{game.owner}" if game.owner else "") + ("/map" if travel else "/explore")
    reply = request(port, path)
    page = Editor(scoped(reply, game.owner, step.form["rev"]).html if game.owner else ok(reply))
    matches = []
    for action, fields in page.forms:
        if action != step.path:
            continue
        if [f["name"] for f in fields] != list(form):
            continue
        if not all(f["value"] == str(form[f["name"]]) for f in fields if f.get("type") == "hidden" or f["name"] == "focus"):
            continue
        matches.append(fields)
    check("matching journey form", len(matches), 1)
    if not travel:
        turns = matches[0][-1]
        check("offer bounds", int(turns["min"]) <= form["turns"] <= int(turns["max"]), True)
        check("tier offered", str(form["tier"]) in matches[0][-3]["options"], True)


def replay(binary, assets, game, counts):
    logs = {}
    scope = f"/c/{game.owner}" if game.owner else ""
    with fixture(ROOT_SAVE if game.owner else game.before) as save:
        target = sibling(save, game.owner) if game.owner else save
        if game.owner:
            target.write_bytes(game.before)
        with untouched(save, game.owner) if game.owner else nullcontext():
            with ExitStack() as servers:
                port = servers.enter_context(resume(binary, assets, save, NOW))
                for step in game.steps:
                    attempt = step.path, browsed(step.path, step.form)
                    if step.trip:
                        with preserved(target):
                            check_form(port, game, step)
                        if game.owner and not logs:
                            reject(port, target, step.path, attempt[1] | dict(player=SECOND), 400, "WRONG_CHARACTER")
                            counts["WRONG_CHARACTER"] += 1
                        if game.owner and step.path.endswith(TRAVEL):
                            unread(port, *attempt, target)
                            compare_bytes(target.read_bytes(), step.raw)
                            servers.close()
                            port = servers.enter_context(resume(binary, assets, save, NOW))
                            reject(port, target, *attempt, 409, "STALE_FORM")
                            counts["STALE_FORM"] += 1
                            counts["lost_reply"] += 1
                        elif game.name == "legacy" and not logs:
                            race(port, [attempt, attempt])
                            counts["STALE_FORM"] += 1
                        else:
                            ok(request(port, *attempt))
                        retry = attempt
                    else:
                        ok(request(port, *attempt))
                    compare_bytes(target.read_bytes(), step.raw)
                    counts["accepted"] += 1
                    if step.trip:
                        path = scope + ("/travel-log" if step.path.endswith(TRAVEL) else "/journey")
                        with preserved(target):
                            page = journal(ok(request(port, path)))
                            t = step.trip
                            check("receipt charge", f'{t["spent"]} turns spent of {t["offered"]} offered' in page, True)
                            rounds = sum(f["rounds"] for f in t["fights"])
                            check("ambush rounds", page.count('<details class="hunt-round">'), rounds)
                            check("ambush snapshots", page.count("<small>You ") >= rounds, True)
                            if rounds:
                                check("ambush checks", "% chance · sample " in page, True)
                            if t["lost"]:
                                check("receipt refund", f'{t["offered"]-t["spent"]} turns refunded' in page, True)
                            logs[path] = page
                    logs_match(port, target, logs)
            with resume(binary, assets, save, NOW+1) as port:
                reject(port, target, *retry, 409, "STALE_FORM")
                counts["STALE_FORM"] += 1
                logs_match(port, target, logs)
                compare_bytes(target.read_bytes(), game.steps[-1].raw)
                counts["restarted"] += 1


def boundaries(games):
    # Use the actual pre-journey form and campaign. Even if travel would
    # abort on turn 17 the entire 50-turn fare must be available.
    for name, key, value, code in [
        ("road", 1, 49, "INSUFFICIENT_TURNS"),
        ("crafted", 1, 99, "INSUFFICIENT_TURNS"),
        ("legacy", 69, 1_000_000, "STOCK_LIMIT"),  # second battle's Spider Silk
    ]:
        steps = games[name].steps
        i = next(i for i, step in enumerate(steps) if step.trip)
        raw = steps[i-1].raw
        base = raw.split().index(b"PR5")
        yield patch(raw, {base+key: value}), steps[i], code


def corruptions(games):
    first = next(s.raw for s in games["legacy"].steps if s.trip)
    # Offsets after PR20. Four six-word slots precede two seed/grant rows.
    fields = first.split()
    check("first archive shape", (fields[1:3], fields[24], fields[57]), ([b"1", b"2"], b"4", b"PR16"))
    for name, changes in [
        ("empty flags", {0: 0}), ("unknown lane", {0: 8}), ("bad count", {1: 2501}),
        ("over cap", {2: 9999}), ("missing carried potion", {9: 0}), ("bad stock", {22: 1000001}),
        ("lost talent", {7: 0}), ("bad action", {24: 50}), ("bad slot count", {23: 0}),
        ("different initiative", {48: 0}), ("wrong second payment", {53: 6}),
        ("noncanonical", {3: "050"}),
    ]:
        yield name, patch(first, changes)
    # Keep the total, per-skill floors and sufficient lifetime Ranged XP.
    check("split", fields[50:53], [b"25", b"0", b"2"])
    yield "redistribution", patch(first, {49: 24, 50: 1, fields.index(b"PR13"): 1})
    yield "gold mismatch", patch(games["crafted"].steps[-1].raw, {4: 0})
    yield "travel loss award", patch(games["road"].steps[-1].raw, {53: 1})
    yield "draw award", patch(games["draw"].steps[-1].raw, {37: 1})
    yield "idle as fight", patch(games["quiet"].steps[-1].raw, {1: 1})


def run(game, binary=None, assets=None):
    data = reference(game)
    games = {g["name"]: Campaign(g, data["sword"]) for g in data["games"]}
    quiet = next(g for g in data["games"] if g["name"] == "quiet")
    games["automatic"] = Campaign(quiet, data["sword"], automatic=True)
    check("no automatic PR20", b"PR20 " in games["automatic"].steps[-1].raw, False)
    check("idle PR20", games["quiet"].steps[-1].raw.startswith(b"PR20 1 0 "), True)
    invalid = dict(corruptions(games))
    blocked = list(boundaries(games))
    check("distinct corruptions", len(set(invalid.values())), len(invalid))
    check("disjoint saves", set(invalid.values()).isdisjoint(
        step.raw for g in games.values() for step in g.steps), True)
    inputs, outputs = sha256(), sha256()
    counts = Counter()
    for g in games.values():
        inputs.update(g.before)
        for step in g.steps:
            check("one revision", int(player(step.raw)[1].split()[1]), step.form["rev"]+1)
            inputs.update(canonical([step.path, step.form]).encode())
            outputs.update(step.raw)
            counts["accepted"] += 1
            if not step.trip:
                continue
            t = step.trip
            counts[t["lane"]] += 1
            counts["spent"] += t["spent"]
            counts["refunded"] += t["offered"] - t["spent"]
            counts["idle"] += not t["fights"]
            counts["multiple"] += len(t["fights"]) > 1
            for f in t["fights"]:
                counts[("", "wins", "defeats", "draws")[f["outcome"]]] += 1
                counts["rounds"] += f["rounds"]
                counts["mixed"] += sum(bool(n) for n in f["paid"]) > 1
                counts["drinks"] += sum(f["consumed"])
                counts["fractional"] += f["fractional"]
                counts["elite"] += f["elite"]
                counts["locked"] += f["locked"]
    for raw, step, code in blocked:
        inputs.update(raw + canonical([step.path, step.form, code]).encode())
    for raw in invalid.values():
        inputs.update(raw)
    actual = Counter()
    if binary:
        for g in games.values():
            try:
                replay(binary, assets, g, actual)
            except AssertionError as error:
                raise AssertionError(f"{g.name}: {error}") from error
        check("accepted posts", actual["accepted"], counts["accepted"])
        for raw, step, code in blocked:
            with fixture(raw) as save, resume(binary, assets, save, NOW) as port:
                reject(port, save, step.path, step.form, 400, code)
                actual[code] += 1
        for name, raw in invalid.items():
            with fixture(raw) as save:
                try:
                    refused_start(binary, assets, save, NOW, "INVALID_SAVE")
                except AssertionError as error:
                    raise AssertionError(f"{name}: {error}") from error
            actual["INVALID_SAVE"] += 1
    return dict(revision=PIN, referenceOnly=binary is None, campaigns=list(games), projected=counts,
                invalid=len(invalid), blocked=len(blocked), http=actual, input_sha256=inputs.hexdigest(),
                reference_sha256=sha256(canonical(data).encode()).hexdigest(),
                saves_sha256=outputs.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--game", type=Path)
    parser.add_argument("binary", nargs="?", type=Path)
    parser.add_argument("assets", nargs="?", type=Path)
    args = parser.parse_args()
    if args.reference_only:
        if args.binary or args.assets:
            parser.error("--reference-only takes no executable or assets")
        print(canonical(run(args.game)))
    else:
        if not args.binary or not args.assets:
            parser.error("supply BINARY ASSETS or --reference-only")
        print(canonical(run(args.game, args.binary.resolve(), args.assets.resolve())))
