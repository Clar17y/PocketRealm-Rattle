"""Time trades with Vex on Linux. Run with python3 -B vex_bench.py BINARY ASSETS.

Everybody in a private party knows both bosses and carries twenty blades that
could hold a Fangstone. Each of them opens Vex's page, the boss pages and the
Boss Damage ranking, and then has a stone set in one blade. At last the game
starts once more. Every file is compared with the forecast before a number
counts. The samples are whole nanoseconds in the order in which they were taken.
"""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

from boss_bench import timed
from boss_restart import RESUME, clock, root, start
from compare import ROOT, canonical
import friend_restart as party
from friend_restart import NOW, expect, require
from journey_bench import checked_binary
from mail_restart import verify
from vex_restart import CRAFTS, GROUP, SHARED, TRADE, Member, Original, Table, crafted, shared

SIZES = (2, 8, 32)
BLADES, REPEATS = 20, 20
FANGSTONE, PRICE = 4, 1_500
# A page, and a text with the number of times it stands there when the page is full.
PAGES = {
    "page": ("/vex", b'id="offer-', lambda n: 6),
    "guide": ("/bestiary/bosses", b"x5 defeated", lambda n: 2),
    "ranking": ("/leaderboard/boss_damage/party/top", b"data-place=", lambda n: min(n, 25)),
}


def forecast(source, n):
    """The files before and after everybody's trade. The original decides what a trade does."""
    blades = [crafted(source, number, 187, 45) for number in range(2, 2 + BLADES)]
    members = [Member(f"Trader_{i:02}", level=12, melee=12, gold=2_000, wins=(5, 5), recipes=(33,), skills=CRAFTS,
                      stock=((9, 0, 0), (9, 0, 0)), pieces=[*map(replace, blades)]) for i in range(1, n+1)]
    names = [m.name for m in members]
    other = {GROUP: party.world(names=names), SHARED: shared(members, [1_000*i for i in range(1, n+1)])}
    table = Table(None, source, members, other, None)
    before = table.files()
    for m in members:
        answer = source.ask("buy", offer=FANGSTONE, item=blades[0].id, **m.world())
        require(answer.get("gold") == m.gold - PRICE, "a stone for everybody")
        m.trade(answer, FANGSTONE, blades[0].id, NOW)
        m.project()
    return names, blades[0].id, before, table.files()


def measure(app, source, n):
    names, blade, before, after = forecast(source, n)
    counts = dict.fromkeys((*PAGES, "trade"), REPEATS*n) | dict(start=REPEATS)
    samples = {mode: [] for mode in counts}
    for _ in range(REPEATS):
        with root(before) as save:
            with clock(NOW), party.server(app, save, RESUME, names) as live:
                clients = [live.login(name, 100) for name in names]
                for mode, (path, text, times) in PAGES.items():
                    for client in clients:
                        reply, time = timed(client.request, path)
                        require(expect(reply, 200).count(text) == times(n), "a full page")
                        samples[mode].append(time)
                verify(save, before)
                for client in clients:
                    reply, time = timed(client.request, TRADE, client.fields(100, offer=FANGSTONE, item=blade))
                    expect(reply, 200)
                    samples["trade"].append(time)
                verify(save, after)
            samples["start"].append(timed(start, app, save, NOW)[1])
            verify(save, after)
    digest = sha256(b"".join(raw for _, raw in sorted(after.items()))).hexdigest()
    return dict(members=n, saves_sha256=digest, counts=counts, samples_ns=samples)


def run(app, game=ROOT / "game"):
    digest = checked_binary(app[0])
    source = Original(str(game))
    sizes = [measure(app, source, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, blades=BLADES, sizes=sizes)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
