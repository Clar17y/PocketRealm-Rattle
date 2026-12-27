"""Files of a party that fights world bosses, and what they must hold next.

The boss checks share this. Reader and writer follow the file formats, not the
native code. A Party changes only by the answers of boss-world.mjs, which runs
the pinned original's own functions.
"""
from copy import deepcopy
import json
from pathlib import Path
import re
from struct import Struct, pack
import subprocess
import sys
from typing import NamedTuple

from chat_records import ZONES, announcements
from friend_restart import NOW, campaign, canonical, require, world
from outfit_restart import rack, tracked
from styles_restart import starter
from talents_restart import book
from world_compare import BASE, prefix


BOSS_FILE, GROUP = "encounters.save", "realm.save"
WOLF, SPIRIT = BOSSES = (14, 26)
TROPHIES = (BASE + 281, BASE + 282)
PEOPLE = ("Alder", "Briar", "Cedar", "Dahlia", "Elder", "Fern", "Gorse", "Hazel")
MINUTE = 60_000
FIRST_WAIT, NEXT_WAIT, COOLDOWN = 15*MINUTE, 5*MINUTE, 720*MINUTE
# Fights, rounds of one fight and single turns that the file keeps.
FIGHTS, ROUNDS, TURNS = 100, 1000, 16_384
CARRIED = Struct("<IIddq")
TOTALS = Struct("<9I")


def member_file(actor):
    return f"member-P{actor:02}.save"


# The shared record as plain values:
#   standings  one [mark, wolf round seen, spirit round seen, lifetime damage] per member
#   fights     dicts with id, round, mob, zone, finder and start, and with
#     past     dicts with at, hp, dealt, taken, alive, dead, rows and fates.
#              Rounds of the original also have their percent, which no file keeps
#     sides    one [actor, nine totals] per contributor, and spoils beside them
#     queue    one [actor, auto, *carried] per paid place
# A row is [actor, auto, *carried, action, exhausted, critical, targeted,
# damage, healing, taken, absorbed]. Carried is hp, turn, stamina, mana and
# threat in half points.

def blank(names):
    """No file exists before the first boss. Its first random word comes from the party's birth."""
    seed = (NOW * 1664525 + 1013904223) % 2**32
    return dict(names=list(names), revision=0, seed=seed, updated=NOW,
                standings=[[0, 0, 0, 0] for _ in names], fights=[])


def pruned(f):
    return f["round"] > len(f["past"]) or bool(f["past"] and not f["past"][0]["rows"])


def extended(f):
    return bool(f.get("edits")) or (pruned(f) and "first" in f and f["first"] != list(range(len(f["sides"]))))


def encode(record, decision=None):
    """The file's bytes. A decision is (time, four command words, the files it reads)."""
    extra = any(map(extended, record["fights"]))
    out = [pack("<4sQB", b"PRB2" if extra else b"PRB1", NOW, len(record["names"]))]
    out += [pack("<B", len(name)) + name.encode("ascii") for name in record["names"]]
    out.append(pack("<BIIQ", decision is not None, record["revision"], record["seed"], record["updated"]))
    out += [pack("<IIIQ", *row) for row in record["standings"]]
    out.append(pack("<B", len(record["fights"])))
    for f in record["fights"]:
        out.append(pack("<IIBBBQ", *(f[key] for key in ("id", "round", "mob", "zone", "finder", "start"))))
        for p in f["past"]:
            out.append(pack("<QIIIBBB", *(p[key] for key in ("at", "hp", "dealt", "taken", "alive", "dead")),
                            len(p["rows"])))
            for i, (actor, auto, *rest) in enumerate(p["rows"]):
                carried, (action, tired, critical, targeted, *amounts) = rest[:5], rest[5:]
                out.append(pack("<BBBIiII", actor, auto + 2*tired + 4*critical + 8*targeted, action, *amounts))
                out.append(CARRIED.pack(*carried))
                if not p["alive"]:
                    out.append(pack("<BII", *p["fates"][i]))
        out.append(pack("<B", len(f["sides"])))
        for i, (actor, *totals) in enumerate(f["sides"]):
            out.append(pack("<B", actor) + TOTALS.pack(*totals))
            if f["spoils"]:
                s = f["spoils"][i]
                out.append(pack("<B", len(s["items"])) + b"".join(pack("<II", *item) for item in s["items"]))
                out.append(pack("<5I", *(s[key] for key in ("trophies", "skill", "xp", "level", "recipe"))))
        out.append(pack("<B", len(f["queue"])))
        for actor, auto, *carried in f["queue"]:
            out.append(pack("<BB", actor, auto) + CARRIED.pack(*carried))
            if extra:
                out.append(pack("<I", f.get("edits", {}).get(actor, 0)))
        if extra and pruned(f):
            out.append(bytes(f.get("first", range(len(f["sides"])))))
    if decision:
        at, command, before = decision
        out.append(pack("<Q4I", at, *command))
        out += [pack("<I", len(raw)) + raw for raw in before]
    return b"".join(out)


class Cursor:
    """Takes fields from the front and remembers where each one was."""
    def __init__(self, raw):
        self.raw, self.at, self.fields = raw, 0, []

    def take(self, form, kind):
        s = Struct("<" + form)
        require(self.at + s.size <= len(self.raw), "complete record")
        values = s.unpack_from(self.raw, self.at)
        self.fields.append((kind, self.at, s.size))
        self.at += s.size
        return values

    def one(self, form, kind):
        return self.take(form, kind)[0]


def decode(raw):
    """Read a file into the same values. Returns them, the decision and every field's place."""
    c = Cursor(raw)
    magic = c.one("4s", "magic")
    require(magic in (b"PRB1", b"PRB2") and c.one("Q", "created") == NOW, "boss file header")
    names = [c.one(f"{c.one('B', 'name size')}s", "name").decode("ascii") for _ in range(c.one("B", "members"))]
    pending = c.one("B", "pending")
    require(pending < 2, "pending mark")
    record = dict(names=names, revision=c.one("I", "revision"), seed=c.one("I", "seed"), updated=c.one("Q", "updated"))
    record["standings"] = [[c.one("I", "mark"), c.one("I", "wolf seen"), c.one("I", "spirit seen"),
                            c.one("Q", "lifetime damage")] for _ in names]
    record["fights"] = [fight(c, magic == b"PRB2") for _ in range(c.one("B", "fights"))]
    decision = None
    if pending:
        at, command = c.one("Q", "decided at"), tuple(c.one("I", "command") for _ in range(4))
        decision = at, command, [c.one(f"{c.one('I', 'file size')}s", "file before")
                                 for _ in involved(record, command)]
    require(c.at == len(raw), "no trailing bytes")
    return record, decision, c.fields


def carried(c):
    return [c.one(form, "carried " + kind) for form, kind in
            (("I", "health"), ("I", "turn"), ("d", "stamina"), ("d", "mana"), ("q", "threat"))]


def fight(c, extra):
    f = dict(id=c.one("I", "fight"), round=c.one("I", "round"), mob=c.one("B", "boss"), zone=c.one("B", "zone"),
             finder=c.one("B", "finder"), start=c.one("Q", "start"), past=[], sides=[], spoils=[])
    for _ in range(min(f["round"], ROUNDS)):
        p = dict(at=c.one("Q", "resolved at"), hp=c.one("I", "boss health"), dealt=c.one("I", "dealt"),
                 taken=c.one("I", "taken"), alive=c.one("B", "alive"), dead=c.one("B", "dead"), rows=[], fates=[])
        for _ in range(c.one("B", "turns")):
            actor, flags, action = c.one("B", "turn actor"), c.one("B", "turn flags"), c.one("B", "action")
            amounts = [c.one(form, kind) for form, kind in
                       (("I", "damage"), ("i", "healing"), ("I", "damage taken"), ("I", "absorbed"))]
            p["rows"].append([actor, flags & 1, *carried(c), action, *(flags >> i & 1 for i in (1, 2, 3)), *amounts])
            if not p["alive"]:
                p["fates"].append([c.one("B", "escape"), c.one("I", "gold lost"), c.one("I", "health left")])
        f["past"].append(p)
    for _ in range(c.one("B", "contributors")):
        f["sides"].append([c.one("B", "contributor"), *c.take("9I", "totals")])
        if beaten(f):
            items = [list(c.take("II", "item")) for _ in range(c.one("B", "items"))]
            f["spoils"].append(dict(items=items, **{key: c.one("I", key) for key in
                                                   ("trophies", "skill", "xp", "level", "recipe")}))
    f["queue"] = []
    for _ in range(c.one("B", "places")):
        actor = c.one("B", "place")
        f["queue"].append([actor, c.one("B", "auto"), *carried(c)])
        if extra and (edits := c.one("I", "edits")):
            f.setdefault("edits", {})[actor] = edits
    if extra and pruned(f):
        f["first"] = [c.one("B", "order") for _ in f["sides"]]
    return f


def trim(record):
    """Forget the oldest above the limits. Rounds go on counting without their turns."""
    del record["fights"][:-FIGHTS]
    left = TURNS
    for f in reversed(record["fights"]):
        del f["past"][:-ROUNDS]
        for p in reversed(f["past"]):
            count = p["alive"] + p["dead"]
            if count <= left:
                left -= count
            else:
                left, p["rows"], p["fates"] = 0, [], []
        if f["round"] > ROUNDS:
            left = 0


def beaten(f):
    return bool(f["past"]) and f["past"][-1]["hp"] == 0 and f["past"][-1]["alive"] > 0


def deadline(f):
    """When the next round is due, once somebody has paid for it."""
    return f["past"][-1]["at"] + NEXT_WAIT if f["past"] else f["start"] + FIRST_WAIT


def involved(record, command):
    """Whose files a decision reads. A round reads those of everyone it might pay or charge."""
    if command[0] != 1:
        return [command[1]]
    f = record["fights"][-1]
    actors = [side[0] for side in f["sides"]]
    return actors + [place[0] for place in f["queue"] if place[0] not in actors]


# Where the first save version keeps what a fight can change, by word.
HERO = dict(turns=1, carry=2, turn_at=3, hp=5, hp_at=6, recovery=11, gold=21, character_xp=22, points=23)
MELEE = slice(63, 67)
LOG = ("mark", "joined", "wiped", "wolves", "spirits", "recipes", "down")


def cargo(item):
    """Loot is numbered in table order. The first dozen have older cargo keys."""
    if item >= 88:
        return TROPHIES[item - 88]
    return 14+item if item < 5 else item-4 if item < 11 else 9 if item == 11 else BASE+item-12


ITEMS = {cargo(item): item for item in range(90)}


class Save:
    """One character file as words under their PR tags."""
    def __init__(self, raw):
        self.parts = {}
        for part in re.split(r"(?<= )(?=PR\d+ )", raw.decode("ascii")):
            tag, *words = part.split()
            require(tag not in self.parts, "one section per tag")
            self.parts[tag] = [int(w) if w.isdigit() else w for w in words]
        *_, base = self.parts
        self.base = self.parts[base]
        require(self.encode() == raw, "canonical character")

    def encode(self):
        # Newer sections come first. The original record of every game is last.
        last = [tag for tag in self.parts if self.parts[tag] is self.base]
        tags = sorted(self.parts.keys() - last, key=lambda tag: -int(tag[2:])) + last
        return (" ".join(str(w) for tag in tags for w in (tag, *self.parts[tag])) + "\n").encode("ascii")

    @property
    def log(self):
        return dict(zip(LOG, self.parts.get("PR28", [0]*7)))

    def rows(self):
        """Carried and stored stacks by cargo key."""
        base = self.base
        found = {key: [base[41+key if key < 14 else 53+key], 0] for key in range(1, 19)}
        goods = self.parts.get("PR9", [0]*15)
        for i in range(goods[14]):
            key, held, stored = goods[15+3*i:18+3*i]
            found[BASE+key] = [held, stored]
        for key, held, stored, _ in self.ledger()[1]:
            found[key] = [held, stored]
        return found

    def ledger(self):
        """The workshop section around its stock: words before, rows of four, words after."""
        words = self.parts.get("PR18", [0, 0, 0])
        at = 1 + 4*words[0].bit_count()
        end = at + 1 + 4*words[at]
        return words[:at], [words[i:i+4] for i in range(at+1, end, 4)], words[end:]

    def view(self):
        """The character as boss-world.mjs takes it."""
        base, words = self.base, self.parts
        melee, others = base[MELEE], words.get("PR13", [0, 0, NOW, 0]*2)
        gear = words["PR12"]
        worn = [gear[i:i+4] for i in range(2, 2+4*gear[1], 4) if gear[i+3]]
        kind = lambda row: (row[0] - tracked(1, 1)) % 1000 // 5 + 1
        return dict(
            {key: base[at] for key, at in HERO.items()}, zone=words["PR9"][0] if "PR9" in words else base[17],
            stats=words.get("PR11", [0]*6)[:6], skills=[melee, others[:4], others[4:8]],
            worn=[kind(row) for row in worn], broken=[kind(row) for row in worn if not row[1]],
            rotation=self.rotation(), recipes=self.log["recipes"],
            stock={ITEMS[key]: held for key, (held, _) in self.rows().items() if held and key in ITEMS})

    def rotation(self):
        """The slots of the template in use, in the order boss-world.mjs reads them."""
        words = iter(self.parts.get("PR16", [1, 0, 0]))
        _, active, count = next(words), next(words), next(words)
        for _ in range(count):
            number, _, _, _, size = (next(words) for _ in range(5))
            slots = [[next(words) for _ in range(6)] for _ in range(size)]
            if number == active:
                return [[normal, kind, pool, threshold, then, "" if effect == "-" else bytes.fromhex(str(effect)).decode()]
                        for normal, kind, pool, threshold, effect, then in slots]
        return []

    def write(self, after, mark, **counts):
        """One decision's result for this character. Counts are added to the PR28 words."""
        base = self.base
        for key, at in HERO.items():
            base[at] = after[key]
        base[0] += 1
        base[MELEE] = after["skills"][0]
        if "PR13" in self.parts:
            self.parts["PR13"][:8] = after["skills"][1] + after["skills"][2]
        for item, held in after["stock"].items():
            self.hold(cargo(int(item)), held)
        log = self.log
        log.update(mark=mark, recipes=after["recipes"], **{key: log[key] + n for key, n in counts.items()})
        self.parts["PR28"] = list(log.values())

    def hold(self, key, held):
        if key < 19:
            self.base[41+key if key < 14 else 53+key] = held
        elif key < TROPHIES[0]:
            words = self.parts["PR9"]
            end = 15 + 3*words[14]
            rows = {words[i]: words[i+1:i+3] for i in range(15, end, 3)}
            rows[key-BASE] = [held, rows.get(key-BASE, [0, 0])[1]]
            words[14:end] = [len(rows), *(w for k in sorted(rows) for w in (k, *rows[k]))]
        else:
            before, rows, orders = self.ledger()
            stock = {row[0]: row[1:] for row in rows}
            stock[key] = [held, *stock.get(key, [0, 0, 0])[1:]]
            self.parts["PR18"] = [*before, len(stock), *(w for k in sorted(stock) for w in (k, *stock[k])), *orders]


# Zone, the way back (11 is none), home and known zones, as somebody who walked there has them.
WALKS = {0: (0, 11, 0, 15), 1: (1, 0, 0, 15), 2: (2, 1, 0, 15), 4: (4, 2, 0, 255), 6: (6, 2, 0, 255)}
# Forest Edge is fully explored after this many turns. The last quiet journey there showed both ways out.
EXPLORED, LEG = 30_000, 2500
LAST_LEG = [NOW, LEG, LEG, 4, EXPLORED-LEG, 0, 0, 0, 0, 100, 100, *[0]*12, 1, LEG, 5, 3, 1, 0, 0, 0, 0]


def threshold(level):
    return min(10*level, 100) * level**2


def hunter(name, zone=2, *, level=1, stats=(0,)*6, style=None, broken=False, rotation=None, nodes=(), log=None, **words):
    """A named character who trained for a while and walked to a zone. Words are named as in HERO."""
    save = Save(campaign(name))
    grown = max(1, sum(stats) - 4)
    hero = dict(turns=1000, character_xp=threshold(grown), points=max(0, 5 - sum(stats)), hp=100 + 5*stats[0]) | words
    for key, value in hero.items():
        save.base[HERO[key]] = value
    save.base[0] = 100
    if any(stats):
        save.parts["PR11"] = [*stats, 0]
    skill = [threshold(level), 0, NOW, level-1] if level > 1 else [0, 0, NOW, 0]
    if style:
        save.parts["PR13"][4*style-4:4*style] = skill
    else:
        save.base[MELEE] = skill
    if style is not None:
        (item, full, top, _), (shield, *rest) = starter(style, 2, 1), save.parts["PR12"][2:6]
        rows = [(shield, *rest), (item, 0 if broken else full, top, 1)]
        save.parts["PR12"] = section(rack(3, rows))
    if rotation:
        save.parts["PR16"] = section(rotation)
    if nodes:
        save.parts["PR15"] = section(book(*nodes))
    if log:
        save.parts["PR28"] = [log.get(key, 0) for key in LOG]
    save.parts["PR9"] = section(prefix(*WALKS[zone]))
    # The first save version knows only a town and the wild, and no way back as two.
    save.base[17:19] = (1, 0) if zone else (0, 2)
    save.base[249:251] = EXPLORED, 3
    save.base[-1:] = LAST_LEG
    return save


def section(raw):
    return Save(raw + b"PR5 0\n").parts[raw.split()[0].decode()]


# Forged histories. Their rounds are plain, but every total and time adds up.

def drill(turn, hits):
    """One finished round as each member's damage, or None for a knockout. No damage is a Defend."""
    return [[actor, 0, 0 if hit is None else 50, turn, 50.0, 25.0, 0, 0 if hit else 3, 0, 0, 0, hit or 0, 0, 0, 0]
            for actor, hit in hits.items()]


def tally(past):
    sides = {}
    for p in past:
        for actor, _, hp, _, _, _, _, action, _, critical, _, damage, healing, _, absorbed in p["rows"]:
            row = (1, hp > 0, damage, max(healing, 0), max(-healing, 0), absorbed, action != 3, damage > 0, critical)
            sides[actor] = [a + b for a, b in zip(sides.get(actor, [0]*9), row)]
    return [[actor, *totals] for actor, totals in sides.items()]


def fought(number, zone, start, rounds=(), queue=(), finder=0):
    """A fight whose rounds, given as (boss health left, hits), were each resolved in time."""
    past = []
    for i, (hp, hits) in enumerate(rounds):
        rows = drill(i + 2, hits)
        alive = sum(row[2] > 0 for row in rows)
        past.append(dict(at=start + FIRST_WAIT + i*NEXT_WAIT, hp=hp, dealt=sum(row[11] for row in rows), taken=0,
                         alive=alive, dead=len(rows) - alive, rows=rows, fates=[] if alive else [[2, 0, 1] for _ in rows]))
    f = dict(id=number, round=len(past), mob=SPIRIT if zone == 4 else WOLF, zone=zone, finder=finder, start=start,
             past=past, sides=tally(past), spoils=[], queue=[list(place) for place in queue])
    if beaten(f):
        f["spoils"] = [dict(items=[], trophies=2, skill=0, xp=0, level=0, recipe=0) for _ in f["sides"]]
    return f


def remembered(saves, fights, seed=1):
    """The shared record of these fights. Whoever took part gets a mark in both files."""
    names = [save.parts["PR14"][0] for save in saves]
    updated = max(f["past"][-1]["at"] if f["past"] else f["start"] for f in fights)
    record = blank(names) | dict(revision=len(fights), seed=seed, updated=updated, fights=fights)
    record["revision"] += sum(f["round"] for f in fights) + sum(len(f["queue"]) for f in fights)
    for f in fights:
        for actor, _, survived, damage, *_ in f["sides"]:
            standing, kind = record["standings"][actor-1], BOSSES.index(f["mob"]) + 1
            standing[kind] = max(standing[kind], survived)
            standing[3] += damage
    for actor, save in enumerate(saves, 1):
        places = sum(side[1] for f in fights for side in f["sides"] if side[0] == actor)
        places += sum(place[0] == actor for f in fights for place in f["queue"])
        log = save.log
        if places or log["joined"]:
            wins = [sum(side[0] == actor for f in fights if beaten(f) and f["mob"] == mob for side in f["sides"])
                    for mob in BOSSES]
            log.update(joined=log["joined"] + places, wolves=log["wolves"] + wins[0], spirits=log["spirits"] + wins[1])
            # Each of them was a change of this character too.
            save.base[0] += places + sum(wins)
            # Older changes than the record still shows also had their own revisions.
            log["mark"] = log["joined"] + log["wiped"] + log["wolves"] + log["spirits"] + 1
            save.parts["PR28"] = list(log.values())
            record["standings"][actor-1][0] = log["mark"]
            record["revision"] = max(record["revision"], log["mark"])
    trim(record)
    return record


class Original:
    """The pinned original, answering one question at a time."""
    def __init__(self):
        self.proc = subprocess.Popen(
            ["node", Path(__file__).with_name("boss-world.mjs")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True)
        self.asked = 0
        self.actions = self.ask("actions", now=NOW)["names"]

    def ask(self, op, **scenario):
        self.proc.stdin.write(json.dumps(dict(op=op, **scenario)) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        require(line, "answer of the original to " + op)
        self.asked += 1
        answer = json.loads(line)
        # It counts one death for each knockout in a wipe and nothing for anything else.
        fallen = sorted(row[0] for row, fate in zip(answer.get("rows", ()), answer.get("fates", ())) if fate[0] == 0)
        stats = sorted(answer.pop("stats"), key=lambda entry: entry[0])
        require(stats == [[actor, dict(totalDeaths=1)] for actor in fallen], "the original's statistics")
        return answer

    def __enter__(self):
        return self

    def __exit__(self, failed, *_):
        self.proc.stdin.close()
        code = self.proc.wait(timeout=10)
        self.proc.stdout.close()
        require(failed or code == 0, "the original's last answer")


def scheduled(save):
    """Notices in campaigns where nobody joins or discovers a boss."""
    path = save.with_name(BOSS_FILE)
    if not path.exists():
        return []
    fight, = decode(path.read_bytes())[0]["fights"]
    require(not fight["finder"] and not fight["past"], "only a scheduled boss")
    return news(fight["start"], fight)


def news(at, f):
    """Notices from the original's spawn, find or round result, in arrival order."""
    boss = {WOLF: "Alpha Wolf", SPIRIT: "Ancient Spirit"}[f["mob"]]
    zone, scope = ZONES[f["zone"]], f["zone"] + 1
    if not f["past"]:
        if f["finder"]:
            return [(at, 0, f"A boss has appeared in {zone}: {boss} Awakens!"),
                    (at, scope, f"{boss} has awakened! Rally adventurers to defeat it.")]
        return [(at, 0, f"A boss has appeared in {zone}: {boss}!"),
                (at, scope, f"A boss has appeared: {boss}! Sign up for the raid!")]
    last = f["past"][-1]
    if not last["alive"]:
        return [(at, 0, f"The raid against {boss} in {zone} has been wiped!"),
                (at, scope, f"The raid against {boss} has been wiped! The boss is weakened...")]
    if beaten(f):
        return [(at, where, (4, f["killer"] or 0, f["mob"], place)) for where, place in ((0, scope), (scope, 0))]
    return [(at, scope, f"Boss round {f['round']}: {last['dealt']} damage dealt to {boss} ({last['percent']}% HP remaining)")]


class Step(NamedTuple):
    """One decision, with all files around it and the members it changes in writing order."""
    at: int
    command: tuple
    before: dict
    after: dict
    record: dict
    changed: list
    news: list

    def pending(self):
        reads = [self.before[member_file(actor)] for actor in involved(self.record, self.command)]
        return encode(self.record, (self.at, self.command, reads))

    def stopped(self, written):
        """The files if the game stops after this many of the changed members."""
        files = self.before | {BOSS_FILE: self.pending()}
        return files | {member_file(actor): self.after[member_file(actor)] for actor in self.changed[:written]}


class Party:
    """What every file of one party holds. Each change is a Step."""
    def __init__(self, source, saves, record=None):
        self.source = source
        self.saves = list(saves)
        self.names = tuple(save.parts["PR14"][0] for save in saves)
        self.record = record or blank(self.names)
        # A complete older fight still has its opening turns. Recover the
        # original query order before a later round can trim those turns.
        for f in self.record["fights"]:
            if not pruned(f):
                order = list(dict.fromkeys(row[0] for p in f["past"]
                                           for row in sorted(p["rows"], key=lambda row: -row[11])))
                f["first"] = [order.index(side[0]) for side in f["sides"]]
        self.group = world(names=self.names)
        require(tuple(self.record["names"]) == self.names, "roster")
        self.steps = []

    def files(self):
        files = {GROUP: self.group}
        files |= {member_file(i): save.encode() for i, save in enumerate(self.saves, 1)}
        if self.record["revision"]:
            files[BOSS_FILE] = encode(self.record)
        return files

    def announced(self):
        """Chat follows the durable boss decision in a separate write."""
        return self.files() | announcements([row for step in self.steps for row in step.news], self.names)

    def save(self, actor):
        return self.saves[actor-1]

    def fight(self, number=None):
        """The fight with this number, or the latest."""
        return next((f for f in reversed(self.record["fights"]) if number in (None, f["id"])), None)

    def open(self):
        f = self.fight()
        return f if f and not beaten(f) else None

    def ask(self, op, at, f=None, actors=(), **more):
        members = {actor: self.save(actor).view() for actor in actors}
        return self.source.ask(op, now=at, seed=self.record["seed"], fight=f and told(f), members=members, **more)

    def step(self, at, command, change):
        """Apply one decision and keep everything an interrupted game would have on disk."""
        before, record = self.files(), deepcopy(self.record)
        self.record["revision"] += 1
        self.record["updated"] = at
        changed = change(self.record["revision"])
        for actor in changed:
            self.record["standings"][actor-1][0] = self.record["revision"]
        trim(self.record)
        notices = [] if command and command[0] == 0 else news(at, self.fight())
        done = Step(at, command, before, self.files(), record, changed, notices)
        self.steps.append(done)
        return done

    def join(self, actor, auto, at, number=None):
        """Sign up. Returns the original's refusal, or None once the files have changed."""
        f = self.fight(number)
        answer = self.ask("join", at, f, [actor], actor=actor, auto=bool(auto))
        if answer["code"] != "OK":
            return answer
        paid = len(answer["queue"]) > len(f["queue"])
        self.agree(f, answer)

        def change(mark):
            f["queue"] = answer["queue"]
            if not paid:
                edits = f.setdefault("edits", {})
                edits[actor] = edits.get(actor, 0) + 1
            if paid:
                self.save(actor).write(answer["members"][str(actor)], mark, joined=1)
            return [actor] if paid else []
        self.step(at, (0, actor, int(auto), 0), change)
        return None

    def agree(self, f, answer):
        """The original's row and the native summary say the same about a fight."""
        due = None if beaten(f) else deadline(f)
        require(answer["round"] == f["round"] and answer["next"] == due, "round and deadline")
        require(not f["past"] or answer["hp"] == f["past"][-1]["hp"], "boss health")

    def forecast(self, at):
        """What the original makes of the next round."""
        return self.ask("round", at, self.fight(), involved(self.record, (1, 0, 0, 0)))

    def round(self, at):
        """Resolve the next round if the original calls it due."""
        f = self.open()
        if not f or not f["queue"]:
            return None
        actors, answer = involved(self.record, (1, 0, 0, 0)), self.forecast(at)
        if answer["code"] != "OK":
            require(answer["code"] == "NOT_DUE", "round forecast")
            return None
        before = {actor: self.save(actor).view() for actor in actors}
        seen = BOSSES.index(f["mob"]) + 1

        def change(mark):
            self.record["seed"] = answer["seed"]
            f.pop("edits", None)
            # The display order for newcomers uses their damage in this round.
            new = answer["sides"][len(f["sides"]):]
            if new:
                first = f.setdefault("first", list(range(len(f["sides"]))))
                order = sorted(new, key=lambda row: -row[3])
                start = len(first)
                first.extend(start + order.index(row) for row in new)
            f.update(round=answer["round"], sides=answer["sides"], queue=answer["queue"])
            kept = ("at", "hp", "cap", "dealt", "taken", "alive", "dead", "rows", "percent")
            f["past"].append({key: answer[key] for key in kept} | dict(fates=answer.get("fates", [])))
            f["killer"] = answer["killer"]
            for actor, *row in answer["rows"]:
                self.record["standings"][actor-1][3] += row[10]
            for actor, reached in answer["seen"]:
                standing = self.record["standings"][actor-1]
                standing[seen] = max(standing[seen], reached)
            if "rewards" in answer:
                require([actor for actor, _ in answer["rewards"]] == [s[0] for s in f["sides"]], "everyone is paid")
                f["spoils"] = [reward for _, reward in answer["rewards"]]
                changed = {actor: {("wolves", "spirits")[seen-1]: 1} for actor, _ in answer["rewards"]}
            elif not answer["alive"]:
                changed = {}
                for (actor, *_), (escape, _, _) in zip(answer["rows"], answer["fates"]):
                    changed[actor] = dict(wiped=1, down=int(escape == 0 and not before[actor]["recovery"]))
            else:
                changed = {place[0]: dict(joined=1) for place in answer["queue"]}
            for actor, counts in changed.items():
                self.save(actor).write(answer["members"][str(actor)], mark, **counts)
            for actor in set(actors) - set(changed):
                require(self.save(actor).view() == view(answer["members"][str(actor)]), "nobody else changes")
            return list(changed)
        done = self.step(at, (1, 0, 0, 0), change)
        self.agree(f, answer)
        return done

    def spawn(self, at):
        """One attempt of the scheduler. Returns whether a boss came."""
        last = self.fight()
        answer = self.ask("spawn", at, last=last and last["start"])
        if answer["code"] != "OK":
            return False
        self.step(at, (), lambda _: self.begin(answer, 0))
        return True

    def find(self, actor, at, journey, answer):
        """This member's journey met a boss. The journey's own result comes from a solo game."""
        save = Save(journey)
        # Without any drops and with one event the report is 22 words long. The decision repeats its offer and tier.
        when, _, _, _, offered, _, _, tier, *rest = save.parts["PR9"][-22:]
        require(when == at and rest[-3:] == [6, answer["turn"], answer["event"]], "the journey's event")

        def change(mark):
            save.parts["PR28"] = [mark, *list(self.save(actor).log.values())[1:]]
            self.saves[actor-1] = save
            return self.begin(answer | dict(seed=self.record["seed"]), actor)
        return self.step(at, (2, actor, offered, tier), change)

    def begin(self, answer, finder):
        last = self.fight()
        f = dict(id=last["id"] + 1 if last else 1, round=0, mob=answer["mob"], zone=answer["zone"], finder=finder,
                 start=answer["start"], past=[], sides=[], spoils=[], queue=[])
        self.record["fights"].append(f)
        self.record["seed"] = answer["seed"]
        self.agree(f, answer)
        return [finder] if finder else []

    def settle(self, at):
        """What the game does by itself when it starts at this moment."""
        while self.round(at):
            pass
        if not self.open():
            self.spawn(at)


def told(f):
    """A fight as boss-world.mjs takes it."""
    last = f["past"][-1] if f["past"] else None
    return dict(id=f["id"], mob=f["mob"], zone=f["zone"], start=f["start"], round=f["round"],
                last=last and {key: last[key] for key in ("at", "hp", "alive", "dead")}, sides=f["sides"], queue=f["queue"])


def view(answer):
    """An answered character with the item numbers of Save.view."""
    return answer | dict(stock={int(item): held for item, held in answer["stock"].items()})


def main(run, *modes):
    """Print a check's report. A failure shows only our own lines, since its text could hold a page or a save."""
    args = sys.argv[1:]
    if not (len(args) == 1 and args[0] in modes) and (len(args) != 2 or args[0].startswith("-")):
        sys.exit(f"usage: {Path(sys.argv[0]).name} " + " | ".join([*modes, "BINARY ASSETS"]))
    try:
        print(canonical(run(*(() if args[0] in modes else [tuple(Path(arg).resolve(strict=True) for arg in args)]))))
    except Exception as exc:
        lines, tb = [], exc.__traceback__
        while tb:
            file = Path(tb.tb_frame.f_code.co_filename).stem
            if file.startswith("boss_"):
                lines.append(f"{file}:{tb.tb_lineno}")
            tb = tb.tb_next
        sys.exit("failed at " + ", ".join(lines))
