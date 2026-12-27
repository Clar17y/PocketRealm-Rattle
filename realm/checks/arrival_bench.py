"""Time named creation and a five-point spend in private fixed-clock Linux games."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from stat import S_ISREG
import sys
from time import perf_counter_ns

from arrival_restart import unguided
from attribute_bench import CHARACTER, NAMES, PLAY
from compare import check, encode, instance, request
from hunt_bench import timed
from hunt_compare import compare_bytes, encode as hunt_save
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from kessa_compare import prefix
from lifecycle import HERO, NOW, error, fixture, ok
from outfit_restart import rack, tracked
from styles_restart import practice
from work_bench import skill, town


DIRECTORY = "/characters"
CREATE = "/play/create"
MODES = ("create", "character", "allocate", "replay")


@dataclass(frozen=True)
class Cycle:
    name: str
    attribute: int
    created: bytes
    allocated: bytes

    @property
    def form(self):
        return dict(player=self.name, rev=1, attribute=self.attribute, points=5)


def schedule():
    """Project the root PR2 and both revisions of every PR14 before startup."""
    root = encode(1, HERO, epoch=NOW)
    saves = sha256(root)
    state = town(dict(HERO, turns=86_400, hp=100, stamina=100, mana=50), 1)
    state.update(zone=1, discovered_at=NOW, attributes=5, melee=skill(), extra=[0]*5, last=[0]*12,
                 records=[dict(hp=0, maximum=0, damaged_at=0, mask=0, kills=[0]*11) for _ in range(11)])
    for node in state["nodes"][:2]:
        node["remaining"] = 6
    loadout = practice() + rack(2, [(tracked(1, 136), 4000, 40, 1)])
    # Empty legacy gear and extra nodes, one small Field Mouse site, no report.
    journal = [0, 0, 4, *([0]*20), 0, 1, 3, NOW, 0, 0, 1, 1, 0, 0, 1, 0]

    def forest(rev, balance):
        tag, fields = hunt_save(dict(state, rev=rev, attributes=balance)).split(b" ", 1)
        check("hunt layout", tag, b"PR4")
        return b"PR5 " + fields.removesuffix(b"\n") + b" " + " ".join(map(str, journal)).encode("ascii") + b"\n"

    first, spent = forest(1, 5), forest(2, 0)
    cycles = []
    for i in range(CYCLES):
        name = f"Rowan_{i+1:02}"
        attribute = 1 + i % 5
        stats = [0]*6
        stats[attribute] = 5
        head = f"PR14 {name} {NOW} 0 ".encode("ascii") + loadout
        created = head + first
        allocated = head + prefix("PR11", [*stats, 0]) + spent
        for raw in (created, allocated):
            check("save within input limit", len(raw) <= LIMIT, True)
            saves.update(raw)
        cycles.append(Cycle(name, attribute, created, allocated))
    counts = dict(creations=CYCLES, allocations=CYCLES, reads=2*CYCLES, spent=5*CYCLES)
    result = dict(counts=counts, final_characters=CYCLES, final_rev=2, final_turns=state["turns"],
                  final_attributes=0, final_stats=stats, save_sha256=sha256(allocated).hexdigest(),
                  saves_sha256=saves.hexdigest())
    return root, cycles, result


def verify_directory(response, names):
    page = ok(response)
    for phrase in ('<h1>Characters</h1>', '<form method="post" action="/play/create">',
                   'name="name" required', 'Existing adventurer</a>'):
        check(phrase, page.count(phrase), 1)
    check("directory links", re.findall(r'href="/c/([^"]*)"', page), [n + "/" for n in names])
    check("directory names", re.findall(r'src="/wayfinder_buckler\.webp">([^<]*)</a>', page), names)
    check("creation fields", re.findall(r'<input [^>]*name="([^"]+)"', page), ["name", "tracking"])
    check("default tracking", page.count('<input type="checkbox" name="tracking" value="1" checked>'), 1)


def verify_page(response, plan, mode):
    """Return the exact page for a refresh, removing just the spend receipt."""
    page = unguided(ok(response))
    path = "/c/" + plan.name
    paid = mode == "allocate"
    if paid:
        receipt = (f'<div class="notice" role="status">Saved · +5 {NAMES[plan.attribute]} · '
                   'New total 5 · 0 unspent</div>')
        check("allocation receipt", page.count(receipt), 1)
        page = page.replace(receipt, "")
    check("unexpected receipt", 'role="status"' in page, False)
    check("player", re.findall(r'Playing as <a href="([^"]+)">([^<]+)</a>', page), [(path + CHARACTER, plan.name)])
    check("revision", re.findall(r'<span>Save (\d+)</span>', page), ["2" if paid else "1"])
    check("pools", re.findall(r"<b>(\d+) <span>/ (\d+)</span></b>", page),
          [("100", "104"), ("100", "103"), ("50", "53")])
    for phrase in ("Turns · Free</small><strong>64,800 <span>/ 64,800</span>",
                   f'href="{path}/equipment#gear-1000000676">Wayfinder Buckler</a><br>Equipped'):
        check(phrase, page.count(phrase), 1)
    if mode == "create":
        check("home", page.count("<h1>Forest Edge</h1>"), 1)
        check("starting balance", page.count(f'href="{path}/character">Character · Level 1 · 5 unspent'), 1)
        return page

    balance = 0 if paid else 5
    for phrase in ("<h1>Character</h1>", "<b>100 / 104 HP</b> · 100 base + 0 from Vitality + 4 from gear",
                   f"<b>0 character XP · {balance} attribute points unspent</b>"):
        check(phrase, page.count(phrase), 1)
    check("attribute totals", re.findall(r"<h3>([^<]+)</h3><strong>(\d+)</strong>", page),
          [(name, "5" if paid and i == plan.attribute else "0") for i, name in enumerate(NAMES)])
    choices = () if paid else NAMES
    check("allocation actions", re.findall(r'action="([^"]*/play/allocate)"', page), [path + PLAY]*len(choices))
    check("allocation fields", re.findall(r'<(?:input|select) [^>]*name="([^"]+)"', page),
          ["player", "rev", "terms", "attribute", "points"]*len(choices))
    controls = re.findall(
        r'<form method="post" action="[^"]*/play/allocate">\s*<input type="hidden" name="player" value="(\w+)">'
        r'<input type="hidden" name="rev" value="(\d+)"><input type="hidden" name="terms" value="0-0-0"><input type="hidden" name="attribute" value="(\d+)">\s*'
        r'<label>Points to spend on (\w+)<select name="points" required>', page)
    check("allocation controls", controls, [(plan.name, "1", str(i), name) for i, name in enumerate(choices)])
    check("spend options", re.findall(r'<option value="(\d+)">([^<]+)</option>', page),
          [(str(n), f"{n} point{'s' if n > 1 else ''} → {n} {name}") for name in choices for n in range(1, 6)])
    return page


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save:
        expected = {save: root}
        previous = {save: save.stat()}

        def verify_files(changed=None, raw=None):
            """Only a successful POST may replace its own file, even with identical bytes."""
            if changed is not None:
                expected[changed] = raw
            check("campaign files", set(save.parent.glob("*.save")), set(expected))
            check("abandoned writes", list(save.parent.glob(".*.save.tmp.*")), [])
            for path, data in expected.items():
                current = path.lstat()
                check("private regular save", S_ISREG(current.st_mode) and current.st_nlink == 1, True)
                if path != changed:
                    old = previous[path]
                    check(f"request rewrote {path.name}", (current.st_ino, current.st_mtime_ns),
                          (old.st_ino, old.st_mtime_ns))
                previous[path] = current
                compare_bytes(path.read_bytes(), data)

        before = perf_counter_ns()
        with instance(binary, assets, save.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, DIRECTORY)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            verify_directory(first, [])
            verify_files()
            responses = sha256(first[1])
            total = opened
            for i, plan in enumerate(cycles, 1):
                target = save.with_name(f"character-{plan.name}.save")
                path = "/c/" + plan.name
                row = dict(cycle=i)
                created, row["create"] = timed(port, CREATE, dict(name=plan.name))
                verify_page(created, plan, "create")
                verify_files(target, plan.created)
                sheet, row["character"] = timed(port, path + CHARACTER)
                verify_page(sheet, plan, "character")
                verify_files()
                paid, row["allocate"] = timed(port, path + PLAY, plan.form)
                refresh = verify_page(paid, plan, "allocate")
                verify_files(target, plan.allocated)
                replay, row["replay"] = timed(port, path + CHARACTER)
                check("character replay", unguided(ok(replay)) == refresh, True)
                verify_files()
                for mode, response in zip(MODES, (created, sheet, paid, replay)):
                    check("positive request time", row[mode] > 0, True)
                    total += row[mode]
                    responses.update(response[1])
                if i > WARMUPS:
                    samples.append(row)
            duration = perf_counter_ns() - before
            check("elapsed time", duration > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Terminal probes are outside the timed sequence and its response digest.
            error(request(port, CREATE, dict(name=plan.name)), 409, "NAME_TAKEN")
            verify_files()
            error(request(port, path + PLAY, plan.form), 409, "STALE_FORM")
            verify_files()
            verify_directory(request(port, DIRECTORY), [c.name for c in cycles])
            verify_files()
            return dict(process=number, ready_ns=ready, first_characters_ns=opened, elapsed_ns=duration,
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
        sys.exit("usage: arrival_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
