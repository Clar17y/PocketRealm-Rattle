"""Time the shared casino table on Linux. Run with python3 -B casino_bench.py BINARY ASSETS.

A group that has played for a long time sits at a full table. Every member
opens the page and places the last allowed bet. Then the game starts after the
wheel has stopped and pays everybody. An idle start of the same group shows how
much of that time belongs to the payments. At last one member opens the next
round. Every file is compared with the forecast before a number counts. The
samples are whole nanoseconds in the order in which they were taken.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import friend_restart as party
from casino_restart import BET, GOLD, TABLE, clock, lands, pays, record, recorded, root, settled, tabled
from compare import entries
from friend_restart import NOW, expect, require
from journey_bench import checked_binary

SIZES = (2, 8, 32)
REPEATS = 20
ROUND, HISTORY, PAST, OPEN = 300, 200, 50, 11
WORD = 3_000_000_000
LAST = (5, 10)
AWAY = {17: 0, 18: 1}


def bets(actor, count):
    # Places whose payments the campaign driver knows, so that some of them win.
    places = (37, 38, 39, 40, 41, 44, 47, 69, *range(37))
    return [(places[(actor + i) % len(places)], 1 + (actor + i) % 9) for i in range(count)]


def forecast(n):
    """The files before the last bets, after them and after the payments."""
    names = tuple(f"Player_{i:02}" for i in range(1, n+1))
    results = [lands(i * 2_654_435_761 % 2**32) for i in range(HISTORY)]
    before = {"realm.save": party.world(names=names), TABLE: tabled(ROUND, NOW, WORD, results)}
    full = dict(before)
    for actor, name in enumerate(names, 1):
        # Fifty finished bets, twelve in each of the last rounds.
        past = [(ROUND-1-i//12, results[i//12], *bet) for i, bet in enumerate(bets(actor, PAST))]
        now = bets(actor, OPEN)
        r, rest = record(party.campaign(name))
        outer, base = party.player(rest)
        r |= dict(exchanges=1, exchanged=50_000, placed=PAST+OPEN, wagered=sum(b[-1] for b in (*past, *now)),
                  paid=sum(pays(b[2:], b[1]) for b in past), peak=50_000, round=ROUND, begun=NOW, word=WORD, bets=now, past=past)
        gold = r["exchanged"] - r["wagered"] + r["paid"]
        member = f"member-P{actor:02}.save"
        before[member] = recorded(r, outer + party.patch(base, {0: 3+PAST+OPEN, GOLD: gold, **AWAY}))
        r |= dict(placed=PAST+OPEN+1, wagered=r["wagered"]+LAST[1], bets=[*now, LAST])
        full[member] = recorded(r, outer + party.patch(base, {0: 4+PAST+OPEN, GOLD: gold-LAST[1], **AWAY}))
    paid = {name: settled(raw) if name.startswith("member-") else raw for name, raw in full.items()}
    require(all(paid[name] != full[name] for name in full if name.startswith("member-")), "everybody is paid")
    return names, before, full, paid


def verify(save, files):
    # A start may bring a world boss, which changes no other file.
    found = {path.name: path.read_bytes() for path in entries(save)
             if path.name.endswith(".save") and path.name not in ("accounts.save", "encounters.save")}
    require(found == files, "forecast")


def timed(action, *args):
    began = perf_counter_ns()
    result = action(*args)
    return result, perf_counter_ns() - began


def start(app, save, at, names):
    with clock(at):
        began = perf_counter_ns()
        with party.server(app, save, ("party",), names, names):
            return perf_counter_ns() - began


def measure(app, n):
    names, before, full, paid = forecast(n)
    counts = dict(page=REPEATS*n, bet=REPEATS*n, payment=REPEATS, idle_start=REPEATS, opening=REPEATS)
    samples = {mode: [] for mode in counts}
    rev = 3+PAST+OPEN
    accounts = party.enrolled(before["realm.save"])
    for _ in range(REPEATS):
        with root(before | {"accounts.save": accounts}) as save:
            with clock(NOW+1_000), party.server(app, save, ("party",), names) as live:
                clients = [live.login(name, rev) for name in names]
                for client in clients:
                    reply, time = timed(client.request, "/casino")
                    require(f"Live Bets ({OPEN*n})".encode() in expect(reply, 200), "a full table")
                    samples["page"].append(time)
                verify(save, before)
                for client in clients:
                    reply, time = timed(client.request, BET, client.fields(rev, spin=ROUND, place=LAST[0], amount=LAST[1]))
                    expect(reply, 200)
                    samples["bet"].append(time)
                verify(save, full)
            samples["payment"].append(start(app, save, NOW+60_000, names))
            verify(save, paid)
            samples["idle_start"].append(start(app, save, NOW+60_000, names))
            verify(save, paid)
            with clock(NOW+65_000), party.server(app, save, ("party",), names) as live:
                client = live.login(names[0], rev+1)
                reply, time = timed(client.request, BET, client.fields(rev+1, spin=ROUND+1, place=LAST[0], amount=LAST[1]))
                require(b"Live Bets (1)" in expect(reply, 200), "a new round")
                samples["opening"].append(time)
    digest = sha256(b"".join(raw for _, raw in sorted(paid.items()))).hexdigest()
    return dict(players=n, saves_sha256=digest, counts=counts, samples_ns=samples)


def run(app):
    digest = checked_binary(app[0])
    sizes = [measure(app, n) for n in SIZES]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, sizes=sizes)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        print(json.dumps(run(tuple(Path(p).resolve() for p in sys.argv[1:])), separators=(",", ":")))
    except Exception as exc:
        # Messages may contain private bytes.
        tb, lines = exc.__traceback__, []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit(f"casino_bench failed at lines {', '.join(lines)}")
