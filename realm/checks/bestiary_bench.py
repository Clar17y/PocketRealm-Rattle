"""Time the Bestiary on Linux. Run with python3 -B bestiary_bench.py BINARY ASSETS.

Everybody in a private party has beaten every creature in every form, so each
page shows all it can. Each member opens the list, the page of Alpha Wolf and
the variants. Every file must be unchanged before a number counts. The samples
are whole nanoseconds in the order in which they were taken.
"""
from hashlib import sha256
from pathlib import Path
import sys

from bestiary_restart import CREATURES, LIST, PREFIXES, WOLF, Knowledge, Original, group
from boss_bench import timed
from boss_restart import RESUME, clock, root
from compare import ROOT, canonical
import friend_restart as party
from friend_restart import NOW, expect, guard, require
from journey_bench import checked_binary

SIZES = (2, 8, 32)
REPEATS = 20
# A page, and a text with the number of times it stands there when everything is revealed.
PAGES = {
    "list": (LIST, b'<a class="panel"', CREATURES),
    "creature": (f"{LIST}/{WOLF}", b'class="drop"', 4),
    "variants": (PREFIXES, b"Casts", 3),
}


def everything(full):
    known = Knowledge(full, (4, 4))
    for mob in range(CREATURES):
        for form in range(11):
            known.add(mob, form, 25)
    return known


def measure(app, known, n):
    names = [f"Scholar_{i:02}" for i in range(1, n+1)]
    saves, files = group(names, [known]*n)
    counts = dict.fromkeys(PAGES, REPEATS*n)
    samples = {mode: [] for mode in PAGES}
    with root(files) as save, guard(save), clock(NOW), party.server(app, save, RESUME, names) as live:
        clients = [live.login(name, saves[0].base[0]) for name in names]
        for _ in range(REPEATS):
            for mode, (path, text, times) in PAGES.items():
                for client in clients:
                    reply, time = timed(client.request, path)
                    require(expect(reply, 200).count(text) == times, "a full page")
                    samples[mode].append(time)
    digest = sha256(b"".join(raw for _, raw in sorted(files.items()))).hexdigest()
    return dict(members=n, saves_sha256=digest, counts=counts, samples_ns=samples)


def run(app, game=ROOT / "game"):
    digest = checked_binary(app[0])
    known = everything(Original(str(game)).full)
    sizes = [measure(app, known, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, sizes=sizes)


if __name__ == "__main__":
    if not sys.platform.startswith("linux") or len(sys.argv) != 3:
        sys.exit("usage on Linux: bestiary_bench.py BINARY ASSETS")
    print(canonical(run(tuple(Path(arg).resolve() for arg in sys.argv[1:]))))
