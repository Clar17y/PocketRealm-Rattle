"""Time the first gathering achievement in private, fixed-clock Linux games.

Supply tracked birth saves with no gathering history. Forecast every write
offline. Creation, cold load, four warmups and restart are outside the samples.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

import arrival_restart as named
from artisan_restart import birth
from badge_restart import NONE, PAGE, envelope, update
from compare import check, entries, instance, request, unchanged
from field_bench import NODES
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, word
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
from outfit_restart import base_fields
from quests_bench import record
from smith_bench import once


MODES = dict(overview="First achievements", home="Forest Edge", mine="Mine six copper",
             chop="Gather three oak", near="Nine gathers", unlock="Earn Prospector",
             earned="Updated achievements", later="Gather two more oak", tiers="All gathering tiers")
FIRST = "first_badges_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First achievements response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
GATHER = "/play/gather"
# Pinned achievementChains.ts sorts by tier ?? threshold. Prospector has
# no explicit tier, so its rank (10) follows tiers 2, 3 and 4.
DETAIL = PAGE + "/detail/35"
TIERS = (("Harvester", 100), ("Resource Baron", 500), ("Strip Miner", 1000), ("Prospector", 10))


@dataclass(frozen=True)
class Visit:
    path: str
    form: tuple | None
    raw: bytes
    actions: int
    receipt: str = ""


def cycle(name, starter):
    base = "/c/" + name
    body = starter.replace(named.FIRST.encode(), name.encode(), 1)
    named.initial(body, name)
    actions, awards = 0, {}

    def visit(path, form=None, receipt=""):
        view = dict(values={"9": actions, "12": 30*actions}, owned=list(awards))
        raw = envelope(body, NOW, NOW, 1, 0, NONE, view, {}, awards)
        check("save size", len(raw) <= LIMIT, True)
        return Visit(base + path, form, raw, actions, receipt)

    def gather(node, n):
        nonlocal body, actions
        x = base_fields(body)
        capacity, skill = 24 + 2*node, 30 + 4*node
        check("available at level one", 0 < n <= x[capacity] and x[skill] < 80, True)
        # One draw per action. Character XP rounds down per submission.
        seed, gems = x[20], 0
        for _ in range(n):
            seed = word(seed)
            gems += seed / 2**32 < .03
        spent, xp, gain = 30*n, 5*n, 3*n//2
        turns = min(x[1], 64800) - spent
        body = update(body, {0: x[0]+1, 1: turns, 20: seed, 22: x[22]+gain,
                             capacity: x[capacity]-n, skill: x[skill]+xp, skill+1: x[skill+1]+xp,
                             42+node: x[42+node]+n, 45+node: x[45+node]+gems})
        actions += n
        if actions >= 10:
            awards.setdefault(34, (NOW, 0))
        item, trade, gem = NODES[node]
        loot = f"{n} × {item}" + (f" · {gems} × {gem}" if gems else "")
        supply = "Depleted" if n == x[capacity] else f"{x[capacity]-n} left at this spot"
        receipt = (f"Saved · Gathered {loot} · {supply} · +{xp} {trade} XP · +{gain} character XP"
                   f" · Spent {spent} turns · {turns:,} remaining")
        form = (("player", name), ("rev", str(x[0])), ("node", str(node)), ("turns", str(spent)))
        return visit(GATHER, form, receipt)

    return dict(overview=visit(PAGE), home=visit("/"), mine=gather(0, 6), chop=gather(1, 3),
                near=visit(DETAIL), unlock=gather(1, 1), earned=visit(PAGE),
                later=gather(1, 2), tiers=visit(DETAIL))


def schedule():
    starter = birth()
    saves, visits = sha256(named.ROOT), sha256()
    cycles = {}
    for i in range(1, CYCLES+1):
        name = f"Rowan_{i:02d}"
        plan = cycles[name] = cycle(name, starter)
        check("request order", list(plan), list(MODES))
        if i == 1:
            record(visits, "cold", plan["overview"].path, None, plan["overview"].raw)
        for mode, v in plan.items():
            if mode == "overview" or v.form:
                saves.update(v.raw)
            record(visits, mode, v.path, v.form, v.raw)
    final = plan["tiers"]
    record(visits, "restart", final.path, None, final.raw)
    record(visits, "stale", plan["unlock"].path, plan["unlock"].form, final.raw)
    counts = dict(characters=CYCLES, gathers=4*CYCLES, actions=12*CYCLES, turns_spent=360*CYCLES,
                  draws=12*CYCLES, unlocks=CYCLES, restarts=1, stale=1, requests=len(MODES)*CYCLES+3)
    x = base_fields(final.raw)
    return named.ROOT, cycles, dict(clock=NOW, counts=counts, final_rev=x[0], final_turns=x[1],
                                    final_seed=x[20], final_actions=final.actions, unlocked=[34],
                                    save_sha256=sha256(final.raw).hexdigest(),
                                    saves_sha256=saves.hexdigest(), visits_sha256=visits.hexdigest())


def achievements(page, base, actions, detail):
    html = page.html
    earned = int(actions >= 10)
    once(html, "<h1>Achievements</h1>", f"<b>{earned} / 155 unlocked</b>", "<span>0 unclaimed</span>",
         f'aria-label="Achievements unlocked" value="{earned}" max="155"',
         f"Gathering <span>{earned}/4</span>", "Active title · None")
    check("no title or claim", named.Page(named.unguided(html)).forms, [])
    check("category", base + PAGE + "/gathering" in page.links, True)
    cards = re.findall(r"<article\b[^>]*>(.*?)</article>", html, re.S)
    check("chain count", len(cards), 4 if detail else 59)
    gathering = [c for c in cards if "<small>gathering</small>" in c]
    tiers = TIERS if detail else TIERS[:1]
    check("gathering tiers", len(gathering), len(tiers))
    for card, (title, goal) in zip(gathering, tiers):
        status = "Unlocked" if actions >= goal else "Locked"
        progress = min(actions, goal)
        once(card, f"<h3>{title}</h3>", f"<strong>{status}</strong>", f"<b>{progress} / {goal:,}</b>")
        check("gathering progress", re.findall(r'<progress\b[^>]*value="(\d+)" max="(\d+)"', card),
              [(str(progress), str(goal))])
    if not detail:
        once(gathering[0], f'href="{base}{DETAIL}">View all tiers · {earned} / 4 unlocked')


def forest(page, base, x):
    once(page.html, "<h1>Forest Edge</h1>", f'href="{base}{PAGE}">Achievements</a>')
    action = base + GATHER
    forms = [fields for path, fields in page.forms if path == action]
    nodes = [i for i in (0, 1) if x[24+2*i]]
    check("available nodes", page.values(action, "node"), list(map(str, nodes)))
    markup = re.findall(r'<form [^>]*action="' + action + r'"[^>]*>(.*?)</form>', page.html, re.S)
    for node, fields, form in zip(nodes, forms, markup, strict=True):
        check("gather fields", [f["name"] for f in fields], ["player", "rev", "terms", "node", "turns"])
        check("hidden node", fields[3].get("type"), "hidden")
        check("turn limit", [fields[4].get(k) for k in ("type", "min", "max", "value")],
              ["number", "30", "95040", "30"])
        check("enabled gather", re.search(r"\b(disabled|readonly|formaction|formmethod|form=)", form), None)
        once(form, f'<button aria-label="Gather {NODES[node][0]}">Gather</button>')


def verify(response, name, mode, v):
    x = base_fields(v.raw)
    base = "/c/" + name
    page = named.scoped(response, name, x[0])
    html = page.html
    check("complete page", html.endswith("</body></html>"), True)
    check("revision", re.findall(r"<span>Save (\d+)</span>", html), [str(x[0])])
    once(html, f"Turns · Free</small><strong>{min(x[1], 64800):,} <span>/ 64,800</span>")
    notices = []
    if mode == "unlock":
        notices.append(f'Achievement unlocked · <a href="{base}{PAGE}">Prospector</a>')
    if v.receipt:
        notices.append(v.receipt)
    check("notice count", html.count('role="status"'), len(notices))
    check("receipts", re.findall(r'<div [^>]*role="status"[^>]*>(.*?)</div>', html, re.S), notices)
    if v.form or mode == "home":
        forest(page, base, x)
    else:
        achievements(page, base, v.actions, v.path.endswith(DETAIL))


def group(binary, assets, number, root, cycles, result):
    visits, responses = sha256(), sha256()
    samples, pages = [], {}
    with fixture(root) as save:
        expected = {save: root}
        for name, plan in cycles.items():
            target = named.sibling(save, name)
            expected[target] = plan["overview"].raw
            target.write_bytes(expected[target])
        previous = {p: p.stat() for p in expected}

        def observe(response, mode, v, changed=None):
            record(visits, mode, v.path, v.form, v.raw)
            responses.update(response[1])
            check("campaign files", set(entries(save)), set(expected))
            if changed:
                expected[changed] = v.raw
            for path, raw in expected.items():
                if path == changed:
                    current = path.stat()
                    check("save replaced", current.st_ino != previous[path].st_ino, True)
                    previous[path] = current
                else:
                    unchanged(path, previous[path])
                compare_bytes(path.read_bytes(), raw)

        first, plan = next(iter(cycles.items()))
        start = plan["overview"]
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            cold = request(port, start.path)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            observe(cold, "cold", start)
            verify(cold, first, "overview", start)
            total = opened
            for i, (name, plan) in enumerate(cycles.items(), 1):
                row = dict(cycle=i)
                for mode, v in plan.items():
                    response, duration = timed(port, v.path, v.form)
                    check("positive request time", duration > 0, True)
                    row[mode] = duration
                    total += duration
                    observe(response, mode, v, named.sibling(save, name) if v.form else None)
                    verify(response, name, mode, v)
                    if i == 1 and mode == "overview":
                        check("cold replay", response == cold, True)
                    if mode == "tiers":
                        last_tiers = response
                    normalized = response[1].replace(name.encode(), b"PLAYER")
                    check(mode + " response", normalized == pages.setdefault(mode, normalized), True)
                if i > WARMUPS:
                    samples.append(row)
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")

        final, unlock = plan["tiers"], plan["unlock"]
        with instance(binary, assets, save.parent, NOW) as (port, _):
            replay = request(port, final.path)
            check("restart replay", replay == last_tiers, True)
            observe(replay, "restart", final)
            stale = request(port, unlock.path, unlock.form)
            error(stale, 409, "STALE_FORM")
            check("complete refusal", stale[1].endswith(b"</body></html>"), True)
            links = named.Page(stale[1].decode()).links
            prefix = f"/c/{name}/"
            check("refusal scope", prefix in links and all(
                link == "/characters" or link.startswith(prefix) for link in links), True)
            observe(stale, "stale", Visit(unlock.path, unlock.form, final.raw, final.actions))
        check("request history", visits.hexdigest(), result["visits_sha256"])
        return dict(process=number, ready_ns=ready, first_badges_ns=opened, elapsed_ns=elapsed,
                    peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS+1)]
    check("response histories", len({g["responses_sha256"] for g in groups}), 1)
    check("executable", checked_binary(binary), digest)
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: badges_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
