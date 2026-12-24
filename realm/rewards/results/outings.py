"""Repeat recorded rooms, expeditions, trips and hunts with 107 attribute points.

Run on Linux with python3 -B outings.py BINARY ASSETS. The existing references
supply each result for a character with at most 5 Vitality. Here the same
character starts with 107, paid for by two supplied achievement payments.
Extra Vitality changes only health. Whenever the original character wins every
fight, the save must hold the same numbers with that much more HP, and the
report must be the same after a restart.

Two more checks start from supplied saves. One claims points beside the save
size limit. The other changes a named character's XP so that an old fight used
more points than the character had.
"""
from bisect import bisect_left
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "realm/checks"))
import journey_compare
import patrol_restart as patrol
import reward_restart as awards
import site_compare
import tactics_restart as tactics
import vault_world
import world_compare
from compare import check, request
from hunt_compare import compare_bytes
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture, ok, preserved
from rotations_restart import POST
from talents_restart import BUY, book, revised
from upgrade import resume

STATS = (107, 0, 0, 0, 0, 0)
HEALTH, NAMED_HEALTH = 5*102, 5*107  # five HP a point, above 5 or 0 Vitality
REVISIONS, KILLS = 10_000, 5_000  # older fights behind both payments
OUTINGS = {  # saved battle bit: name and report page
    1: ("hunt with a template", "/encounter"), 2: ("Forest Edge room", "/room-log"),
    4: ("Forest Edge expedition", "/journey"), 8: ("wilderness hunt", "/encounter"),
    16: ("trip", "/travel-log"), 32: ("wilderness expedition", "/journey"),
    64: ("wilderness room", "/room-log"),
}
SOURCES = {
    "journey-reference": (journey_compare, dict(explore=4)),
    "site-reference": (site_compare, dict(room=2)),
    "world-reference": (world_compare, dict(fight=8, travel=16, explore=32, gather=0)),
    "vault-world": (vault_world, {"world-room": 64}),
}
DIRECT = {"room": ("roomLog", 4), "world-room": ("last", "hp"), "fight": ("hunt", 3)}


@dataclass
class Step:
    path: str
    form: dict
    raw: bytes  # the recorded character's save with only its health raised
    bit: int = 0
    battles: int = 0
    rounds: tuple = ()  # raised HP after each round, where the reference has it


def strengthen(raw, bits=()):
    """Add level 100, old fights and 107 points. bits are the new battles."""
    x = awards.fields(raw)
    raw = awards.update(raw, {0: x[0]+REVISIONS, 22: x[22]+1_000_000, 23: 0, 75: x[75] | 1, 76: x[76]+KILLS})
    at = re.search(rb"PR(10|\d) ", raw).start()
    return raw[:at] + awards.header("PR11", [*STATS, sum(bits), *STATS*len(bits)]) + raw[at:]


def payments(raw, at, entries):
    """PR25 and PR24 for tracked kills followed by two claims and one spend."""
    x = awards.fields(raw)
    rows = {i: (x[75+15*i], x[76+15*i:87+15*i]) for i in range(11)}
    rows |= {int(i): (row["mask"], row["kills"]) for i, row in entries.items()}
    seen = []
    for i, (mask, kills) in sorted(rows.items()):
        # A direct hunt confirms every sighting. Otherwise only a kill does.
        known = mask & ~1 if i < 11 and x[237] else sum(1 << p for p in range(1, 11) if kills[p])
        seen.extend((i, known) if known else ())
    first = x[0]-6  # tracking began six revisions ago
    unlocked = [n for i in (0, 1, 2, 3, 52, 53, 54) for n in (i, at, int(i in (2, 3)))]
    return (awards.header("PR25", [2, 2, first+2, at, 3, first+3, at])
            + awards.header("PR24", [at, at, first, 2, 155, *[0]*7, len(seen)//2, *seen, 7, *unlocked]))


def split(raw):
    """Return the payments, the claim header with every claimed ID, and the player."""
    paid, _, tail = raw.partition(b"PR24 ")
    words, _, player = tail.partition(b" PR")
    words = list(map(int, words.split()))
    rows = words[14+2*words[12]:]
    return paid, (words[2:5], [i for i, flag in zip(rows[::3], rows[2::3]) if flag]), b"PR" + player


def replay(app, at, start, steps, *, entries={}, owner=""):
    raw = strengthen(start)
    raw = payments(raw, at, entries) + raw
    paid, claimed, _ = split(raw)
    counts, bits = Counter(), set()
    with fixture(awards.named.ROOT if owner else raw) as save:
        target = awards.named.sibling(save, owner) if owner else save
        target.write_bytes(raw)
        for step in steps:
            bits |= {step.bit} - {0}
            pages = [awards.scope(owner)+OUTINGS[bit][1] for bit in sorted(bits)]
            with resume(*app, save, at) as port:
                reply = ok(request(port, step.path, dict(step.form, rev=step.form["rev"]+REVISIONS)))
                after = split(target.read_bytes())
                check("payments and claims", after[:2], (paid, claimed))
                compare_bytes(after[2], strengthen(step.raw, sorted(bits)))
                with preserved(target):
                    reports = [ok(request(port, path)) for path in pages]
            with preserved(target), resume(*app, save, at) as port:
                check("reopened reports", [ok(request(port, path)) for path in pages], reports)
            if step.rounds:
                shown = re.findall(r"<summary>Round \d+ .*?<span>(\d+) HP", reply)
                check("rounds", tuple(map(int, shown)), step.rounds)
            if step.bit:
                name = OUTINGS[step.bit][0]
                counts[name] += 1
                counts["battles", name] += step.battles
                counts["rounds"] += len(step.rounds)
    return counts


def journey_log(s, action):
    """Return the record holding both HP ends, and the ambushes on the way."""
    j = s["trip" if action == "travel" else "journey"]
    local = "summary" in j
    return j["summary"] if local else j, [e for e in j["events"] if e[int(local)] == 1]


def won(action, step, before):
    """More health could change how a lost or drawn fight ends."""
    if action in ("room", "world-room"):
        return step["result"]["outcome"] in ("cleared", "site_cleared")
    if action == "fight":
        old, new = (sum(sum(r["kills"]) for r in s["entries"].values()) for s in (before, step["stored"]))
        return new == old+1
    return all(e[5] == 1 for e in journey_log(step["stored"], action)[1])


def raise_health(s, action):
    """Raise the health that one outing recorded. Return its number of fights."""
    if action in DIRECT:
        key, field = DIRECT[action]
        s[key][field] += HEALTH
        return 1
    ends, fights = journey_log(s, action)
    ends.update(start_hp=ends["start_hp"]+HEALTH, end_hp=ends["end_hp"]+HEALTH)
    for e in fights:
        e[7] += HEALTH
    return len(fights)


def recorded(source, epoch, game):
    """Yield the campaign's steps up to its first loss, wait or recovery."""
    module, actions = SOURCES[source]
    used, before = [], game["initial"]
    for step in game["steps"]:
        action = step["action"]
        if step["code"]:
            continue
        if action not in actions or step.get("now", epoch) != epoch:
            return
        if actions[action]:
            if not won(action, step, before):
                return
            if action not in used:
                used.append(action)
        before = step["stored"]
        s = deepcopy(before)
        s["hp"] += HEALTH
        fights = {a: raise_health(s, a) for a in used}
        rounds = tuple(hp+HEALTH for hp in (step.get("result") or {}).get("history", ()))
        yield Step("/play/" + ("gather-world" if action == "gather" else action), step["form"],
                   module.encode(s), actions[action], fights.get(action, 0), rounds)


def references(app, source):
    script = ROOT / f"realm/checks/{source}.mjs"
    oracle = json.loads(subprocess.check_output(["node", script], cwd=ROOT, stdin=subprocess.DEVNULL, timeout=120))
    module, actions = SOURCES[source]
    epoch, counts = oracle["epoch"], Counter()
    total = sum(not step["code"] and bool(actions.get(step["action"])) for g in oracle["games"] for step in g["steps"])
    for n, game in enumerate(oracle["games"]):
        s = game["initial"]
        # Older formats have no kill counts. Health must not regenerate first.
        if (source in ("journey-reference", "site-reference") and "records" not in s) or s["recovery"] or not s["hp"] \
                or (s["hp"] < 125 and s.get("hp_at", epoch) != epoch):
            continue
        start = module.encode(dict(s, hp=s["hp"]+HEALTH))
        try:
            counts += replay(app, epoch, start, recorded(source, epoch, game), entries=s.get("entries", {}))
        except (AssertionError, OSError, ValueError) as exc:
            raise AssertionError(f"{source} campaign {n} ({game['group']}) {exc}") from exc
    counts["left out"] = total - sum(counts[name] for name, _ in OUTINGS.values())
    return counts


def planned_hunt(app):
    """A saved rotation with a potion, a spell and a mana condition."""
    p = tactics.MIXED
    p = replace(p, pools=(p.pools[0]+HEALTH, *p.pools[1:]),
                rows={n: (*row[:3], row[3]+HEALTH, *row[4:]) for n, row in p.rows.items()})
    with mock.patch.object(tactics, "MIXED", p):
        before, _, after = tactics.mixed_saves()
    steps = [Step(BUY, dict(rev=37, node=36), book(36) + revised(before, 38))]
    for n, slot in enumerate(p.slots, 1):
        form = dict(name="Hunt") if n == 1 else dict(id=1)
        steps.append(Step(POST + ("new" if n == 1 else "add"), dict(rev=37+n, **form, **slot),
                          tactics.template(replace(p, slots=p.slots[:n])) + book(36) + revised(before, 38+n)))
    rounds = tuple(row[3] for row in p.rows.values())
    return replay(app, NOW, before, [*steps, Step(awards.FIGHT, dict(rev=42, mob=1), after, 1, 1, rounds)])


def planned_trips(app):
    """All three ambush routes, first unarmed and then with a bow that breaks."""
    data = patrol.reference(ROOT / "game")
    counts = Counter()
    for game in data["games"]:
        if game["name"] not in ("legacy", "named"):
            continue
        extra = NAMED_HEALTH if game["initial"]["named"] else HEALTH
        for t in game["trips"]:
            check("won", {f["result"] for f in t["fights"]} <= {1}, True)
            for row in (t["end"], *t["fights"]):
                row["hp"] += extra
        game["initial"]["hp"] += extra
        g = patrol.Campaign(game, data["sword"])
        steps = [Step(s.path, s.form, s.raw, patrol.PROFILE_BITS[s.trip["lane"]] if s.trip else 0,
                      len(s.trip["fights"]) if s.trip else 0) for s in g.steps]
        counts += replay(app, NOW, g.before, steps, owner=g.owner)
    return counts


def deposits(raw, size):
    """Pad a save to an exact size with ordinary Forest Edge gathering spots."""
    head = awards.player(raw)[0]
    x = awards.fields(raw)
    check("no spots yet", x[272], 0)

    def save(n, short=0):
        spots = [v for i in range(n) for v in (x[251]+i, 0, NOW, 4 if i < short else 40, 0)]
        return head + awards.journey.pack([*x[:251], x[251]+n, *x[252:272], n, *spots, *x[273:]])

    n = bisect_left(range(4000), size, key=lambda n: len(save(n)))
    out = save(n, len(save(n))-size)
    check("padded size", len(out), size)
    return out


def size_limit(app, data):
    """A claim may fill the save completely. One byte more must change nothing."""
    step = awards.expedition(data).steps[-1]
    old, new = step.before, step.after
    room = LIMIT-(len(new.raw)-len(old.raw))
    claim = awards.form("", old.rev, awards.CLAIM, **step.args)
    with fixture(deposits(old.raw, room)) as save:
        with resume(*app, save, new.at) as port:
            ok(request(port, *claim))
            compare_bytes(save.read_bytes(), deposits(new.raw, LIMIT))
        with preserved(save), resume(*app, save, new.at) as port:
            ok(request(port, awards.PAGE))
    with fixture(deposits(old.raw, room+1)) as save, preserved(save), resume(*app, save, new.at) as port:
        error(request(port, *claim), 400, "CAMPAIGN_LIMIT")
        ok(request(port, awards.PAGE))
    return LIMIT


def old_budget(app, data):
    """The fight began at level 100. One XP less would make that level 99."""
    g = awards.veteran(data)
    start = g.state
    with fixture(awards.named.ROOT) as save:
        target = awards.named.sibling(save, g.name)
        target.write_bytes(start.raw)
        with resume(*app, save, start.at) as port:
            ok(request(port, *awards.form(g.name, start.rev, awards.FIGHT, mob=1)))
        after = target.read_bytes()
        xp = awards.fields(after)[22]
        check("fight XP", xp > 1_000_000, True)
        for total in (xp-1, xp, xp+1):
            target.write_bytes(awards.update(after, {22: total}))
            with preserved(target), resume(*app, save, start.at) as port:
                reply = request(port, awards.scope(g.name)+"/encounter")
                if total < xp:
                    error(reply, 503, "CHARACTER_UNAVAILABLE")
                else:
                    ok(reply)
    return sum(start.view["stats"])


def run(*app):
    data = awards.reference(ROOT / "game")
    jobs = [lambda s=s: references(app, s) for s in SOURCES]
    jobs += [lambda: planned_hunt(app), lambda: planned_trips(app)]
    with ThreadPoolExecutor(len(jobs)) as pool:
        counts = sum(pool.map(lambda job: job(), jobs), Counter())
    names = [name for name, _ in OUTINGS.values()]
    check("every kind of battle", all(counts["battles", name] for name in names), True)
    return dict(binary_sha256=sha256(app[0].read_bytes()).hexdigest(),
                script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(), points=sum(STATS),
                outings={name: counts[name] for name in names},
                battles={name: counts["battles", name] for name in names},
                left_out=counts["left out"], rounds_compared=counts["rounds"],
                largest_claimed_save=size_limit(app, data), refused_old_budget=old_budget(app, data))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: outings.py BINARY ASSETS")
    print(json.dumps(run(*(Path(x).resolve() for x in sys.argv[1:])), indent=2))
