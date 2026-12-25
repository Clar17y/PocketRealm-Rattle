"""Time an earned point reward and a 108-point spend in private Linux games.

Each veteran starts with the earlier one-point payment. Only the next claim
funds the full allocation. Projection and recording checks run without Node.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

import arrival_restart as named
from build_compare import NAMES
from compare import check, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from journey_compare import LIMIT
from lifecycle import NOW, error, fixture
from quests_bench import record
import reward_restart as rewards
from smith_bench import once


MODES = dict(achievements="Open achievements", claim="Claim three points",
             character="Review attribute balance", allocate="Allocate 108 Strength",
             reload="Reload character")
FIRST = "first_achievements_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First achievements response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
AT = NOW + 2
REV = 20003
SHEET = "/character"
STATS = (0, 108, 0, 0, 0, 0)


def checkpoints():
    # Frozen reward-plans.mjs named profile at 49b2bb4. Keep only inputs
    # consumed by veteran and the independent payment ledger check.
    owned = [31, 32, 33]
    data = dict(rewards={32: [1, 0, 0], 33: [3, 0, 0]}, views=dict(
        optin=dict(fresh=[], owned=[], balance=103),
        level=dict(fresh=owned, owned=owned, balance=104),
        veteran=dict(fresh=[], owned=owned, balance=105, claim=32),
        legend=dict(fresh=[], owned=owned, balance=108, claim=33),
        strength=dict(fresh=[], owned=owned, balance=0, spend=[1, 108], stats=list(STATS))))
    game = rewards.veteran(data)
    claim, spend = game.steps[-2:]
    check("reward actions", (claim.path, spend.path), (rewards.CLAIM, rewards.ALLOC))
    check("payment history", game.payments, [(32, REV, NOW+1), (33, REV+1, AT)])
    # Both POSTs share the process clock. Reissue the final PR24 timestamp
    # at the claim tick, preserving both PR25 payments and the allocated body.
    game.record(game.state.view, AT, 180, 6, ())
    states = (claim.before, claim.after, game.state)
    for i, (state, balance) in enumerate(zip(states, (105, 108, 0), strict=True)):
        rewards.accounting(state.raw, data["rewards"])
        x = rewards.fields(state.raw)
        check("veteran state", (state.rev, x[1], x[20], x[22], x[23]),
              (REV+i, 64620, 483019191, 1000000, balance))
    return tuple(state.raw for state in states)


@dataclass(frozen=True)
class Cycle:
    name: str
    start: bytes
    paid: bytes
    final: bytes

    @property
    def base(self):
        return "/c/" + self.name

    def claim(self, rev=REV):
        return rewards.form(self.name, rev, rewards.CLAIM, achievement=33)

    def allocate(self, rev=REV+1):
        return rewards.form(self.name, rev, rewards.ALLOC, attribute=1, points=108)

    def visits(self):
        return (
            ("achievements", self.base + rewards.PAGE, None, self.start),
            ("claim", *self.claim(), self.paid),
            ("character", self.base + SHEET, None, self.paid),
            ("allocate", *self.allocate(), self.final),
            ("reload", self.base + SHEET, None, self.final),
        )

    def retries(self):
        return (("stale", *self.claim(), 409, "STALE_FORM"),
                ("stale", *self.allocate(), 409, "STALE_FORM"),
                ("duplicate", *self.claim(REV+2), 400, "ALREADY_CLAIMED"))


def schedule():
    saves = checkpoints()
    history, visits = sha256(named.ROOT), sha256()
    cycles = []
    for i in range(1, CYCLES+1):
        name = f"Hero_{i:02d}"
        plan = Cycle(name, *(raw.replace(named.FIRST.encode(), name.encode(), 1) for raw in saves))
        cycles.append(plan)
        for raw in (plan.start, plan.paid, plan.final):
            check("named save", raw.count(f"PR14 {name} ".encode()), 1)
            check("save size", len(raw) <= LIMIT, True)
            history.update(raw)
        check("request order", [r[0] for r in plan.visits()], list(MODES))
        if i == 1:
            record(visits, "cold", plan.base + rewards.PAGE, None, plan.start)
            record(visits, "unfunded", *plan.allocate(REV), plan.start)
        for visit in plan.visits():
            record(visits, *visit)
        if i == CYCLES:
            record(visits, "restart", plan.base + SHEET, None, plan.final)
            for mode, path, form, _, _ in plan.retries():
                record(visits, mode, path, form, plan.final)
    counts = dict(characters=CYCLES, claims=CYCLES, points_claimed=3*CYCLES,
                  allocations=CYCLES, points_spent=108*CYCLES, unfunded=1,
                  restarts=1, stale=2, duplicate=1)
    return named.ROOT, cycles, dict(counts=counts, clock=AT, final_rev=REV+2,
                                    final_turns=64620, final_seed=483019191, final_earned=4,
                                    final_attributes=0, final_stats=list(STATS),
                                    save_sha256=sha256(cycles[-1].final).hexdigest(),
                                    saves_sha256=history.hexdigest(), visits_sha256=visits.hexdigest())


def verify(response, plan, mode):
    spent = mode in ("allocate", "reload")
    rev = REV+2 if spent else REV if mode == "achievements" else REV+1
    page = named.scoped(response, plan.name, rev)
    html = page.html
    check("complete page", html.endswith("</body></html>"), True)
    check("revision", re.findall(r"<span>Save (\d+)</span>", html), [str(rev)])
    once(html, "Turns · Free</small><strong>64,620 <span>/ 64,800</span>")
    receipt = ""
    if mode in ("achievements", "claim"):
        pending = mode == "achievements"
        once(html, "<h1>Achievements</h1>", "<b>3 / 155 unlocked</b>",
             f"<span>{int(pending)} unclaimed</span>")
        check("claims", page.values(plan.base + rewards.CLAIM, "achievement"), ["33"] if pending else [])
        if pending:
            rewards.button(page, plan.claim())
        else:
            rewards.receipt(html, 3)
            receipt = (f'Reward claimed · +3 attribute points · '
                       f'<a href="{plan.base}{SHEET}">Spend points</a>')
    else:
        once(html, "<h1>Character</h1>", "<small>Adventurer · Level 100</small>",
             f"<b>1,000,000 character XP · {0 if spent else 108} attribute points unspent</b>")
        stats = STATS if spent else (0,)*6
        check("attribute totals", re.findall(r"<h3>(\w+)</h3><strong>(\d+)</strong>", html),
              [(key.title(), str(value)) for key, value in zip(NAMES, stats)])
        check("allocation forms", page.values(plan.base + rewards.ALLOC, "attribute"),
              [] if spent else list("012345"))
        if not spent:
            rewards.button(page, plan.allocate())
        if mode == "allocate":
            receipt = "+108 Strength · New total 108 · 0 unspent"
    check("receipt count", html.count('role="status"'), int(bool(receipt)))
    if receipt:
        notice = f'<div class="notice" role="status">Saved · {receipt}</div>'
        once(html, notice)
        return html.replace(notice, "")
    return html


def group(binary, assets, number, root, cycles, result):
    samples = []
    with fixture(root) as save:
        expected = {save: root}
        for plan in cycles:
            target = named.sibling(save, plan.name)
            target.write_bytes(plan.start)
            expected[target] = plan.start
        previous = {path: path.stat() for path in expected}
        visits, responses = sha256(), sha256()

        def observe(response, mode, path, form, raw, changed=None):
            record(visits, mode, path, form, raw)
            responses.update(response[1])
            check("campaign files", set(save.parent.glob("*.save")), set(expected))
            if changed:
                expected[changed] = raw
            for file, checkpoint in expected.items():
                if file == changed:
                    current = file.stat()
                    check("save replaced", current.st_ino != previous[file].st_ino, True)
                    previous[file] = current
                else:
                    unchanged(file, previous[file])
                compare_bytes(file.read_bytes(), checkpoint)

        def refused(mode, path, form, status, code, raw):
            response = request(port, path, form)
            error(response, status, code)
            check("complete refusal", response[1].endswith(b"</body></html>"), True)
            check("no receipt", b'role="status"' in response[1], False)
            observe(response, mode, path, form, raw)

        before = perf_counter_ns()
        with instance(binary, assets, save.parent, AT) as (port, proc):
            ready = perf_counter_ns() - before
            first = cycles[0]
            url = first.base + rewards.PAGE
            cold = request(port, url)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            observe(cold, "cold", url, None, first.start)
            verify(cold, first, "achievements")
            refused("unfunded", *first.allocate(REV), 400, "INSUFFICIENT_ATTRIBUTE_POINTS", first.start)
            total, pages = opened, {}
            for i, plan in enumerate(cycles, 1):
                row = dict(cycle=i)
                target = named.sibling(save, plan.name)
                for mode, path, form, raw in plan.visits():
                    response, duration = timed(port, path, form)
                    check("positive request time", duration > 0, True)
                    row[mode] = duration
                    total += duration
                    observe(response, mode, path, form, raw, target if form else None)
                    rendered = verify(response, plan, mode)
                    if mode == "achievements" and i == 1:
                        check("cold replay", response == cold, True)
                    if mode == "allocate":
                        refresh = rendered
                    if mode == "reload":
                        check("character replay", rendered == refresh, True)
                        last_reload = response
                    normalized = response[1].replace(plan.name.encode(), b"PLAYER")
                    check(mode + " response", normalized == pages.setdefault(mode, normalized), True)
                if i > WARMUPS:
                    samples.append(row)
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")

        last = cycles[-1]
        with instance(binary, assets, save.parent, AT) as (port, _):
            url = last.base + SHEET
            replay = request(port, url)
            check("restart replay", replay == last_reload, True)
            observe(replay, "restart", url, None, last.final)
            for retry in last.retries():
                refused(*retry, last.final)
        check("request history", visits.hexdigest(), result["visits_sha256"])
        return dict(process=number, ready_ns=ready, first_achievements_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: rewards_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
