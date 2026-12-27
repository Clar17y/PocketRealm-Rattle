"""Time a first earned Wanderer claim in private, fixed-clock Linux games.

Build all expectations offline, before starting HTTP. Each measured process
has twenty fresh named saves. Cold load, four warmups and restart checks are
outside the request samples. The two free trips leave the combat stream alone.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns
from urllib.parse import urlencode

from arrival_restart import ROOT, Page, scoped, sibling
from compare import check, entries, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, word
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
import quest_restart as quests
from smith_bench import offer


MODES = dict(board="Unopened board", open="Open board", route="World map",
             out="Return to Millbrook", progress="One trip", back="Travel to Forest Edge",
             ready="Completed daily", claim="Claim Wanderer", reload="Reload balance")
FIRST = "first_quests_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First quest board response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}

# 49b2bb4 gameConstants.ts, level 1, two known zones, no prefix, arena or casino.
# Kind -> title, target, inclusive reward bounds. Only kinds 2, 3, 4 share
# a category in the eligible daily pool.
TERMS = {
    0: ("Slay Monsters", 15, 3, 5), 2: ("Explore the Wilds", 200, 3, 5),
    3: ("Treasure Seeker", 2, 4, 6), 4: ("Wanderer", 2, 3, 4),
    5: ("Resource Run", 15, 3, 5), 6: ("Busy Hands", 8, 3, 5),
    11: ("Weekly Bounty", 75, 15, 20), 12: ("Stockpile", 75, 15, 20),
    13: ("Cartographer", 1000, 15, 20), 14: ("Quality Crafter", 2, 15, 20),
}


def opening(name):
    seed = 0x51554553
    for byte in name.encode("ascii"):
        seed = word(seed ^ byte)

    def draw(size):
        nonlocal seed
        seed = word(seed)
        return seed * size >> 32

    # dateHelpers.ts: Fisher-Yates, two different categories, then first unused.
    pool = [0, 2, 3, 4, 5, 6]
    for i in range(len(pool)-1, 0, -1):
        j = draw(i+1)
        pool[i], pool[j] = pool[j], pool[i]
    first = pool.pop(0)
    exploration = (2, 3, 4)
    second = next(k for k in pool if first not in exploration or k not in exploration)
    pool.remove(second)
    rows = []

    def assign(kind):
        _, target, low, high = TERMS[kind]
        rows.append(dict(id=len(rows)+1, kind=kind, level=1, target=target, progress=0,
                         reward=low+draw(high-low+1), prefix=0, assigned=NOW, completed=0, claimed=0))

    for kind in (first, second, pool[0]):
        assign(kind)
    assign(11 + draw(4))
    return dict(next=5, seed=seed, tokens=0, past=0, started=NOW, updated=NOW,
                day=1699920000000, week=1699833600000, rerolled=0, bonus=0, bonus_at=0, rows=rows)


def starters():
    plans = {}
    for number in range(1, 100):
        name = f"Rowan_{number:02d}"
        board = opening(name)
        travel = next((r for r in board["rows"] if r["kind"] == 4), None)
        if travel is None:
            continue
        events = []
        for op, target, trips in (("open", None, 0), ("travel", 0, 1), ("travel", 1, 2),
                                  ("claim", travel["id"], 2)):
            paid = op == "claim"
            row = dict(travel, progress=trips, completed=NOW if trips == 2 else 0, claimed=NOW if paid else 0)
            rows = [row if r is travel else r for r in board["rows"]]
            current = dict(board, rows=rows, tokens=travel["reward"] if paid else 0)
            events.append(dict(op=op, id=target, at=NOW, board=current, prefixed=0, actions=1+paid, refused=[]))
        plans[name] = dict(name=name, level=1, events=events)
        if len(plans) == CYCLES:
            break
    check("eligible starters", len(plans), CYCLES)
    return quests.project(plans, {})


@dataclass(frozen=True)
class Visit:
    mode: str
    path: str
    form: dict | None
    rev: int
    raw: bytes
    board: dict | None


def visits(name, steps):
    base = quests.scope(name)
    yield Visit("board", base+"/quests", None, 1, steps[0].initial, None)
    for post, read, step in zip(("open", "out", "back", "claim"),
                                ("route", "progress", "ready", "reload"), steps, strict=True):
        state = step.rev+1, step.raw, step.event["board"]
        yield Visit(post, *step.post, *state)
        yield Visit(read, base+("/map" if read == "route" else "/quests"), None, *state)


def refusals(cycles):
    name, cycle = next(reversed(cycles.items()))
    for v in cycle:
        if v.mode in ("open", "claim"):
            yield v.path, v.form, 409, "STALE_FORM"
    claim = cycle[-2]
    current = dict(claim.form, rev=claim.rev)
    yield claim.path, current, 400, "QUEST_NOT_CLAIMABLE"
    yield claim.path, dict(current, quest=5), 400, "QUEST_NOT_CLAIMABLE"
    # A bonus form with a different board identity must fail even at the current revision.
    yield *quests.submission(name, claim.rev, "bonus", 5), 400, "QUEST_NOT_ACTIVE"
    yield claim.path, dict(current, player=next(iter(cycles))), 400, "WRONG_CHARACTER"


def record(digest, mode, path, form, raw):
    digest.update(f"{mode} {path} {urlencode(form or ())}\n".encode())
    digest.update(raw)


def schedule():
    saves, requests = sha256(ROOT), sha256()
    cycles = {}
    tokens = 0
    for name, steps in starters().items():
        cycle = cycles[name] = list(visits(name, steps))
        check("request order", [v.mode for v in cycle], list(MODES))
        if len(cycles) == 1:
            record(requests, "cold", cycle[0].path, None, cycle[0].raw)
        saves.update(cycle[0].raw)
        for v in cycle:
            record(requests, v.mode, v.path, v.form, v.raw)
            if v.form:
                check("bounded save", len(v.raw) <= LIMIT, True)
                saves.update(v.raw)
        tokens += cycle[-1].board["tokens"]
    final = next(reversed(cycles.values()))[-1].raw
    for path, form, _, reason in refusals(cycles):
        record(requests, reason, path, form, final)
    for cycle in cycles.values():
        record(requests, "restart", cycle[-1].path, None, cycle[-1].raw)
    counts = dict(characters=CYCLES, openings=CYCLES, trips=2*CYCLES, claims=CYCLES,
                  tokens=tokens, spent=0, stale=2, refused=4, restarts=1, reopened=CYCLES)
    return ROOT, cycles, dict(clock=NOW, counts=counts, final_rev=5, final_turns=86400, final_seed=12345,
                              save_sha256=sha256(final).hexdigest(), saves_sha256=saves.hexdigest(),
                              visits_sha256=requests.hexdigest())


def verify(response, name, v):
    base, board = quests.scope(name), v.board
    receipt = ""
    if v.mode in ("route", "out", "back"):
        page = scoped(response, name, v.rev)
        html = page.html
        check("revision", re.findall(r"<span>Save (\d+)</span>", html), [str(v.rev)])
        location = "Millbrook" if v.mode == "out" else "Forest Edge"
        heading = "World map" if v.mode == "route" else location
        check("destination", html.count(f"<h1>{heading}</h1>"), 1)
        check("board link", base+"/quests" in page.links, True)
        destination = "1" if v.mode == "out" else "0"
        offer(page, base+"/play/travel", (("player", name), ("rev", str(v.rev)), ("destination", destination)))
        if v.form:
            receipt = f"Arrived at {location} · Free travel"
    else:
        html = quests.inspect_board(response, name, v.rev, board)
        tokens = board["tokens"] if board else 0
        check("balance", re.findall(r"Quest tokens · ([\d,]+) available</b>", html), [str(tokens)])
        check("earned", html.count(f"{tokens} earned · 0 spent in total"), 1)
        check("enabled forms", re.search(r"<(?:input|button)\b[^>]*\bdisabled\b", html), None)
        if board:
            rows = board["rows"]
            cards = re.findall(r"<article\b[^>]*>(.*?)</article>", html, re.S)
            check("assignment count", len(cards), 4)
            for card, row in zip(cards, rows):
                status = "Collected" if row["claimed"] else "Completed" if row["completed"] else "Active"
                title = TERMS[row["kind"]][0]
                for part in (f'id="quest-{row["id"]}">{title}</h3>', f'<b>{row["reward"]} tokens</b>',
                             f"<strong>{status}</strong>", f'<span>{row["progress"]} / {row["target"]:,}</span>'):
                    check("assignment "+part, card.count(part), 1)
                check("assignment control", re.findall(r'name="quest" value="(\d+)"', card),
                      [] if row["claimed"] else [str(row["id"])])
                if row["kind"] == 4 and not row["completed"]:
                    check("route link", f'href="{base}/map"' in card, True)
            check("daily count", re.findall(r"(\d+) / 3 daily rewards collected", html), [str(int(bool(tokens)))])
        if v.mode == "open":
            receipt = "Quest board opened"
        elif v.mode == "claim":
            receipt = f"Quest reward collected · +{tokens} tokens"
    check("complete page", html.endswith("</body></html>"), True)
    check("turn bank", html.count("Turns · Free</small><strong>64,800 <span>/ 64,800</span>"), 1)
    check("receipt count", html.count('role="status"'), int(bool(receipt)))
    if receipt:
        notice = f'<div class="notice" role="status">Saved · {receipt}</div>'
        check("receipt", html.count(notice), 1)
        html = html.replace(notice, "")
    return html


def group(binary, assets, number, root, cycles, result):
    samples, paid, shared = [], {}, {}
    requests, responses = sha256(), sha256()
    with fixture(root) as save:
        expected = {save: root}
        for name, cycle in cycles.items():
            target = sibling(save, name)
            target.write_bytes(cycle[0].raw)
            expected[target] = cycle[0].raw
        previous = {p: p.stat() for p in expected}

        def files(changed=None):
            check("campaign files", set(entries(save)), set(expected))
            for path, raw in expected.items():
                if path != changed:
                    unchanged(path, previous[path])
                else:
                    current = path.stat()
                    check("save replaced", current.st_ino != previous[path].st_ino, True)
                    previous[path] = current
                compare_bytes(path.read_bytes(), raw)

        def observe(mode, path, form, raw, response):
            record(requests, mode, path, form, raw)
            responses.update(response[1])

        first, start = next(iter(cycles.items()))
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            cold = request(port, start[0].path)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            files()
            observe("cold", start[0].path, None, start[0].raw, cold)
            verify(cold, first, start[0])
            total = opened
            for i, (name, cycle) in enumerate(cycles.items(), 1):
                target = sibling(save, name)
                row = dict(cycle=i)
                for v in cycle:
                    if i <= WARMUPS:
                        response = request(port, v.path, v.form)
                    else:
                        response, duration = timed(port, v.path, v.form)
                        check("positive request time", duration > 0, True)
                        row[v.mode] = duration
                        total += duration
                    expected[target] = v.raw
                    files(target if v.form else None)
                    observe(v.mode, v.path, v.form, v.raw, response)
                    html = verify(response, name, v)
                    if v.mode in ("board", "route", "out", "back"):
                        normalized = html.replace(name, "PLAYER")
                        check(v.mode + " response", normalized == shared.setdefault(v.mode, normalized), True)
                    if i == 1 and v.mode == "board":
                        check("cold replay", response == cold, True)
                    if v.mode == "claim":
                        paid[name] = html
                    if v.mode == "reload":
                        check("claim replay", html == paid[name], True)
                if i > WARMUPS:
                    samples.append(row)
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")

        last, final = next(reversed(cycles.items()))
        with instance(binary, assets, save.parent, NOW) as (port, _):
            files()
            for path, form, code, reason in refusals(cycles):
                response = request(port, path, form)
                error(response, code, reason)
                check("complete refusal", response[1].endswith(b"</body></html>"), True)
                links = Page(response[1].decode()).links
                prefix = quests.scope(last)+"/"
                check("refusal scope", prefix in links and all(
                    link == "/characters" or link.startswith(prefix) for link in links), True)
                files()
                observe(reason, path, form, final[-1].raw, response)
            for name, cycle in cycles.items():
                v = cycle[-1]
                response = request(port, v.path)
                check("restart replay", verify(response, name, v) == paid[name], True)
                files()
                observe("restart", v.path, None, v.raw, response)
        check("visit history", requests.hexdigest(), result["visits_sha256"])
        return dict(process=number, ready_ns=ready, first_quests_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: quests_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
