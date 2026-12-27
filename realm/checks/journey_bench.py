"""Time Forest Edge journeys and exact read-only replays in private Linux games.

The digests and journeys leave out the list of fights in front of a save. hunt_compare.py checks that list."""
from hashlib import sha256
import json
from math import ceil
import os
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from bench import GROUPS, ROUNDS, WARMUPS
from compare import check, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import before_history, compare_bytes
from journey_compare import LIMIT, encode
from lifecycle import HERO, NOW, RECOVER, REST, fixture, ok, preserved
from work_bench import town

OFFER = 500
START = 5_400
CYCLES = WARMUPS + ROUNDS
LEVELS = (1, 1, 2, 3, 1, 1, 2, 3, 2, 3, 4)
TITLES = ("Journey complete", "Victory", "Knocked out", "Wounded escape", "Clean escape")
EVENTS = ("", "Ambush", "Site discovered", "Gathering spot", "Hidden cache",
          "Exit discovered", "World event")


def initial():
    # A quiet previous journey, level-four melee, free account. Seed 17 puts
    # a site and a deposit ahead of the first ambush, even if it aborts.
    state = town(dict(HERO, turns=64_000, carry=51, hp=125, stamina=106, mana=53), 37)
    state.update(zone=1, discovered_at=NOW - 60_000, seed=17, gold=119,
                 character_xp=192, attributes=1, extra=[0] * 5, last=[0] * 12,
                 melee=dict(xp=640, window=0, reset_at=NOW, points=3),
                 records=[dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0] * 11)
                          for _ in LEVELS])
    for node in state["nodes"]:
        node["remaining"] = 80
    summary = dict(at=NOW, offered=100, spent=100, tier=1, before=START - 100, prior_exits=0,
                   skill_xp=0, character_xp=0, lost=0, start_hp=125, end_hp=125)
    state["journey"] = dict(progress=START, exits=0, next_id=3, gear=[0] * 20, nodes=[],
                            sites=[], summary=summary, drops=[0] * 12, events=[])
    return encode(state)


def tier(progress):
    return min(4, 1 + progress // 7_500)


def level(xp):
    return max(n for n in range(1, 101) if n == 1 or xp >= min(100, 10 * n) * n * n)


def word(seed):
    return (1_664_525 * seed + 1_013_904_223) % 2**32


def tape(seed, progress, exits, turns=OFFER):
    """Generate the whole free-account tape, including unresolvable exit rolls."""
    x = max(0, (progress / 30_000 * 100 - 50) / 50)
    rates = [.005, .0015, .0005, .0002, .0001 * (1 + 19 * x) if exits != 3 else 0, .0001]
    hits = []
    for turn in range(1, turns + 1):
        for kind, rate in enumerate(rates, 1):
            if not rate:
                continue
            seed = word(seed)
            if seed / 2**32 < rate:
                hits.append((turn, kind))
                if kind >= 5:
                    rates[kind - 1] = 0
    return hits, seed


def pack(fields):
    return ("PR5 " + " ".join(map(str, fields)) + "\n").encode("ascii")


def unpack(raw):
    check("save size", len(raw) <= LIMIT, True)
    fields = list(map(int, raw.split()[1:]))
    check("unsigned save", len(fields) >= 298 and min(fields) >= 0, True)
    compare_bytes(raw, pack(fields))
    return fields


def report(fields):
    """Split the variable tail without trusting a count to allocate storage."""
    pos = 272

    def take(n):
        nonlocal pos
        pos += n
        check("short journal", pos <= len(fields), True)
        return fields[pos - n:pos]

    nodes = [take(5) for _ in range(take(1)[0])]
    sites = []
    for _ in range(take(1)[0]):
        header = take(5)
        sites.append(header + take(4 * header[4]))
    summary, drops = take(11), take(12)
    events = [take(8) for _ in range(take(1)[0])]
    check("journal length", pos, len(fields))
    return nodes, sites, summary, drops, events


def discoveries(before, after, journal, expected, selected):
    nodes, sites = report(before)[:2]
    next_id, gear = before[251], before[252:272]
    actual_nodes, actual_sites, _, _, events = journal
    draws = 0
    for _, kind, a, b, c, d, e, f in events:
        if kind in (2, 3):
            check("discovery ID", a, next_id)
            next_id += 1
        if kind == 2:
            check("site", b <= 2 and c <= 1 and e == f == 0 and len(sites) < len(actual_sites), True)
            site = actual_sites[len(sites)]
            check("site header", site[:5], [a, NOW, b, c, d])
            rooms = site[8::4]
            check("room layout", rooms == sorted(rooms) and set(rooms) == set(range(1, c + 2))
                  and all(2 + c <= rooms.count(room) <= 4 + c for room in set(rooms)), True)
            for i in range(5, len(site), 4):
                mob, role, prefix, _ = site[i:i + 4]
                check("site slot", mob < 11 and LEVELS[mob] <= selected and mob // 4 == b
                      and role <= 1 and prefix <= 10, True)
            sites.append(site)
            draws += 3 + c + 4 * d
        elif kind == 3:
            check("deposit", b < 3 and 15 <= c <= 80 and d == e == f == 0, True)
            nodes.append([a, b, NOW, c, 0])
            draws += 2
        elif kind == 4:
            check("cache", a < 3 and 2 <= b + c + d <= 4 and
                  ((e == f == 0) or (e in ((1,), (2,), (3, 4))[a] and 1 <= f <= 5)), True)
            for i, gems in enumerate((b, c, d)):
                expected[52 + i] += gems
            if e:
                gear[(e - 1) * 5 + f - 1] += 1
            draws += 3 + b + c + d + 2 * bool(e)
        elif kind == 5:
            # The schedule cannot reach 18,000. Only Deep Forest is eligible.
            check("exit", [a, b, c, d, e, f], [1, 0, 0, 0, 0, 0])
            draws += 1
        elif kind == 6:
            check("world event", 1 <= a <= 10 and b == c == d == e == f == 0, True)
            draws += 2
    check("retained discoveries", (actual_nodes, actual_sites), (nodes, sites))
    check("next ID and gear", after[251:272], [next_id, *gear])
    return draws


class Campaign:
    """Check the same commits live and offline. Only journey saves need recording."""

    def __init__(self):
        raw = initial()
        self.fields = unpack(raw)
        self.saves = sha256(raw)
        self.counts = dict(journeys=0, replays=0, spent=0, refunded=0, victories=0, aborts=0,
                           nodes=0, sites=0, recoveries=0, travels=0, rests=0, rest_turns=0)

    def form(self):
        return dict(rev=self.fields[0], turns=OFFER, tier=tier(self.fields[249]))

    def accept(self, raw):
        old, new = self.fields, unpack(raw)
        journal = report(new)
        nodes, sites, summary, drops, events = journal
        _, _, spent, _, _, _, skill, character, lost, _, end_hp = summary
        selected = tier(old[249])
        hits, seed = tape(old[20], old[249], old[250])
        # An ineligible exit still consumes its one-shot slot.
        hits = [(t, k) for t, k in hits if k != 5 or (old[249] >= 12_000 and not old[250])]
        abort = next((ev for ev in events if ev[1] == 1 and ev[5] != 1), None)
        if abort:
            hits = [hit for hit in hits if hit <= (abort[0], 1)]
        check("journey tape", [(ev[0], ev[1]) for ev in events], hits)
        check("charged through abort", spent, abort[0] if abort else OFFER)
        check("departure", (old[17], old[5], old[11], old[1] >= OFFER), (1, 125, 0, True))
        check("summary", summary[:6], [NOW, OFFER, spent, selected, old[249], old[250]])
        check("health", [summary[9], end_hp], [old[5], new[5]])
        check("progress and exits", new[249:251],
              [old[249] + spent, old[250] | int(any(k == 5 for _, k in hits))])
        # Build the fixed prefix from the departure state plus observed combat
        # outcomes. Preserve unrelated logs, clocks, carry and starter nodes.
        expected = old[:249]
        draws = discoveries(old, new, journal, expected, selected)
        expected[0] += 1
        expected[1] -= OFFER
        expected[1] += OFFER - spent
        hp, stamina = old[5], old[7]
        average = (level(old[63]) + 2) // 3
        wins = rounds = 0
        for _, kind, mob, prefix, elite, result, length, remaining in events:
            if kind != 1:
                continue
            check("ambush", mob < 11 and LEVELS[mob] <= selected and prefix <= 10 and elite <= 1
                  and 1 <= result <= 4 and 1 <= length <= 100, True)
            row = 72 + 15 * mob
            expected[row + 3] |= 1 << prefix
            rounds += length
            draws += 6  # selection, prefix, role and initiative
            for turn in range(length):
                if turn:
                    stamina = min(stamina + (10 + .2 * average), 100 + 3 * average)
                if stamina >= 10:
                    stamina -= 10
            if result == 1:
                check("survived", 0 < remaining <= hp, True)
                expected[row + 4 + prefix] += 1
                wins += 1
            else:
                draws += 1
                check("flee HP", remaining, (0, 1, 18)[result - 2])
                if result == 2:
                    expected[11], expected[17:19] = 125, [0, 2]
                injury = new[row:row + 3]
                check("injury", injury == [0] * 3 or
                      (0 < injury[0] < injury[1] <= 160 and injury[2] == NOW), True)
                expected[row:row + 3] = injury
            hp = remaining
        expected[5], expected[7] = hp, int(stamina)
        check("gold loss", lost, int(old[21] * (.30, .15, .05)[abort[5] - 2]) if abort else 0)
        expected[21] -= lost
        check("XP", wins <= skill <= 112 * wins and 0 <= 3 * skill - 10 * character <= 9 * wins, True)
        expected[22] += character
        expected[23] = level(expected[22]) - 1
        expected[63] += skill
        expected[64] += skill
        expected[66] = level(expected[63]) - 1
        maxima = (5, 3, 6, 3, 4, 4, 2, 2, 1, 1, 1, 1)
        for index, qty, maximum in zip((*range(67, 72), *range(42, 48), 50), drops, maxima):
            check("drop bound", qty <= maximum * wins, True)
            expected[index] += qty
        # Exact on non-combat trips. Combat rolls and victory drops have
        # variable lengths. Check reachability from the *full* tape cursor.
        # Each victory evaluates two to five loot chances, with one
        # additional draw per winning stack. Each round uses at most eight.
        for _ in range(draws + 2 * wins):
            seed = word(seed)
        for _ in range(8 * rounds + 8 * wins):
            if seed == new[20]:
                break
            seed = word(seed)
        expected[20] = seed
        compare_bytes(pack(new[:249]), pack(expected))
        self.fields = new
        self.saves.update(raw)
        self.counts["journeys"] += 1
        self.counts["spent"] += spent
        self.counts["refunded"] += OFFER - spent
        self.counts["victories"] += wins
        self.counts["aborts"] += int(bool(abort))
        self.counts.update(nodes=len(nodes), sites=len(sites))
        return summary, events, abort

    def prepare(self):
        """Project every intervening paid commit, retaining the entire journal."""
        x = self.fields

        def pay(path, cost, **controls):
            form = dict(rev=x[0], **controls)
            x[0] += 1
            x[1] -= cost
            raw = pack(x)
            self.saves.update(raw)
            return path, form, raw

        if x[11]:
            x[5], x[11] = 31, 0
            self.counts["recoveries"] += 1
            yield pay(RECOVER, 125)
            x[17:19] = [1, 0]
            self.counts["travels"] += 1
            yield pay("/play/travel", 50, destination=1)
        average = (level(x[63]) + 2) // 3
        maximum = 100 + 3 * average
        cost = max(ceil((125 - x[5]) / 3), ceil((maximum - x[7]) / (5 + .3 * average)))
        if cost:
            x[5], x[7] = 125, maximum
            self.counts["rests"] += 1
            self.counts["rest_turns"] += cost
            yield pay(REST, cost, pool=0, turns=50)

    def result(self):
        x, counts = self.fields, self.counts
        check("cycles", (counts["journeys"], counts["replays"]), (CYCLES, CYCLES))
        check("mixed journey", min(counts[k] for k in ("victories", "nodes", "sites")) > 0
              and tier(x[249]) > 1, True)
        return dict(counts=counts, final_rev=x[0], final_turns=x[1], final_progress=x[249],
                    save_sha256=sha256(pack(x)).hexdigest(), saves_sha256=self.saves.hexdigest())


def verify_page(response, fields, summary, events, abort):
    page = ok(response)
    _, offered, spent, selected, before, _, skill, character, lost, hp, end = summary
    title = TITLES[abort[5]] if abort else TITLES[0]
    check("revision", re.findall(r"<span>Save (\d+)</span>", page), [str(fields[0])])
    check("outcome", re.findall(r"<h1>(.*?)</h1><h2>(.*?)</h2>", page),
          [(title, f"Tier {selected} · {spent:,} turns spent of {offered:,} offered")])
    check("balance", f"<strong>{fields[1]:,} <span>/ 64,800</span>" in page, True)
    check("progress", f"Health {hp} → {end} HP<br>Exploration {before:,} → {fields[249]:,} / 30,000 turns"
          in page, True)
    check("unlock", re.findall(r"<b>Tier (\d+) unlocked</b>", page),
          [str(selected + 1)] if tier(fields[249]) > selected else [])
    check("refund", re.findall(r"(\d+) turns refunded · Lost (\d+) gold", page),
          [(str(offered - spent), str(lost))] if abort else [])
    check("XP", f"+{skill:,} Melee XP · +{character:,} character XP" in page, True)
    check("events", re.findall(r"<small>Turn (\d+)</small><h3>(.*?)</h3>", page),
          [(str(ev[0]), EVENTS[ev[1]]) for ev in events])


def replay(port, save, response):
    with preserved(save):
        log, elapsed = timed(port, "/journey")
        check("complete replay", log, response)
    return log, elapsed


def group(binary, assets, number):
    campaign = Campaign()
    journeys, samples = [], []
    with fixture(pack(campaign.fields)) as save:
        previous = save.stat()
        start = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - start
            first = request(port, "/explore")
            opened = perf_counter_ns() - start
            page = ok(first)
            check("explore form", 'action="/play/explore"' in page and
                  f'name="rev" value="{campaign.fields[0]}"' in page, True)
            check("starting tiers", re.findall(r'<option value="(\d+)" selected>Tier', page), ["1"])
            unchanged(save, previous)
            compare_bytes(save.read_bytes(), pack(campaign.fields))
            responses = sha256(first[1])
            for cycle in range(1, CYCLES + 1):
                response, elapsed = timed(port, "/play/explore", campaign.form())
                raw = before_history(save.read_bytes())
                summary, events, abort = campaign.accept(raw)
                verify_page(response, campaign.fields, summary, events, abort)
                journeys.append(raw.decode("ascii"))
                log, read = replay(port, save, response)
                campaign.counts["replays"] += 1
                responses.update(response[1])
                responses.update(log[1])
                if cycle > WARMUPS:
                    samples.append(dict(cycle=cycle, explore=elapsed, replay=read))
                if cycle < CYCLES:
                    for path, form, expected in campaign.prepare():
                        step = request(port, path, form)
                        check(path, re.findall(r"<span>Save (\d+)</span>", ok(step)), [str(form["rev"] + 1)])
                        compare_bytes(save.read_bytes(), expected)
                        responses.update(step[1])
            elapsed = perf_counter_ns() - start
            peak = peak_kib(proc.pid)
            return dict(process=number, ready_ns=ready, first_explore_ns=opened, elapsed_ns=elapsed,
                        peak_kib=peak, **campaign.result(), responses_sha256=responses.hexdigest(),
                        samples_ns=samples), journeys


def checked_binary(binary):
    image = binary.read_bytes()
    verdict = Path(str(binary) + ".verdict")
    if not image or verdict.read_bytes() != image or os.path.lexists(str(verdict) + ".axioms"):
        raise ValueError("Expected the checked application binary")
    return sha256(image).hexdigest()


def peak_kib(pid):
    status = Path(f"/proc/{pid}/status").read_text()
    peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
    if not peak:
        raise ValueError("Missing or invalid server peak memory")
    return int(peak[1])


def measure_groups(binary, assets, identify, schedule, group):
    """Run one plan in numbered processes. The program must not change from before the plan to the end."""
    digest = identify(binary)
    plan = schedule()
    groups = [group(binary, assets, number, *plan) for number in range(1, GROUPS + 1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", identify(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


def measure(binary, assets):
    digest = checked_binary(binary)
    groups = []
    for number in range(1, GROUPS + 1):
        process, commits = group(binary, assets, number)
        if groups:
            check("journey history", commits, journeys)
            for key in ("save_sha256", "saves_sha256", "responses_sha256"):
                check(key, process[key], groups[0][key])
        else:
            journeys = commits
        groups.append(process)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, journeys=journeys, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: journey_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=2))
