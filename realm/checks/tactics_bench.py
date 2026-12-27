"""Time private named hunts, paid talent resets and archived encounters on Linux.

python3 -B realm/checks/tactics_bench.py BINARY ASSET_DIR
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from stat import S_ISREG
import sys
from time import perf_counter_ns

from arrival_bench import DIRECTORY, verify_directory
from arrival_restart import ROOT, scoped, sibling, untouched
from compare import check, instance, request, unchanged
from gear_restart import FIGHT
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from kessa_compare import prefix
from lifecycle import NOW, error, fixture
from outfit_restart import rack
from pack_restart import packed
from styles_restart import practice
from tactics_restart import MIXED, forest_end, forest_start, history, report, template
from talents_restart import RESET, TREES, balance, book, controls, refunded, revised


MODES = {"hunt": "Hunt preview", "fight": "Direct hunt", "talents": "Magic talents",
         "reset": "Talent reset", "replay": "Archived encounter"}
FIRST = "first_characters_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First characters response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}


@dataclass(frozen=True)
class Cycle:
    name: str
    selected: bytes
    fought: bytes
    reset: bytes


def campaign(name):
    """Adapt the frozen mixed battle to a named player with five points in Vitality."""
    s = forest_start(MIXED)
    s.update(rev=42, discovered_at=NOW, character_xp=23, attributes=0)
    s["melee"]["xp"] = 77
    for node, remaining in zip(s["nodes"], (6, 6, 0)):
        node["remaining"] = remaining
    # Only site 3 is the singleton creation grant. Keep the older journey
    # and its discovery, with the same allocated stats as the new fight.
    s["journey"]["sites"][0].update(count=1, slots=[1, 0, 0, 1])
    origin = f"PR14 {name} {NOW} 14 ".encode()
    stats = MIXED.profile
    # The starter buckler has been discarded. Serial 1 remains retired.
    before = (origin + practice(melee=1) + rack(2) + prefix("PR11", [*stats, 4, *stats])
              + packed(s, stacks=[(9, 3, 1)]))
    selected = template(MIXED) + book(36) + before
    forest_end(s, MIXED, 43)
    s["extra"][:2] = [1, 1]
    after = (origin + practice(magic=(1, 1, NOW, 0), melee=1) + rack(2)
             + prefix("PR11", [*stats, 5, *stats, *stats]) + packed(s, stacks=[(9, 3, 0)]))
    head = history(MIXED) + template(MIXED)
    return Cycle(name, selected, head + book(36) + after, head + revised(after, 44, 13_950))


def schedule():
    cycles = [campaign(f"Hunter_{i:02}") for i in range(1, CYCLES + 1)]
    saves = sha256(ROOT)
    for plan in cycles:
        for raw in (plan.selected, plan.fought, plan.reset):
            check("save within input limit", len(raw) <= LIMIT, True)
            saves.update(raw)
    counts = dict(characters=CYCLES, hunts=CYCLES, rounds=10*CYCLES, potions=CYCLES,
                  melee_xp=3*CYCLES, magic_xp=CYCLES, resets=CYCLES, replays=CYCLES,
                  spent=50_050*CYCLES)
    return ROOT, cycles, dict(counts=counts, final_rev=44, final_turns=13_950,
                              save_sha256=sha256(cycles[-1].reset).hexdigest(),
                              saves_sha256=saves.hexdigest())


def verify_save(path, raw):
    status = path.lstat()
    check("private regular save", S_ISREG(status.st_mode) and status.st_nlink == 1, True)
    compare_bytes(path.read_bytes(), raw)


def encounter(page):
    log = report(page.html, MIXED)
    for phrase in ("<h2>Field Mouse</h2>", "10 rounds", "Combat template · 4 steps",
                   "Your HP 70 → 94 · Enemy HP 8 → 0", "Stamina 103 → 64 · Mana 53 → 38",
                   "Melee 1 · Ranged 1 · Magic 1"):
        check(phrase, log.count(phrase), 1)
    check("loot", re.findall(r'class="drop"><img [^>]+>([^<]*)</div>', log),
          ["1 × Rat Tail", "1 × Rat Pelt"])
    return log


def cycle(port, save, plan, responses):
    base = "/c/" + plan.name
    target = sibling(save, plan.name)
    times = {}

    def sample(mode, path, rev, turns, expected, form=None):
        with untouched(save, plan.name if form is not None else None):
            response, duration = timed(port, base + path, form)
            check("positive request time", 0 < duration < 2**63, True)
            times[mode] = duration
            responses.update(response[1])
            verify_save(target, expected)
            page = scoped(response, plan.name, rev)
            check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
            check("turn bank", page.html.count(f"<strong>{turns:,} <span>/ 64,800</span>"), 1)
            for action, fields in page.forms:
                if action in (base + FIGHT, base + RESET):
                    check("hidden controls", all(f.get("type") == "hidden" and "disabled" not in f
                                                 for f in fields), True)
            return page

    page = sample("hunt", "/hunt", 42, 64_000, plan.selected)
    for phrase in (f'href="{base}/templates/1">Hunt</a>', "Preview all 4 steps",
                   "Mana above 70% → Fire Bolt", "Carried potions · 1", "1 × Minor Health Potion"):
        check(phrase, phrase in page.html, True)
    fights = controls(page, base + FIGHT)
    check("fight forms", fights, [[("player", plan.name), ("rev", "42"), ("terms", "0-0-0"), ("mob", str(n))]
                                  for n in range(11)])
    fight = fights[MIXED.mob]
    log = encounter(sample("fight", FIGHT, 43, 63_950, plan.fought, fight))
    tree = sample("talents", TREES[2], 43, 63_950, plan.fought)
    balance(tree, 6, 5)
    check("learned spell", 'id="talent-36" data-state="Learned"' in tree.html
          and "Action unlocked · Fire Bolt" in tree.html, True)
    resets = controls(tree, base + RESET)
    check("reset form", resets, [[("player", plan.name), ("rev", "43"), ("terms", "0-0-0")]])
    reset = sample("reset", RESET, 44, 13_950, plan.reset, resets[0])
    refunded(reset, earned=6, prefix=base)
    replay = sample("replay", "/encounter", 44, 13_950, plan.reset)
    check("archived encounter", encounter(replay), log)
    check("mode order", list(times), list(MODES))
    return times, fight


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save:
        for plan in cycles:
            sibling(save, plan.name).write_bytes(plan.selected)
        initial = {path: path.stat() for path in save.parent.glob("*.save")}
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, DIRECTORY)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_directory(first, [plan.name for plan in cycles])
            check("startup files", set(save.parent.glob("*.save")), set(initial))
            for path, stamp in initial.items():
                unchanged(path, stamp)
            verify_save(save, root)
            responses = sha256(first[1])
            total = opened
            for i, plan in enumerate(cycles, 1):
                verify_save(sibling(save, plan.name), plan.selected)
                times, fight = cycle(port, save, plan, responses)
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Outside the samples and digest, retry the last pre-fight form.
            with untouched(save):
                error(request(port, f"/c/{plan.name}{FIGHT}", fight), 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_characters_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: tactics_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
