"""Time bounded template edits and free previews in private fixed-clock Linux games."""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns
from urllib.parse import urlencode

from arrival_restart import ROOT, sibling, untouched
from compare import check, instance, request, unchanged
from hunt_bench import timed
from hunt_compare import compare_bytes
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary
from lifecycle import NOW, error, fixture, preserved
from rotations_restart import EFFECT, LIST, POST, form, library, link, picks, record, screen, slot
from talents_bench import creation
from talents_restart import revised


PLAYER = "Planner"
PREFIX = "/c/" + PLAYER
INDEX = PREFIX + LIST
MODES = {"new": "New template", "add": "Add condition", "move": "Swap steps",
         "edit": "Open step", "replace": "Replace condition", "remove": "Remove step",
         "activate": "Activate", "preview": "Active preview", "previous": "Open previous",
         "delete": "Delete previous"}
METRICS = {"ready_ns": "Ready", "first_templates_ns": "First templates response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}


@dataclass(frozen=True)
class Step:
    mode: str
    path: str
    rev: int  # revision before the request
    choices: tuple
    saved: bytes | None = None
    defaults: dict | None = None
    changes: dict | None = None


def log_request(digest, path, fields=None):
    line = "GET " + path if fields is None else f"POST {path} {urlencode(fields)}"
    digest.update((line + "\n").encode("ascii"))


def schedule():
    """One existing active template. Replace it each cycle, retaining at most two."""
    base, other = creation(PLAYER), creation("Observer")
    rev = 2
    previous = record(1, "Starter", slot())
    active = "Light Attack"
    initial = library(2, 1, previous) + revised(base, rev)
    saves = sha256(ROOT + other + initial)
    requests = sha256()
    log_request(requests, INDEX)
    cycles = []
    for number in range(2, CYCLES + 2):
        name = f"Patrol & {number:02d}"
        normal = slot(1)
        extra = slot(3, 5, effect=EFFECT, then=7)
        # No buffs. Mana is above 50% but never above 100%.
        replacement = slot(2, 2, 2, 50 if number % 2 == 0 else 100, then=8)
        chosen = "Use Mana Potion" if number % 2 == 0 else "Heavy Attack"
        attack, potion = "Normal Attack", "Use Stamina Potion"
        steps = []

        def row(*slots):
            return record(number, name, *slots)

        def write(op, defaults, changes, rows, selected, *choices):
            nonlocal rev
            raw = library(number + 1, selected, *rows) + revised(base, rev + 1)
            path = PREFIX + POST + op
            steps.append(Step(op, path, rev, choices, raw, defaults, changes))
            log_request(requests, path, dict(player=PLAYER, rev=rev, terms="0-0-0", **defaults) | changes)
            saves.update(raw)
            rev += 1

        def read(mode, suffix, *choices):
            steps.append(Step(mode, INDEX + suffix, rev, choices))
            log_request(requests, INDEX + suffix)

        old = number - 1
        write("new", dict(name="", **slot()), dict(name=name, **normal),
              [previous, row(normal)], old, attack, active)
        # The editor sends all controls. Unused numeric fields must normalize to zero.
        write("add", dict(id=number, **slot()), extra | dict(resource=1, threshold=95),
              [previous, row(normal, extra)], old, attack, potion, active)
        write("move", dict(id=number, at=1, to=0), {},
              [previous, row(extra, normal)], old, potion, attack, active)
        read("edit", f"/{number}/0", potion, attack, active)
        write("replace", dict(id=number, at=0, **extra), replacement,
              [previous, row(replacement, normal)], old, chosen, attack, active)
        current = row(replacement)
        write("remove", dict(id=number, at=1), {}, [previous, current], old, chosen, active)
        write("activate", dict(id=number), {}, [previous, current], number, chosen)
        read("preview", "", chosen)
        read("previous", f"/{old}", active, chosen)
        write("delete", dict(id=old), {}, [current], number, chosen)
        check("cycle order", [s.mode for s in steps], list(MODES))
        cycles.append(steps)
        previous, active = current, chosen

    counts = dict.fromkeys(MODES, CYCLES)
    counts.update(spent=0, writes=rev-2)
    return (initial, other), cycles, dict(
        counts=counts, final_rev=rev, final_turns=86_400,
        save_sha256=sha256(steps[-1].saved).hexdigest(), saves_sha256=saves.hexdigest(),
        requests_sha256=requests.hexdigest())


def verify(response, rev, choices, wrote=False):
    page = screen(response, rev, PLAYER)
    check("revision", re.findall(r"<span>Save (\d+)</span>", page.html), [str(rev)])
    check("turn bank", page.html.count("<strong>64,800 <span>/ 64,800</span>"), 1)
    check("receipt", page.html.count('role="status"'), int(wrote))
    for path, fields in page.forms:
        if path.startswith(PREFIX + POST):
            check("enabled fields", all("disabled" not in field for field in fields), True)
    picks(page, *choices)
    return page


@contextmanager
def campaign(initial, other):
    with fixture(ROOT) as save:
        target = sibling(save, PLAYER)
        target.write_bytes(initial)
        sibling(save, "Observer").write_bytes(other)
        with untouched(save, PLAYER):
            yield target


def group(binary, assets, number, seeds, cycles, result):
    samples = []
    requests = sha256()
    with campaign(*seeds) as target:
        original = target.stat()
        before = perf_counter_ns()
        with instance(binary, assets, target.parent, NOW) as (port, proc):
            ready = perf_counter_ns() - before
            first = request(port, INDEX)
            opened = perf_counter_ns() - before
            check("startup order", 0 < ready < opened, True)
            unchanged(target, original)
            compare_bytes(target.read_bytes(), seeds[0])
            page = verify(first, 2, ("Light Attack",))
            responses = sha256(first[1])
            log_request(requests, INDEX)
            total = opened
            for i, steps in enumerate(cycles, 1):
                times = {}
                stale = []
                for step in steps:
                    if step.saved is None:
                        path, body = link(page, step.path), None
                        with preserved(target):
                            response, duration = timed(port, path)
                    else:
                        path, fields = form(page, step.mode, step.rev, PLAYER, **step.defaults)
                        body = fields | step.changes
                        response, duration = timed(port, path, body)
                        compare_bytes(target.read_bytes(), step.saved)
                        if step.mode in ("add", "activate"):
                            stale.append((path, body))
                    check("positive request time", duration > 0, True)
                    times[step.mode] = duration
                    responses.update(response[1])
                    log_request(requests, path, body)
                    page = verify(response, step.rev + int(body is not None), step.choices, body is not None)
                    if step.mode == "delete":
                        check("deleted link", f"{INDEX}/{i}" in page.links, False)
                        link(page, f"{INDEX}/{i+1}")
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            check("elapsed time", elapsed > total, True)
            check("request history", requests.hexdigest(), result["requests_sha256"])
            status = Path(f"/proc/{proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            if not peak:
                raise ValueError("Missing or invalid server peak memory")
            # Both forms still refer to the surviving template. Replay after measurement.
            for path, body in stale:
                with preserved(target):
                    error(request(port, path, body), 409, "STALE_FORM")
            return dict(process=number, ready_ns=ready, first_templates_ns=opened, elapsed_ns=elapsed,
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
        sys.exit("usage: rotations_bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
