"""Time private, fixed-clock Forest Edge requests on Linux.

python3 -B realm/checks/ambushes_bench.py BINARY ASSET_DIR

Each synthetic named player starts with Patrol active and a nearly broken
bow. Project all saves offline. Restart and stale checks are untimed.
"""
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from arrival_bench import DIRECTORY, verify_directory
from arrival_restart import ROOT, scoped, sibling, untouched
from compare import check, instance, request
from hunt_bench import timed
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
from patrol_restart import Campaign
from rotations_restart import Editor
from tactics_bench import verify_save
from world_restart import EXPLORE


MODES = {"preview": "Explore preview", "explore": "Two ambushes", "replay": "Journey replay"}
FIRST = "first_characters_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First characters response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}


@dataclass(frozen=True)
class Cycle:
    name: str
    before: bytes
    after: bytes


def projection():
    """First named trip from patrol-plans.mjs at the pinned original revision.

    The second fight starts with fractional pools and no health potion.
    Keep post-efficiency awards separate so character XP floors to 0 + 1 + 0.
    """
    start = dict(named=True, crafted=False, actions=[6, 34, 2, 1], seed=28, hp=60, stamina=100,
                 mana=50, gold=119, weapon=42, condition=1, levels=[100, 20, 1],
                 xp=[1_000_000, 40000, 79], windows=[3499, 3499, 79], stock=[1, 1] + [0]*12)
    end = dict(start, seed=3101504936, hp=90, stamina=114, mana=38, condition=0, levels=[100, 20, 2],
               xp=[1_000_000, 40007, 80], windows=[3499, 3506, 80], stock=[0, 1] + [0]*12)
    fights = [
        dict(turn=30, mob=1, prefix=0, elite=0, seed=1330990068, rounds=7, result=1, hp=92,
             paid=[0, 3, 0], consumed=[1] + [0]*13, loot=[0, 1]),
        dict(turn=64, mob=0, prefix=0, elite=0, seed=2490338276, rounds=3, result=1, hp=90,
             paid=[0, 4, 1], consumed=[0]*14, loot=[5, 2]),
    ]
    trip = dict(lane="forest", before=30000, after=30000, tier=1, offered=100, spent=100,
                levels=start["levels"], reset=False, fights=fights, character=1, lost=0, end=end)
    game = Campaign(dict(name="benchmark", initial=start, trips=[trip]), sword=None)
    before, after = game.steps[-2:]
    check("projected action", (after.path, after.form),
          (f"/c/{game.owner}{EXPLORE}", dict(player=game.owner, rev=42, tier=1, focus=0, turns=100)))
    return game.owner.encode(), before.raw, after.raw


def schedule():
    owner, before, after = projection()
    cycles = []
    saves = sha256(ROOT)
    for i in range(1, CYCLES + 1):
        name = f"Patrol_{i:02}"
        pair = []
        for raw in (before, after):
            check("one owner", raw.count(owner), 1)
            named = raw.replace(owner, name.encode())
            check("campaign bound", len(named) <= LIMIT, True)
            saves.update(named)
            pair.append(named)
        cycles.append(Cycle(name, *pair))
    counts = dict(characters=CYCLES, journeys=CYCLES, ambushes=2*CYCLES, rounds=10*CYCLES,
                  potions=CYCLES, spent=100*CYCLES, ranged_xp=7*CYCLES, magic_xp=CYCLES,
                  character_xp=CYCLES, replays=CYCLES, restarted_replays=CYCLES, stale=1)
    return ROOT, cycles, dict(counts=counts, final_rev=43, final_turns=63900, final_hp=90,
                              final_stamina=114, final_mana=38, final_gold=119, final_character_xp=193,
                              save_sha256=sha256(cycles[-1].after).hexdigest(), saves_sha256=saves.hexdigest())


def offer(page, base):
    for link in ("/journey", "/templates/1"):
        check("served link " + link, base + link in page.links, True)
    forms = [fields for path, fields in Editor(page.html).forms if path == base + EXPLORE]
    check("explore form", len(forms), 1)
    fields = forms[0]
    check("controls", [a["name"] for a in fields], ["player", "rev", "terms", "tier", "focus", "turns"])
    check("enabled", all("disabled" not in a and "form" not in a for a in fields), True)
    tier, focus, turns = fields[3:]
    check("no focus offered", "0" in focus.get("options", []), True)
    check("tier offered", "1" in tier.get("options", []), True)
    check("nothing to look for", focus["value"], "0")
    check("turn offer", (turns.get("type"), turns.get("value"), "required" in turns,
                         int(turns["min"]) <= 100 <= int(turns["max"])), ("number", "100", True, True))
    return [(a["name"], a["value"]) for a in fields[:3]] + [("tier", "1"), ("focus", "0"), ("turns", turns["value"])]


def journal(html):
    check("trip charge", html.count("100 turns spent of 100 offered"), 1)
    check("health", html.count("Health 60 → 90 HP"), 1)
    check("ambush order", re.findall(r"<small>Turn (\d+)</small><h3>Ambush</h3>", html), ["30", "64"])
    check("paid XP", re.findall(r"\+(\d+) (Melee|Ranged|Magic|character) XP", html),
          [("7", "Ranged"), ("1", "Magic"), ("1", "character"), ("3", "Ranged"), ("0", "character"),
           ("4", "Ranged"), ("1", "Magic"), ("1", "character")])
    rounds = [int(n) for n in re.findall(r"<summary>Round (\d+) ", html)]
    check("round order", rounds, [*range(1, 8), *range(1, 4)])
    check("potion debit", html.count("Consumed 1 × Minor Health Potion"), 1)


def cycle(port, save, plan, responses):
    base = "/c/" + plan.name
    target = sibling(save, plan.name)
    times = {}

    def sample(mode, path, form=None):
        with untouched(save, plan.name if form else None):
            response, duration = timed(port, base + path, form)
        check("positive request time", 0 < duration < 2**63, True)
        times[mode] = duration
        responses.update(response[1])
        preview = mode == "preview"
        verify_save(target, plan.before if preview else plan.after)
        rev, turns = (42, 64000) if preview else (43, 63900)
        page = scoped(response, plan.name, rev)
        check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
        check("turn bank", page.html.count(f"<strong>{turns:,} <span>/ 64,800</span>"), 1)
        pools = re.findall(r"(Health|Stamina|Mana)</span>\s*<b>(\d+) <span>/", page.html)
        check("player pools", pools, list(zip(("Health", "Stamina", "Mana"),
                                             ("60", "100", "50") if preview else ("90", "114", "38"))))
        return page

    form = offer(sample("preview", "/explore"), base)
    paid = sample("explore", EXPLORE, form)
    journal(paid.html)
    replay = sample("replay", "/journey")
    check("complete replay", replay.html == paid.html, True)
    check("request order", list(times), list(MODES))
    return times, form, sha256(paid.html.encode()).digest()


def group(binary, assets, number, root, cycles, result):
    samples, journals = [], []
    with fixture(root) as save:
        for plan in cycles:
            sibling(save, plan.name).write_bytes(plan.before)
        with ExitStack() as servers:
            with untouched(save):
                start = perf_counter_ns()
                port, proc = servers.enter_context(instance(binary, assets, save.parent, NOW))
                ready = perf_counter_ns() - start
                first = request(port, DIRECTORY)
                opened = perf_counter_ns() - start
            check("startup order", 0 < ready < opened, True)
            verify_directory(first, [plan.name for plan in cycles])
            responses = sha256(first[1])
            total = opened
            for i, plan in enumerate(cycles, 1):
                times, form, digest = cycle(port, save, plan, responses)
                journals.append(digest)
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - start
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")

        # Outside the timing window, reuse the last served form and check
        # every archived response against its commit in a fresh process.
        with untouched(save), instance(binary, assets, save.parent, NOW) as (port, _):
            stale = request(port, f"/c/{cycles[-1].name}{EXPLORE}", form)
            error(stale, 409, "STALE_FORM")
            responses.update(stale[1])
            for plan, digest in zip(cycles, journals, strict=True):
                response = request(port, f"/c/{plan.name}/journey")
                check("restarted replay", (response[0], sha256(response[1]).digest()), (200, digest))
                verify_save(sibling(save, plan.name), plan.after)
            verify_save(save, root)
        return dict(process=number, ready_ns=ready, first_characters_ns=opened, elapsed_ns=elapsed,
                    peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS + 1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: ambushes_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
