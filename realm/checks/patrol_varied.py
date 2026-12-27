"""Replay varied private journeys, including discoveries between ambushes.

This checks game and journal consistency across a process restart. The
separate patrol_restart fixture compares specific fights to the original.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys

from arrival_restart import ROOT, sibling
from compare import canonical, check, request
from hunt_compare import before_history, compare_bytes
from hunt_restart import patch
from journey_compare import LIMIT
from lifecycle import NOW, fixture, ok, preserved, reject
from patrol_restart import Campaign, reference
from upgrade import resume


def inputs():
    original = reference(None)
    for row in original["games"]:
        if row["name"] not in ("legacy", "named", "crafted", "road", "escape"):
            continue
        game = Campaign(row, original["sword"])
        index = next(i for i, step in enumerate(game.steps) if step.trip)
        step = game.steps[index]
        start = game.steps[index-1].raw if index else game.before
        offset, = (m.start() for m in re.finditer(rb"\bPR[5-7] ", start))
        for n in range(80):
            seed = n * 2654435761 & 0xffffffff
            raw = start[:offset] + patch(start[offset:], {20:seed})
            fields = dict(step.form)
            if "turns" in fields:
                fields["turns"] = (100, 250, 500, 1000, 2500)[n % 5]
            yield game.owner, raw, step.path, fields


def exercise(binary, assets):
    counts = Counter()
    before, after = sha256(), sha256()
    longest = 0
    for owner, raw, route, fields in inputs():
        before.update(raw)
        before.update(canonical([route, fields]).encode())
        with fixture(ROOT if owner else raw) as root:
            target = sibling(root, owner) if owner else root
            if owner:
                target.write_bytes(raw)
            log = "/travel-log" if "destination" in fields else "/journey"
            path = (f"/c/{owner}" if owner else "") + log
            with resume(binary, assets, root, NOW) as port:
                ok(request(port, route, fields))
                saved = target.read_bytes()
                older = before_history(saved)
                check("new history", older.startswith(b"PR20 ") and len(saved) <= LIMIT, True)
                page = ok(request(port, path))
            with resume(binary, assets, root, NOW) as port, preserved(target):
                check("journal after restart", ok(request(port, path)), page)
                reject(port, target, route, fields, 409, "STALE_FORM")
                compare_bytes(target.read_bytes(), saved)
                if owner:
                    compare_bytes(root.read_bytes(), ROOT)
            after.update(older)
            longest = max(longest, len(older))
            fights = page.count('<details class="ambush">')
            counts["journeys"] += 1
            counts["named"] += int(bool(owner))
            counts["reopened"] += 1
            counts["stale"] += 1
            counts["battles"] += fights
            counts["multiple"] += int(fights >= 2)
            counts["rounds"] += page.count('class="hunt-round"')
            counts["longOffers"] += int(fields.get("turns") == 2500)
            events = re.findall(r"<small>Turn [0-9,]+</small><h3>([^<]+)</h3>", page)
            check("archived battles", events.count("Ambush"), fights)
            if fights >= 2:
                first = events.index("Ambush")
                end = len(events) - events[::-1].index("Ambush")
                counts["interleaved"] += int(any(k != "Ambush" for k in events[first:end]))
    check("journey coverage", counts["journeys"], 400)
    check("discoveries between fights", counts["interleaved"] > 0, True)
    return dict(counts=counts, largest=longest, input_sha256=before.hexdigest(),
                saves_sha256=after.hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: patrol_varied.py BINARY ASSETS")
    print(canonical(exercise(*(Path(p).resolve() for p in sys.argv[1:]))))
