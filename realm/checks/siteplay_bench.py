"""Time fights by hand on Linux. Run with python3 -B siteplay_bench.py BINARY ASSETS.

A save holds only the decisions of a fight, so the game plays all its rounds
again for every page. A character with much health and evasion who only defends
keeps the enemy of its first site busy for 1, 10, 100 and 998 rounds. Each time
the game starts with one of these saves, opens the fight twice and the first
page of the game once and plays one more round. The two longest fights end in
one request: round 1,000 by hand, and the same fight resolved at once, which
stops after 100 rounds. Then their report and the first page are opened. Each
repetition begins with the same file and has to leave the same file. The samples
are whole nanoseconds in the order in which they were taken.
"""
from hashlib import sha256
from pathlib import Path
import re
import sys

from arrival_restart import ROOT
from boss_bench import timed
from build_restart import player as parts
from compare import canonical
from friend_restart import campaign, require
from hunt_restart import patch
from journey_bench import checked_binary
from lifecycle import fixture, ok
from siteplay_restart import NAME, ROUND, Player, enter

ROUNDS, LIMIT = (1, 10, 100, 998), 1000
REPEATS = 20
AT_ONCE = "/play/room"
FIGHT, REPORT = "/site-fight", "/room-log"
# One point for each level and four more, half of an attribute's limit in each of two.
LEVEL, VITALITY, EVASION = 100, 60, 44


def veteran():
    outer, base = parts(campaign(NAME))
    return (outer + f"PR11 {VITALITY} 0 0 0 0 {EVASION} 0 ".encode()
            + patch(base, {0: 2, 5: 100 + 5*VITALITY, 22: 100 * LEVEL**2, 23: LEVEL + 4 - VITALITY - EVASION}))


def saves(app):
    """The file and the form before each measured action."""
    with fixture(ROOT) as save:
        player = Player(*app, save, NAME)
        player.file.write_bytes(veteran())
        with player.serve():
            rev = re.search(r"Save (\d+)", player.get("/templates").html)[1]
            ok(player.post("/play/template-new", dict(player=NAME, rev=rev, name="Wait", normal=3, condition=0, resource=1,
                                                      threshold=50, effect="", then=50)))
            enter(player)
            page = player.get(FIGHT)
            at_once, form = player.form(page, AT_ONCE), player.form(page, ROUND)
            kept = {0: (player.file.read_bytes(), AT_ONCE, at_once)}
            for n in range(1, LIMIT):
                ok(player.post(ROUND, form))
                form = form | dict(rev=str(int(form["rev"]) + 1))
                if n in ROUNDS or n == LIMIT - 1:
                    kept[n] = player.file.read_bytes(), ROUND, form
    return kept


def measure(app, state, pages, after):
    """The pages before the action, the action and the pages after it, each as (mode, path, text)."""
    raw, action, form = state
    samples = {mode: [] for mode, *_ in (*pages, ("action",), *after)}
    left = None
    with fixture(ROOT) as save:
        player = Player(*app, save, NAME)

        def look(mode, path, text):
            page, time = timed(player.get, path)
            require(text in page.html, mode)
            samples[mode].append(time)
        for _ in range(REPEATS):
            player.file.write_bytes(raw)
            with player.serve():
                for page in pages:
                    look(*page)
                reply, time = timed(player.post, action, form)
                ok(reply)
                samples["action"].append(time)
                for page in after:
                    look(*page)
            left = left or player.file.read_bytes()
            require(player.file.read_bytes() == left != raw, "the same action")
    return dict(record_bytes=len(raw), saves_sha256=sha256(raw + left).hexdigest(), samples_ns=samples)


def run(app):
    digest = checked_binary(app[0])
    kept = saves(app)
    home = "home", "/", NAME
    fights = [dict(rounds=n, **measure(app, kept[n], [*((mode, FIGHT, f"<h1>Round {n + 1}</h1>") for mode in ("first", "page")), home], []))
              for n in ROUNDS]
    ends = [dict(rounds=n, **measure(app, kept[start], [], [("report", REPORT, f"{n} rounds"), home]))
            for start, n in ((0, 100), (LIMIT - 1, LIMIT))]
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, repeats=REPEATS, fights=fights, ends=ends)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
