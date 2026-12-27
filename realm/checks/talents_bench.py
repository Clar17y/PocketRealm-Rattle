"""Time a tree, purchase, ownership replay and paid reset per named adventurer."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

from arrival_compare import encode
from arrival_restart import BUCKLER, CREATE, ROOT, SITE, Page, initial, scoped, sibling, unguided, untouched
from build_compare import NAMES
from compare import check, instance, request
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from lifecycle import HERO, NOW, error, fixture, ok, preserved
from talents_restart import (BUY, RESET, STARTERS, TREES, balance, book, controls, learned,
                             refunded, revised, starters_for_tree)
from work_bench import skill, town


@dataclass(frozen=True)
class Cycle:
    name: str
    node: int
    created: bytes
    purchased: bytes
    reset: bytes


def creation(name):
    """Use the arrival encoder and independently check its full fixed-clock layout."""
    state = town(dict(HERO, turns=86_400, hp=100, stamina=100, mana=50), 1)
    state.update(name=name, tutorial=0, stats=dict.fromkeys(NAMES, 0), attributes=5,
                 zone=1, discovered_at=NOW, site=SITE, rack=[BUCKLER], melee=skill(),
                 practice=[0, 0, NOW, 0]*2, extra=[0]*5, last=[0]*12,
                 records=[dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0]*11)
                          for _ in range(11)])
    for node in state["nodes"][:2]:
        node["remaining"] = 6
    raw = encode(state)
    initial(raw, name)
    return raw


def schedule():
    choices = [starters_for_tree(tree) for tree in range(len(TREES))]
    cycles = []
    saves = sha256(ROOT)
    for i in range(CYCLES):
        visit, tree = divmod(i, len(TREES))
        node = choices[tree][visit % len(choices[tree])]
        name = f"Talent_{i+1:02d}"
        created = creation(name)
        purchased = book(node) + revised(created, 2)
        # The stored grant survives purchase. Only the reset applies the free cap.
        reset = revised(created, 3, 64_800 - 50_000)
        cycles.append(Cycle(name, node, created, purchased, reset))
        for raw in (created, purchased, reset):
            saves.update(raw)
    actions = sum(not STARTERS[c.node][1] for c in cycles)
    counts = dict(characters=CYCLES, trees=CYCLES, purchases=CYCLES, actions=actions,
                  passives=CYCLES-actions, replays=CYCLES, resets=CYCLES, spent=50_000*CYCLES)
    return ROOT, cycles, dict(counts=counts, final_rev=3, final_turns=14_800,
                              save_sha256=sha256(cycles[-1].reset).hexdigest(),
                              saves_sha256=saves.hexdigest())


def verify_page(response, plan, rev):
    page = Page(unguided(scoped(response, plan.name, rev).html))
    check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
    turns = "14,800" if rev == 3 else "64,800"
    check("turn bank", page.html.count(f"<strong>{turns} <span>/ 64,800</span>"), 1)
    check("talents", page.html.count("<h1>Talents</h1>"), 1)
    for action, fields in page.forms:
        check("talent action", action in (f"/c/{plan.name}{BUY}", f"/c/{plan.name}{RESET}"), True)
        check("hidden controls", all(a.get("type") == "hidden" and "value" in a and "disabled" not in a
                                     for a in fields), True)
    return page


def offer(page, plan):
    tree = plan.node // 18
    prefix = "/c/" + plan.name
    balance(page, 5, 0)
    check("current tree", f'href="{prefix}{TREES[tree]}" aria-current="page"' in page.html, True)
    check("empty reset", controls(page, prefix + RESET), [])
    check("unexpected receipt", 'role="status"' in page.html, False)
    nodes = starters_for_tree(tree)
    forms = controls(page, prefix + BUY)
    check("purchase forms", forms, [[("player", plan.name), ("rev", "1"), ("terms", "0-0-0"), ("node", str(n))]
                                    for n in nodes])
    check("available", re.findall(r'id="talent-(\d+)" data-state="Available"', page.html), list(map(str, nodes)))
    check("learn button", page.html.count(f"<button>Learn {STARTERS[plan.node][0]}</button>"), 1)
    return forms[nodes.index(plan.node)]


def cycle(port, save, plan, responses):
    prefix = "/c/" + plan.name
    path = prefix + TREES[plan.node // 18]
    target = sibling(save, plan.name)
    times = {}

    def sample(mode, url, form=None):
        response, duration = timed(port, url, form)
        check("positive request time", duration > 0, True)
        times[mode] = duration
        responses.update(response[1])
        return response

    created = request(port, CREATE, dict(name=plan.name))
    home = scoped(created, plan.name, 1)
    check("arrival", "<h1>Forest Edge</h1>" in home.html, True)
    compare_bytes(target.read_bytes(), plan.created)
    responses.update(created[1])
    with preserved(target):
        buy = offer(verify_page(sample("tree", path), plan, 1), plan)

    purchase = verify_page(sample("purchase", prefix + BUY, buy), plan, 2)
    compare_bytes(target.read_bytes(), plan.purchased)
    learned(purchase, plan.node, prefix)
    name = STARTERS[plan.node][0]
    notice = (f'<div class="notice" role="status">Saved · Learned {name} · '
              'Spent 5 points · No turns spent</div>')
    check("purchase receipt", purchase.html.count(notice), 1)
    with preserved(target):
        replay = verify_page(sample("replay", path), plan, 2)
        check("ownership replay", replay.html == purchase.html.replace(notice, ""), True)
        forms = controls(replay, prefix + RESET)
        check("reset form", forms, [[("player", plan.name), ("rev", "2"), ("terms", "0-0-0")]])
        check("reset cost", "<button>Confirm reset · 50,000 turns</button>" in replay.html, True)

    reset = verify_page(sample("reset", prefix + RESET, forms[0]), plan, 3)
    compare_bytes(target.read_bytes(), plan.reset)
    refunded(reset, prefix=prefix)
    check("cleared allocations", 'data-state="Learned"' in reset.html, False)
    return times, buy, forms[0]


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save, preserved(save):
        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, "/talents")
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            page = Page(ok(first))
            balance(page, 5, 0)
            check("root choices", page.values(BUY, "node"), ["0", "1", "2", "3"])
            check("empty directory", list(save.parent.glob("character-*.save")), [])
            responses = sha256(first[1])
            total = opened
            for i, plan in enumerate(cycles, 1):
                with untouched(save, plan.name):
                    times, buy, reset = cycle(port, save, plan, responses)
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Both forms predate the reset. A fresh purchase would now succeed.
            with untouched(save):
                for path, form in ((BUY, buy), (RESET, reset)):
                    error(request(port, f"/c/{plan.name}{path}", form), 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_talents_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: talents_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
