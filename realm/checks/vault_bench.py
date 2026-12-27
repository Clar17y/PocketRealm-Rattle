"""Time paid Deep Forest rooms and unchanged replays in private Linux games.

The schedule needs neither Node nor a checkout of the original game. See
realm/vault/results/test_workload.py for the pinned service projection.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from compare import check, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, level
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from vault_world import encode


PLAY = "/play/world-room"
# Pinned results per fight: end seed (including chest), hits dealt, hits
# taken and (HP, stamina, second wolf HP) each round. Mana stays at 53 and
# the first wolf always falls in round one.
FIGHTS = (
    (671228148, 3, 0, ((130, 109, 21), (130, 116, 8), (130, 123, 0))),
    (1991483164, 2, 1, ((129, 129, 13), (129, 136, 0))),
    (2462626218, 2, 3, ((128, 142, 13), (125, 149, 13), (123, 156, 13), (123, 163, 0))),
    (1241760860, 3, 1, ((123, 169, 31), (118, 176, 11), (118, 183, 0))),
    (4150625538, 2, 0, ((118, 189, 21), (118, 196, 0))),
    (2315355370, 2, 1, ((117, 202, 13), (117, 202, 0))),
    (1933935058, 2, 1, ((116, 202, 13), (116, 202, 0))),
    (1672103605, 3, 2, ((114, 202, 31), (106, 202, 11), (106, 202, 0))),
    (4186284371, 2, 0, ((106, 202, 21), (106, 202, 0))),
    (3832853740, 2, 0, ((106, 202, 13), (106, 202, 0))),
    (4258096269, 2, 2, ((105, 202, 13), (103, 202, 13), (103, 202, 0))),
    (2289389630, 3, 2, ((99, 202, 31), (94, 202, 3), (94, 202, 0))),
    (4156575572, 2, 0, ((94, 202, 21), (94, 202, 0))),
    (728049323, 2, 0, ((94, 202, 13), (94, 202, 13), (94, 202, 0))),
    (3787466916, 2, 0, ((94, 202, 13), (94, 202, 0))),
    (2122690829, 3, 1, ((94, 202, 31), (86, 202, 9), (86, 202, 9), (86, 202, 0))),
    (3993463531, 2, 0, ((86, 202, 21), (86, 202, 0))),
    (1105548772, 2, 0, ((86, 202, 13), (86, 202, 0))),
    (2171433484, 2, 1, ((85, 202, 13), (85, 202, 0))),
    (1880220668, 4, 2, ((82, 202, 31), (77, 202, 17), (77, 202, 1), (77, 202, 0))),
)
# Merged in first grant order. Only site 7 also grants recipe 33.
MATERIALS = {33: "Wolf Pelt", 35: "Wolf Fang", 69: "Health Potion"}
CHESTS = {
    3: ((33, 93), (35, 57), (69, 6)),
    4: ((33, 99), (35, 35), (69, 6)),
    5: ((33, 131), (35, 45), (69, 4)),
    6: ((33, 66), (69, 14), (35, 53)),
    7: ((33, 109), (35, 37), (69, 3)),
}


@dataclass(frozen=True)
class Page:
    rev: int
    turns: int
    hp: int
    stamina: int
    save: bytes


@dataclass(frozen=True)
class Room(Page):
    site: int
    room: int
    start_hp: int
    start_stamina: int
    dealt: int
    taken: int
    rounds: tuple
    xp: int
    drops: tuple
    learned: bool

    @property
    def form(self):
        return (("rev", self.rev - 1), ("site", self.site))


def schedule():
    """Project PR9 and all 20 PR10 saves before the first server starts."""
    check("fixture length", len(FIGHTS), CYCLES)
    slots = [(11, role, 1, i // 2 + 1) for i, role in enumerate((1, 0, 0, 0, 0, 0, 0, 2))]
    sites = [dict(id=i, zone=2, at=NOW, family=3, size=2, slots=slots, status=(0, 0, 0))
             for i in range(3, 8)]
    journey = dict(at=NOW, to=2, end=2, offered=100, spent=100, level=100, tier=1, before=0,
                   after=100, revealed=0, skill_xp=0, character_xp=0, lost=0, start_hp=125,
                   end_hp=125, drops=[], events=[[3, i*10, i, 3, 2, 8] for i in range(3, 8)])
    journey["from"] = 2
    melee = dict(xp=1_000_000, window=0, reset_at=NOW, points=99)
    stacks = {}
    state = dict(zone=2, home=0, previous=1, rev=37, turns=2000, seed=10, hp=130, stamina=103,
                 mana=53, gold=119, recovery=0, time=NOW, melee=melee, character_xp=192, attributes=1,
                 mask=15, wear=[0, 0], stacks=stacks, gear={}, recipes=0, sites=sites, journey=journey,
                 next_id=8, forest=dict(seed=4055616904, xp=8, character=2))
    saves = sha256()

    def snapshot():
        raw = encode(state)
        check("save within input limit", len(raw) <= LIMIT, True)
        saves.update(raw)
        return state["rev"], state["turns"], state["hp"], state["stamina"], raw

    start = Page(*snapshot())
    cycles = []
    for i, (seed, dealt, taken, rounds) in enumerate(FIGHTS):
        den = sites[0]
        site, room = den["id"], i % 4 + 1
        # Discovery starts with the elite, combat starts with the ordinary wolf.
        party = sorted((slot[:3] for slot in slots if slot[3] == room), key=lambda slot: slot[1])
        complete = int(room == 4)
        xp = (24, 20, 20, 30)[room - 1]
        character = xp * 3 // 10
        hp, stamina, remaining = rounds[-1]
        check("living victor", hp > 0 and remaining == 0, True)
        last = dict(at=NOW, id=site, zone=2, family=3, room=room, total=4, hp=state["hp"],
                    stamina=state["stamina"], mana=53, level=100, mask=15, seed=state["seed"],
                    gold=119, party=party, complete=complete, automatic=room, elites=1, minis=complete,
                    known=1 | state["recipes"], skill_xp=xp, character_xp=character)
        state.update(last=last, rev=state["rev"]+1, turns=state["turns"]-50*len(party),
                     seed=seed, hp=hp, stamina=stamina)
        state["wear"][0] += 3 * taken
        state["wear"][1] += 3 * dealt
        melee["xp"] += xp
        melee["window"] += xp
        state["character_xp"] += character
        state["attributes"] = level(state["character_xp"]) - 1
        drops = CHESTS[site] if complete else ()
        learned = bool(complete and site == 7)
        if complete:
            sites.pop(0)
            for item, qty in drops:
                stacks[item] = stacks.get(item, 0) + qty
            if learned:
                state["recipes"] |= 1 << 32
        else:
            den["status"] = ((1 << (2 * room)) - 1, 0, room)
        plan = Room(*snapshot(), site, room, last["hp"], last["stamina"], dealt, taken,
                    rounds, xp, drops, learned)
        cycles.append(dict(room=plan))

    check("exact budget", (plan.turns, sites), (0, []))
    counts = dict(rooms=CYCLES, logs=CYCLES, cleared=len(CHESTS), kills=2*CYCLES,
                  spent=start.turns-plan.turns, rounds=sum(len(f[3]) for f in FIGHTS),
                  skill_xp=melee["window"], character_xp=state["character_xp"]-192)
    result = dict(counts=counts, final_rev=plan.rev, final_turns=plan.turns, final_hp=plan.hp,
                  final_stamina=plan.stamina, final_gold=state["gold"], final_seed=state["seed"],
                  final_recipes=1 | state["recipes"], final_sites=len(sites),
                  save_sha256=sha256(plan.save).hexdigest(), saves_sha256=saves.hexdigest())
    return start, cycles, result


def verify_stats(response, plan):
    page = ok(response)
    check("save metadata", re.findall(r'<div class="meta"><span>([^<]+)</span><span>Save (\d+)</span>', page),
          [("Deep Forest", str(plan.rev))])
    check("turn bank", page.count(f"Turns · Free</small><strong>{plan.turns:,} <span>/ 64,800</span>"), 1)
    check("resource pools", re.findall(r"<b>(\d+) <span>/ (\d+)</span></b>", page),
          [(str(plan.hp), "130"), (str(plan.stamina), "202"), ("53", "53")])
    check("no extra receipt", 'role="status"' in page, False)
    return page


def verify_sites(response, plan):
    page = verify_stats(response, plan)
    check("sites", page.count("<h2>Discovered sites · 5</h2>"), 1)
    check("world actions", page.count('action="/play/world-room"'), 5)
    check("opening rooms", re.findall(
        r'<p>Room 1 · 2 opponents · 100 turns</p><form method="post" action="/play/world-room">\s*'
        r'<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0"><input type="hidden" name="site" value="(\d+)">\s*'
        r'<button aria-label="Auto-fight room 1 at site #(\d+) for 100 turns">Auto-fight room 1 · 100 turns</button>',
        page), [(str(plan.rev), str(i), str(i)) for i in range(7, 2, -1)])


def verify_log(response, plan):
    page = verify_stats(response, plan)
    room = plan.room
    elite, mini = int(room == 1), int(room == 4)
    title = "Site cleared" if mini else "Room cleared"
    role = ("Elite", "Ordinary", "Ordinary", "Mini-boss")[room-1]
    for phrase in ("<small>Deep Forest · Room log</small>",
                   f"<h1>{title}</h1><h2>Site #{plan.site} · Room {room} of 4</h2>",
                   f"Automatic battle · {len(plan.rounds)} rounds · Spent 100 turns<br>"
                   f"Rooms cleared automatically · {room} · Elites defeated · 1 · Mini-bosses defeated · {mini}</p>",
                   f'<div class="notice">+{plan.xp} Melee XP · +{plan.xp*3//10} character XP',
                   f"Melee level 100 · Hits dealt {plan.dealt} · Hits taken {plan.taken}<br>",
                   f"Your HP {plan.start_hp} → {plan.hp} · Stamina {plan.start_stamina} → {plan.stamina} · Mana 53 → 53</p>",
                   f"Defeated this attempt · {2-elite-mini} ordinary · {elite} elite · {mini} mini-boss",
                   'href="/sites">View sites</a>' if mini else f'href="/sites#site-{plan.site}">Return to site #{plan.site}</a>'):
        check(phrase, page.count(phrase), 1)
    check("chest", page.count("<h3>Site chest · Loot rolled</h3>"), mini)
    check("merged drops", re.findall(r">(\d+) × ([^<]+)</div>", page),
          [(str(qty), MATERIALS[item]) for item, qty in plan.drops])
    check("recipe", re.findall(r"Recipe learned · <b>([^<]+)</b>", page),
          ["Wolfsbane Blade"] if plan.learned else [])
    check("defeated party", re.findall(r"Young Wolf · Weak · ([^<]+) · Level 4 · <b>Defeated</b>", page),
          ["Ordinary", role])
    check("round count", page.count("<summary>Round "), len(plan.rounds))
    check("round history", re.findall(
        r"<summary>Round (\d+) <span>(\d+) HP</span></summary>\s*"
        r'<p><b>You</b> · (\d+) HP · (\d+) stamina · 53 mana</p><ol class="opponents">'
        r"<li>Young Wolf · Weak · Ordinary · <b>0 HP</b></li>"
        r"<li>Young Wolf · Weak · ([^<]+) · <b>(\d+) HP</b></li></ol>", page),
        [(str(i), str(hp), str(hp), str(stamina), role, str(foe))
         for i, (hp, stamina, foe) in enumerate(plan.rounds, 1)])


def group(binary, assets, number, start, cycles, result):
    samples = []
    with fixture(start.save) as save:
        previous = save.stat()
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, "/sites")
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_sites(first, start)
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), start.save)
            responses = sha256(first[1])
            for cycle, steps in enumerate(cycles, 1):
                plan = steps["room"]
                response, paid = timed(port, PLAY, plan.form)
                verify_log(response, plan)
                compare_bytes(save.read_bytes(), plan.save)
                with preserved(save):
                    replay, read = timed(port, "/room-log")
                    check("replayed receipt", replay, response)
                check("positive request times", paid > 0 and read > 0, True)
                responses.update(response[1])
                responses.update(replay[1])
                if cycle > WARMUPS:
                    samples.append({"cycle": cycle, "room": paid, "room-log": read})
            duration = perf_counter_ns() - before
            check("elapsed time", duration > opened, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Replay the exact final form after the timed campaign. Staleness
            # must win even though the site is gone and no turns remain.
            reject(port, save, PLAY, plan.form, 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_sites_ns=opened, elapsed_ns=duration,
                        peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(),
                        samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS + 1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: vault_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
