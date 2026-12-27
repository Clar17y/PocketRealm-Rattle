"""PR11 history checks in private fixed-clock Linux games.

Run with BINARY ASSETS. Use level-100 character balances so combat cannot
grant more points. Only the world fixture needs pre-existing discovery logs.
Allocation, HP and clock projections belong to build_compare. Two clients can submit against the same last point.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
from threading import Barrier
from time import monotonic, sleep

from build_compare import NAMES, STARTER, prefix
from compare import canonical, check, encode, request
from gear_compare import encode as legacy
from hunt_bench import mouse
from hunt_compare import before_history, compare_bytes
from hunt_restart import patch
from journey_restart import field
from lifecycle import HERO, NOW, fixture, frame, ok, preserved, refused_start, reject
from upgrade import resume
from world_restart import report, submit, veteran


# History bit to minimum inner save version, action and journal.
LOGS = {
    1: (4, "fight", "/encounter"), 2: (6, "room", "/room-log"), 4: (5, "explore", "/journey"),
    8: (9, "fight", "/encounter"), 16: (9, "travel", "/travel-log"),
    32: (9, "explore", "/journey"), 64: (10, "world-room", "/room-log"),
}


def stock(seed):
    return patch(field(seed), {22: 1_000_000, 23: 99})


def journal(page):
    # Exclude current notices, navigation and sidebar. Forest discoveries
    # also change from links to plain text when the room is cleared.
    body = report(page.split('<div class="layout">', 1)[1])
    body = re.sub(r'<a href="/sites#site-\d+">([^<]+)</a>', r'\1', body)
    return body.replace(" · No longer listed<br>", "<br>")


def split_outer(raw, number):
    """Separate newer save records, leaving PR<number> or its older contents."""
    for tag in re.finditer(rb"(?<!\S)PR(\d+) ", raw):
        if int(tag[1]) <= number:
            return raw[:tag.start()], raw[tag.start():]
    raise ValueError("missing inner save")


def player(inner):
    # The last version tag (PR2..7) owns revision, pools and balance.
    outer, sep, tail = inner.rpartition(b" PR")
    return (outer + b" ", b"PR" + tail) if sep else (b"", inner)


class Campaign:
    def __init__(self, save):
        self.save = save
        self.inner = save.read_bytes()
        self.rev = int(player(self.inner)[1].split()[1])
        self.stats = STARTER
        self.histories = {}
        self.logs = {}

    def verify(self, port):
        with preserved(self.save):
            compare_bytes(self.save.read_bytes(), prefix(self.stats, self.histories) + self.inner)
            state = json.loads(ok(request(port, "/api/v1/player/attributes")))
            check("current build", state["attributes"], dict(zip(NAMES, self.stats)))
            check("unspent", state["attributePoints"], 104 - sum(self.stats))
            for path, old in self.logs.items():
                check("retained " + path, journal(ok(request(port, path))), old)

    def spend(self, port, attribute, points):
        submit(port, "/play/allocate", self.rev, attribute=attribute, points=points)
        self.rev += 1
        self.stats = tuple(n + points if i == attribute else n for i, n in enumerate(self.stats))
        outer, base = player(self.inner)
        self.inner = outer + patch(base, {0: self.rev, 23: 104 - sum(self.stats)})
        self.verify(port)

    def play(self, port, bit, marker, **form):
        _, action, path = LOGS[bit]
        page = journal(submit(port, "/play/" + action, self.rev, **form))
        check(action + " result", marker in page, True)
        if path in ("/room-log", "/encounter"):
            check(action + " rounds", "<summary>Round 1 " in page, True)
        self.logs[path] = page
        self.histories[bit] = self.stats
        self.rev += 1
        raw = before_history(self.save.read_bytes())
        head = prefix(self.stats, self.histories)
        check("history prefix", raw[:len(head)], head)
        self.inner = raw[len(head):]
        # These games never overflow the pack or equip an item.
        version = max(LOGS[k][0] for k in self.histories)
        check("wrapped save", self.inner.split(b" ", 1)[0], f"PR{version}".encode())
        fields = player(self.inner)[1].split()[1:]
        check("revision and balance", (int(fields[0]), int(fields[23])), (self.rev, 104 - sum(self.stats)))
        self.verify(port)
        return page


def encounters(binary, assets):
    # Seed 80 rolls 11 against 12. At ten evasion the player wins the tie.
    # At nine the mouse still attacks first but misses instead of hitting.
    seed, starter, _, _ = mouse(80)
    results = []
    for strength, evasion in ((0, 0), (60, 0), (60, 9), (60, 10)):
        with fixture(stock(80)) as save:
            game = Campaign(save)
            with resume(binary, assets, save, NOW) as port:
                game.verify(port)
                reject(port, save, "/play/allocate", dict(rev=game.rev, attribute=1, points=100),
                       400, "INSUFFICIENT_ATTRIBUTE_POINTS")
                if strength:
                    game.spend(port, 1, strength)
                if evasion:
                    game.spend(port, 5, evasion)
                page = game.play(port, 1, "<h2>Field Mouse</h2>", mob=1)
                fields = list(map(int, game.inner.split()[1:]))
                check("same fight inputs", fields[237:246], [NOW, 1, 0, 125, 103, 53, 1, 0, seed])
                rows = re.findall(r"<summary>Round (\d+) <span>(\d+) HP · (\d+) HP</span>", page)
                history = tuple(tuple(map(int, row)) for row in rows)
                hp = 125 if evasion else 123
                check("mouse rounds", history, ((1, hp, 0),) if strength else starter)
                if strength:
                    # The miss or skipped attack changes which draw supplies
                    # the Light Attack roll in the inclusive range 13..35.
                    damage = {0: 9, 9: 19, 10: 12}[evasion]
                    check("first strike", f"Light Attack · {damage} damage" in page, True)
                check("stored result", (fields[1], fields[5]), (64750, history[-1][1]))
                first = "You" if evasion == 10 else "Field Mouse"
                check("initiative", first + " acted first" in page, True)
                results.append([strength, evasion, len(history), fields[5]])
                if evasion < 10:
                    game.spend(port, 5, 10 - evasion)
                else:
                    game.spend(port, 1, 29)
            with resume(binary, assets, save, NOW + 1) as port:
                game.verify(port)
                if not strength:
                    # Replace a starter log in the same game after spending.
                    game.spend(port, 1, 60)
                    game.play(port, 1, "<h1>Victory</h1>", mob=1)
            with preserved(save), resume(binary, assets, save, NOW + 2) as port:
                game.verify(port)
    return results


def forest(binary, assets):
    with fixture(stock(17)) as save:
        game = Campaign(save)
        with resume(binary, assets, save, NOW) as port:
            game.spend(port, 1, 60)
            trip = game.play(port, 4, "Site #3", turns=500, tier=1)
            check("journey ambush", "<small>Turn 411</small><h3>Ambush</h3>" in trip, True)
            game.spend(port, 5, 10)
            game.play(port, 2, "Site #3 · Room 1", site=3)
            game.spend(port, 3, 1)
        with resume(binary, assets, save, NOW + 1) as port:
            game.verify(port)
            game.play(port, 1, "<h2>Field Mouse</h2>", mob=1)
            game.spend(port, 1, 20)
        with preserved(save), resume(binary, assets, save, NOW + 2) as port:
            game.verify(port)
        return game.inner, game.stats, game.histories


def world(binary, assets):
    # Reuse vault_restart.play_path. Dexterity and intelligence leave the
    # veteran's melee rolls unchanged through the two ambushes and discovery.
    state = veteran()
    state.update(character_xp=1_000_000, attributes=99)
    with fixture(legacy(state)) as save:
        game = Campaign(save)
        with resume(binary, assets, save, NOW) as port:
            game.spend(port, 2, 1)
            paid = game.play(port, 16, "50 turns spent of 50 offered", destination=2)
            check("paid ambushes", paid.count("<h3>Ambush</h3>"), 2)
            game.spend(port, 3, 1)
            trip = game.play(port, 32, "Deep Forest · Last journey", tier=1, turns=2500)
            check("discovered site", "Site #3 · " in trip, True)
            game.spend(port, 5, 30)
        with resume(binary, assets, save, NOW + 1) as port:
            game.verify(port)
            game.spend(port, 1, 35)
            game.play(port, 64, "<h1>Site cleared</h1>", site=3)
            game.spend(port, 5, 10)
            game.play(port, 8, "<h2>Young Wolf</h2>", mob=11)
            game.spend(port, 1, 20)
            game.play(port, 16, "Free travel · No ambushes", destination=1)
            game.spend(port, 0, 2)
        with preserved(save), resume(binary, assets, save, NOW + 2) as port:
            game.verify(port)


def invalid(binary, assets, inner, stats, histories):
    # Match the first strength spend in encounters, including its balance.
    base = patch(stock(80), {0: 3, 23: 39})
    spent = (5, 60, 0, 0, 0, 0)
    head = prefix(spent)
    raw = head + base
    full = prefix(stats, histories) + inner
    # Mutate only the PR11 header of a successful campaign. The room and
    # journey share a tick, followed by the direct hunt one millisecond later.
    def changed(bit, row):
        return prefix(stats, {**histories, bit: row}) + inner

    broken = {
        "unknown version": raw.replace(b"PR11", b"PR12"),
        "nested profile": head + raw,
        "legacy payload": head + encode(3, HERO),
        "missing payload": head,
        "missing mask": head.rsplit(b" ", 2)[0] + b" " + base,
        "missing stat": b"PR11 5 60 0 0 0 " + base,
        "negative": patch(raw, {2: -1}),
        "leading zero": patch(raw, {0: "05"}),
        "overflow": patch(raw, {5: 2**32}),
        "unknown bit": patch(raw, {6: 128}),
        "mask overflow": patch(raw, {6: 2**32}),
        "starter profile": patch(raw, {1: 0}),
        "low vitality": patch(raw, {0: 4}),
        "excess stats": patch(raw, {1: 100}),
        "excess balance": head + patch(base, {23: 40}),
        "zero revision": head + patch(base, {0: 0}),
        "missing history": patch(raw, {6: 1}),
        "extra history": patch(full, {6: 3}),
        "starter history": patch(full, {7 + i: n for i, n in enumerate(STARTER)}),
        "invalid history": patch(full, {7: 4}),
        "overflow history": patch(full, {8: 2**32}),
        "future history": patch(full, {9: 1}),
        "incomparable same tick": changed(4, (5, 60, 0, 1, 0, 0)),
        "later regression": changed(1, histories[4]),
        "implicit starter regression": changed(1, None),
    }
    for bit in LOGS:
        broken[f"absent record {bit}"] = prefix(spent, {bit: spent}) + base
    for name, data in broken.items():
        with fixture(data) as save:
            try:
                refused_start(binary, assets, save, NOW + 2, "INVALID_SAVE")
            except AssertionError as exc:
                raise AssertionError(f"PR11 {name} {exc}") from exc
    return len(broken)


def cache_grades(binary, assets):
    # Same exploration tape and gear template. The final word is the
    # input to the pinned rarity helper in fortune_replay.mjs.
    for seed, word, kind, name, grades in (
        (115, 3823185702, 2, "Spider Silk Belt", ((3, "Rare"), (4, "Epic"))),
        (118, 551264756, 1, "Rat Hide Gloves", ((1, "Common"), (2, "Uncommon"))),
    ):
        for luck, (rank, grade) in zip((0, 99), grades):
            with fixture(stock(seed)) as save:
                game = Campaign(save)
                with resume(binary, assets, save, NOW) as port:
                    if luck:
                        game.spend(port, 4, luck)
                    game.play(port, 4, f"1 × {name} · <b>{grade}</b>", turns=500, tier=1)
                    fields = list(map(int, game.inner.split()[1:]))
                    check("same random cursor", fields[20], word)
                    gear = [0] * 20
                    gear[(kind - 1) * 5 + rank - 1] = 1
                    check("cache grade in bag", fields[252:272], gear)
                    if not luck:
                        game.spend(port, 4, 99)
                with preserved(save), resume(binary, assets, save, NOW+1) as port:
                    game.verify(port)


def last_point(binary, assets):
    # Race different allocations against the same remaining point. A lost
    # reply must be equally safe to retry, even after a restart.
    path = "/play/allocate"
    inner = patch(stock(118), {23: 1})
    initial = prefix((5, 98, 0, 0, 0, 0)) + inner
    forms = [dict(rev=2, attribute=i, points=1) for i in (0, 5)]
    for lost in (False, True):
        with fixture(initial) as save:
            with resume(binary, assets, save, NOW) as port:
                if lost:
                    frame(port, path, forms[0], abandon=True)
                    winner = 0
                    end = monotonic() + 4
                    while save.read_bytes() == initial:
                        if monotonic() > end:
                            raise TimeoutError("lost allocation response")
                        sleep(.01)
                else:
                    gate = Barrier(2, timeout=3)

                    def spend(form):
                        gate.wait()
                        return request(port, path, form)

                    with ThreadPoolExecutor(2) as workers:
                        responses = list(workers.map(spend, forms))
                    codes = [r[0] for r in responses]
                    check("one allocation", sorted(codes), [200, 409])
                    winner = codes.index(200)
                    check("other form stale", b"STALE_FORM" in responses[1-winner][1], True)
                stats = (6, 98, 0, 0, 0, 0) if winner == 0 else (5, 98, 0, 0, 0, 1)
                compare_bytes(save.read_bytes(), prefix(stats) + patch(inner, {0: 3, 23: 0}))
            with preserved(save), resume(binary, assets, save, NOW+1, (path, forms[winner])) as port:
                reject(port, save, path, forms[1-winner], 409, "STALE_FORM")
                reject(port, save, path, dict(forms[0], rev=3), 400, "INSUFFICIENT_ATTRIBUTE_POINTS")
                data = json.loads(ok(request(port, "/api/v1/player/attributes")))
                check("single winner", data["attributes"], dict(zip(NAMES, stats)))
                check("fully spent", data["attributePoints"], 0)


def run(binary, assets):
    fights = encounters(binary, assets)
    history = forest(binary, assets)
    world(binary, assets)
    cache_grades(binary, assets)
    last_point(binary, assets)
    return dict(passed=["encounters", "forest", "world", "cache_grades", "last_point", "invalid"], fights=fights,
                rejected=invalid(binary, assets, *history))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: build_restart.py BINARY ASSETS")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
