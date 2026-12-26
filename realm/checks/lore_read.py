"""Read the descriptions of items, creatures and places in private games.

Run with python3 -B lore_read.py BINARY ASSETS. lore_compare.mjs first compares
ASSETS/texts.tsv with the original game. This driver then takes every expected
text from that file. All saves are synthetic, and the report holds only counts.
"""
from collections import defaultdict
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from artisan_restart import ledger
from compare import ROOT, canonical, check, request
from friend_restart import A, server
from gear_compare import encode
from lifecycle import NOW, fixture, ok, preserved, refused_start
from outfit_restart import rack, tracked
from upgrade import resume
from world_compare import BASE, TRACKS, prefix
from world_restart import PREVIOUS, submit, veteran

SILENT = b"PR36 2 12 0 13 0 "
PARTS = (("Appearance", "appearance", 1), ("Behaviour", "behavior", 10), ("Lore", "lore", 25))
WILD = dict([(1, 0), *zip(TRACKS, PREVIOUS)])
FOLD = r'<details class="lore"><summary>([^<]*)</summary>(.*?)</details>'


def read(assets):
    texts = defaultdict(lambda: defaultdict(list))
    for line in (assets / "texts.tsv").read_text("utf-8").splitlines():
        kind, name, text = line.split("\t")
        texts[kind][name].append(text)
    return texts


def paragraphs(html):
    return [unescape(re.sub("</?b>", "", p)) for p in re.findall("<p>(.*?)</p>", html, re.S)]


def cards(html):
    """Heading, folded description and all paragraphs of every card on a page."""
    found = [(re.split(" #| · ", unescape(title))[0],
              [[label, *paragraphs(body)] for label, body in re.findall(FOLD, rest, re.S)], paragraphs(rest))
             for title, rest in re.findall(r"<h3>([^<]*)</h3>(.*?)(?=<h3>|</section>)", html, re.S)]
    check("descriptions only on cards", html.count('class="lore"'), sum(len(folds) for _, folds, _ in found))
    return found


def look(port, path):
    return cards(ok(request(port, path)))


def atlas(html):
    """The cards of all known places, without the paths above them."""
    return cards(html.partition("<h2>Known places</h2>")[2])


def described(found, texts):
    """The names of all items with a description, which must be their own."""
    names = [name for name, folds, _ in found if folds]
    for name, folds, _ in found:
        check(name, folds, [["Description", *texts["item"][name]]] if name in names else [])
    return names


def loaded():
    """One of every stack in the pack, every dropped piece in its lowest grade, and one numbered piece."""
    s = veteran(False)
    s.update(zone=0, previous=1, stock=[1]*6, goods=[1]*7, extra=[1]*5)
    return (ledger([(i, 202500, 0, NOW, 44) for i in range(2, 9)], [(BASE+i, 1, 0, 0) for i in range(248, 283)])
            + rack(2, [(tracked(1, 20), 11000, 110, 1)])
            + prefix(0, 1, 0, 2047, goods=[(i, 1, 0) for i in [*range(88), *range(88, 248, 5)]]) + encode(s))


def items(app, texts):
    raw = loaded()
    with fixture(raw) as save, resume(*app, save, NOW) as port, preserved(save):
        stacks = described(look(port, "/inventory"), texts)
        gear = described(look(port, "/equipment"), texts)
        check("no page of its own", request(port, "/texts.tsv")[0], 404)
    check("all stacks", (len(stacks), len(set(stacks))), (141, 141))
    check("all dropped pieces", len(set(gear)), 36)
    with fixture(SILENT + raw) as save, resume(*app, save, NOW) as port, preserved(save):
        for path in ("/inventory", "/equipment"):
            check("switched off", described(look(port, path), texts), [])
        check("places stay", len([folds for _, folds, _ in atlas(ok(request(port, "/map"))) if folds]), 11)
    return len(set(stacks + gear))


def hunter(zone, kills):
    """Every creature was met in two forms and defeated this often. Nobody was met without a number."""
    seen, counts = (0, [0]*11) if kills is None else (3, [kills//2, kills - kills//2] + [0]*9)
    s = veteran()
    s["records"] = [dict(hp=0, maximum=0, damaged_at=0, mask=seen, kills=counts) for _ in range(11)]
    entries = [[mob, 0, 0, 0, seen, *counts] for mob in range(11, 107)] if seen else []
    return prefix(zone, WILD[zone], 7 if zone > 7 else 0, 2047, entries=entries) + encode(s)


def known(texts, name, kills):
    if not kills:
        return []
    return [["Description", *(f"{title} " + (texts[kind][name][0] if kills >= need else f"??? (Defeat {need}+)")
                              for title, kind, need in PARTS)]]


def creatures(app, texts):
    for kills in (None, 0, 1, 9, 10, 24, 25):
        seen = set()
        for zone in WILD:
            raw = hunter(zone, kills)
            with fixture(raw) as save, resume(*app, save, NOW) as port, preserved(save):
                for name, folds, _ in look(port, "/hunt"):
                    check(f"{name} after {kills}", folds, known(texts, name, kills))
                    seen.add(name)
            with fixture(SILENT + raw) as save, resume(*app, save, NOW) as port, preserved(save):
                for name, folds, shown in look(port, "/hunt"):
                    check("short form", (folds, [kind for _, kind, _ in PARTS if texts[kind][name][0] in shown]),
                          ([], ["appearance"] if kills else []))
        check("all creatures", seen, set(texts["appearance"]))
    # Real victories over a Field Mouse open the next part.
    for kills in (None, 9, 24):
        with fixture(hunter(1, kills)) as save, resume(*app, save, NOW) as port:
            mouse = lambda: [folds for name, folds, _ in look(port, "/hunt") if name == "Field Mouse"]
            check("before", mouse(), [known(texts, "Field Mouse", kills)])
            submit(port, "/play/fight", 37, mob=1)
            check("after", mouse(), [known(texts, "Field Mouse", (kills or 0) + 1)])
    return len(seen)


def places(app, texts):
    def told(port, rev, count):
        found = atlas(ok(request(port, "/map")))
        check("known places", len(found), count)
        for name, folds, _ in found:
            moods = texts["mood"][name]
            check(f"{name} at {rev}", folds, [["Zone Lore", *texts["arrival"][name], moods[rev % len(moods)]]])
        return {name for name, _, _ in found}

    for rev in range(37, 41):
        s = veteran(False)
        s.update(rev=rev, zone=0, previous=1)
        for mask, count in ((15, 4), (2047, 11)):
            with fixture(prefix(0, 1, 0, mask) + encode(s)) as save, resume(*app, save, NOW) as port:
                with preserved(save):
                    seen = told(port, rev, count)
                submit(port, "/play/travel", rev, destination=1)
                told(port, rev + 1, count)
    check("all places", seen, set(texts["arrival"]))
    return len(seen)


def group(app, texts):
    with fixture() as save, server(app, save) as live:
        client = live.login(A)
        page = lambda path: client.request(path)[2].decode()
        check("starting gear", bool(described(cards(page("/equipment")), texts)), True)
        check("starting places", bool(atlas(page("/map"))) and all(folds for _, folds, _ in atlas(page("/map"))), True)
        check("no page of its own", client.request("/texts.tsv")[0], 404)


def damaged(binary, assets):
    whole = (assets / "texts.tsv").read_bytes()
    broken = (None, b"", b"\xff", b"item\tOak Log\n", whole + b"\n", whole + b"item\tOak Log\t\n",
              whole.replace(b"\n", b"\tmore\n", 1), whole.replace(b"\t", b" ", 1))
    with TemporaryDirectory() as folder, fixture(loaded()) as save:
        folder = Path(folder).resolve()
        (folder / "style.css").write_bytes((assets / "style.css").read_bytes())
        for data in (whole, *broken):
            (folder / "texts.tsv").unlink(missing_ok=True)
            if data is not None:
                (folder / "texts.tsv").write_bytes(data)
            if data is whole:
                with resume(binary, folder, save, NOW) as port:
                    ok(request(port, "/map"))
            else:
                refused_start(binary, folder, save, NOW, "MISSING_ASSETS")
    return len(broken)


def run(binary, assets):
    app = binary.resolve(), assets.resolve()
    compared = json.loads(subprocess.check_output(
        ["node", str(ROOT / "realm/checks/lore_compare.mjs"), str(app[1] / "texts.tsv")],
        stdin=subprocess.DEVNULL, timeout=120))
    texts = read(app[1])
    group(app, texts)
    return dict(compared=compared, items=items(app, texts), creatures=creatures(app, texts),
                places=places(app, texts), damagedFiles=damaged(*app))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: lore_read.py BINARY ASSETS")
    print(canonical(run(Path(sys.argv[1]), Path(sys.argv[2]))))
