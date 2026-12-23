"""Linux save migration and restart checks. Run with python3 -B upgrade.py BINARY ASSET_DIR."""

from contextlib import contextmanager
from pathlib import Path
import sys

from compare import canonical, check, encode, request, server, unchanged
from field_compare import encode as field_save
from lifecycle import (HERO, NOW, RECOVER, TRAIN, battle, cooldown, fixture, ok, reads,
                       preserved, receipt, refused_start, reject)


def fresh(binary, assets):
    with fixture() as save:
        with server(binary, assets, save.parent, NOW) as port:
            fallen = dict(HERO, turns=86_400, hp=0, recovery=125)
            check("new game", save.read_bytes(), encode(0, fallen, epoch=NOW))
            reject(port, save, "/play/travel", dict(rev=0, destination=1), 400, "IS_RECOVERING")
        with preserved(save), server(binary, assets, save.parent, NOW + 1) as port:
            ok(request(port, "/"))
        with resume(binary, assets, save, NOW + 2) as port:
            receipt(request(port, RECOVER, dict(rev=0)), 1, 125, 64_675)
            hero = dict(HERO, turns=64_675, turn_at=NOW + 2, hp=31, hp_at=NOW + 2)
            check("original field clocks", save.read_bytes(), encode(1, hero, epoch=NOW))


def play(port, save, action, expected, **controls):
    path = "/play/" + action
    form = dict(rev=expected["rev"] - 1, **controls)
    page = ok(request(port, path, form))
    check("receipt revision", f'<span>Save {expected["rev"]}</span>' in page, True)
    check(action, save.read_bytes(), field_save(expected))
    reject(port, save, path, form, 409, "STALE_FORM")
    return path, form


@contextmanager
def resume(binary, assets, save, epoch, retry=None):
    previous = save.stat()
    raw = save.read_bytes()
    with server(binary, assets, save.parent, epoch) as port:
        unchanged(save, previous)
        check("reopened save", save.read_bytes(), raw)
        if retry is not None:
            reject(port, save, *retry, 409, "STALE_FORM")
        yield port


def journey(binary, assets):
    # The two-round rat fight from lifecycle.training, already saved by PR1.
    rev = 370_862_763
    bout = (NOW, 0, 6, 11, 14)
    hero = dict(HERO, carry=51)
    train = dict(rev=rev, mob=2, odd=8, even=5)
    with fixture(encode(rev, hero, bout=bout)) as save:
        with preserved(save), server(binary, assets, save.parent, NOW) as port:
            cooldown(port, 60)
            log = battle(ok(request(port, "/log")))
            check("legacy battle", "Against Forest Rat · 2 rounds" in log, True)
            reject(port, save, TRAIN, train, 409, "TRAINING_COOLDOWN")
            reject(port, save, "/play/travel", dict(rev=rev - 1, destination=1), 409, "STALE_FORM")

        # A failed session must not start any of the three skill clocks.
        start = NOW + 1000
        empty = dict(xp=0, window=0, reset_at=start, points=0)
        full = dict(remaining=80, decayed=0)
        forest = dict(hero, rev=rev + 1, turns=951, turn_at=start, bout=bout,
                      zone=1, previous=0, discovered_at=start, seed=12345, gold=0,
                      character_xp=0, attributes=0, nodes=[full] * 3, skills=[empty] * 3,
                      stock=[0] * 6)
        with resume(binary, assets, save, start) as port:
            with preserved(save):
                cooldown(port, 59)
                check("departure form", 'action="/play/travel"' in ok(request(port, "/")), True)
            retry = play(port, save, "travel", forest, destination=1)

        # Sixteen actions reach mining level two and yield two rubies.
        mined = dict(forest, rev=rev + 2, turns=472, turn_at=start + 1000,
                     seed=1_976_948_425, character_xp=24, stock=[16, 0, 0, 2, 0, 0],
                     nodes=[dict(full, remaining=64), full, full],
                     skills=[dict(empty, xp=80, window=80, points=1), empty, empty])
        with resume(binary, assets, save, start + 1000, retry) as port:
            with preserved(save):
                check("gather form", 'action="/play/gather"' in ok(request(port, "/")), True)
                check("away training", 'action="/play/train"' in ok(request(port, "/training")), False)
            reject(port, save, "/play/gather", dict(rev=rev + 1, node=0, turns=29), 400, "INVALID_TURNS")
            retry = play(port, save, "gather", mined, node=0, turns=480)

        # Returns, sales and the second outward trip leave the paid bank untouched.
        town = dict(mined, rev=rev + 3, zone=0, previous=1)
        with resume(binary, assets, save, NOW + 59_999, retry) as port:
            with preserved(save):
                check("away sale", 'action="/play/sell"' in ok(request(port, "/inventory")), False)
            reject(port, save, "/play/sell", dict(rev=rev + 2, item=0, quantity=7), 403, "NOT_IN_TOWN")
            retry = play(port, save, "travel", town, destination=0)
            with preserved(save):
                cooldown(port, 1)
                check("same battle", battle(ok(request(port, "/log"))), log)
            reject(port, save, TRAIN, dict(train, rev=rev + 3), 409, "TRAINING_COOLDOWN")

        sold = dict(town, rev=rev + 4, gold=7, stock=[9, 0, 0, 2, 0, 0])
        with resume(binary, assets, save, NOW + 60_000, retry) as port:
            with preserved(save):
                cooldown(port, 0)
                check("town sale", 'action="/play/sell"' in ok(request(port, "/inventory")), True)
            retry = play(port, save, "sell", sold, item=0, quantity=7)

        reset = start + 43_200_000
        again = dict(sold, rev=rev + 5, zone=1, previous=0)
        with resume(binary, assets, save, reset - 1, retry) as port:
            retry = play(port, save, "travel", again, destination=1)

        # At 12h only the selected window resets. Seven units have decayed.
        final = dict(again, rev=rev + 6, turns=43_641, turn_at=reset,
                     seed=1_702_883_732, character_xp=25, stock=[10, 0, 0, 2, 0, 0],
                     nodes=[dict(remaining=56, decayed=7), full, full],
                     skills=[dict(xp=85, window=5, reset_at=reset, points=1), empty, empty])
        with resume(binary, assets, save, reset, retry) as port:
            retry = play(port, save, "gather", final, node=0, turns=30)
        with preserved(save), resume(binary, assets, save, reset + 1, retry) as port:
            check("last battle", battle(ok(request(port, "/log"))), log)
            check("mining progress", "85 XP" in ok(request(port, "/skills")), True)


def old_campaign(binary, assets):
    year = 31_536_000_000
    # A plain clamp would spuriously choose one Champion carry for all ten
    # phases. Compare the exact saved carry to the unreduced tick count.
    for age in [year + 999, year + 1000, *(3*year + 1000*i + 999 for i in range(10))]:
        start = NOW - age
        fallen = dict(HERO, hp=0, recovery=125, carry=37, champion_until=NOW + 1,
                      turn_at=start, hp_at=start, stamina_at=start, mana_at=start)
        bout = (start, 0, 6, 11, 14)
        with fixture(encode(3, fallen, bout=bout)) as save:
            with server(binary, assets, save.parent, NOW) as port:
                with preserved(save):
                    reads(port, (95040, 0, 103, 53))
                    check("old battle", "2 rounds" in battle(ok(request(port, "/log"))), True)
                receipt(request(port, RECOVER, dict(rev=3)), 4, 125, 94915)
                carry = (37 + (age // 1000) * 110) % 100
                after = dict(fallen, turns=94915, carry=carry, turn_at=NOW, hp_at=NOW, hp=31, recovery=0)
                check("old Champion write", save.read_bytes(), encode(4, after, epoch=NOW, bout=bout))

    # An unused skill must not prevent ordinary play. Time since discovery
    # matters independently of the age of the three skill windows.
    ago = NOW - 5 * year
    idle = dict(HERO, turn_at=ago, hp_at=ago, stamina_at=ago, mana_at=ago)
    raw = encode(7, idle, epoch=ago).split()
    raw[32] = b"10000"  # first skill's window, excluding the PR2 tag
    with fixture(b" ".join(raw) + b"\n") as save:
        with resume(binary, assets, save, NOW) as port:
            reads(port, (64800, 125, 103, 53))
            ok(request(port, "/play/travel", dict(rev=7, destination=1)))
            ok(request(port, "/play/gather", dict(rev=8, node=0, turns=30)))
            values = list(map(int, save.read_bytes().split()[1:]))
            check("mining reset", values[30:34], [5, 5, NOW, 0])
            check("unused skill clocks", [values[36], values[40]], [ago, ago])
            check("unchanged pool clocks", [values[6], values[8], values[10]], [ago]*3)
        with resume(binary, assets, save, NOW + 2*year) as port:
            page = ok(request(port, "/"))
            check("expired nodes", page.count("Depleted"), 3)
            reject(port, save, "/play/gather", dict(rev=9, node=0, turns=30), 400, "NODE_DEPLETED")
            ok(request(port, "/play/travel", dict(rev=9, destination=0)))
            updated = list(map(int, save.read_bytes().split()[1:]))
            check("free return", updated[17:19], [0, 1])
            check("retained discovery", updated[19:], values[19:])
            check("retained hero", updated[1:17], values[1:17])


def invalid(binary, assets):
    old = encode(1, HERO)
    new = encode(1, HERO, epoch=NOW)
    for raw in (old.rsplit(b" ", 1)[0] + b"\n", old[:-1] + b" 0\n",
                old.replace(b"PR1", b"PR2"), new.replace(b"PR2", b"PR1"),
                new.rsplit(b" ", 1)[0] + b"\n", new[:-1] + b" 0\n", new[:-1],
                new.replace(b" ", b"  ", 1), new.replace(b"12345", b"012345"),
                new.replace(b"12345", b"4294967296")):
        with fixture(raw) as save:
            refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    # Zero-based numeric positions, excluding the version tag.
    for index, value, reason in [(17, 2, "INVALID_STATE"), (47, 1_000_001, "INVALID_STATE"),
                                 (32, NOW + 1, "CLOCK_RANGE"), (40, 946_684_799_999, "CLOCK_RANGE")]:
        fields = new.split()
        fields[index + 1] = str(value).encode("ascii")
        with fixture(b" ".join(fields) + b"\n") as save:
            refused_start(binary, assets, save, NOW, reason)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: upgrade.py BINARY ASSET_DIR")
    binary, assets = (Path(arg).resolve() for arg in sys.argv[1:])
    for case in (fresh, journey, old_campaign, invalid):
        case(binary, assets)
    print(canonical({"passed": ["fresh_pr2", "pr1_battle", "restart_retries", "travel_gather_sale",
                                "skill_reset", "long_saves", "invalid_saves"]}))
