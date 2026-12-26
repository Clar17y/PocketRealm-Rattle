"""Cross-action equipment checks in isolated on-disk campaigns."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic, sleep

from compare import canonical, check, request
from hunt_compare import before_history
from gear_compare import encode
from hunt_restart import patch
from lifecycle import NOW, fixture, frame, ok, preserved, refused_start, reject
from site_bench import initial
from upgrade import resume

EQUIP = "/play/equip"
REMOVE = "/play/unequip"
REPAIR = "/play/repair"
FIGHT = "/play/fight"
ROOM = "/play/room"
JOURNEY = "/play/explore"


def supplies():
    s = initial()
    s["journey"]["gear"] = [1, 0, 0, 0, 0] * 4
    s["goods"][2] = 3
    return s


def dressed(edits=()):
    s = supplies()
    s.update(hp=130, recipes=0, roomLog=[0]*32,
             gear=dict(slots=[1, 6, 11, 16], masks=[0]*3, edits=list(edits)))
    return s


def fields(save):
    tag, *x = before_history(save.read_bytes()).split()
    check("current format", tag, b"PR7")
    return list(map(int, x))


def hp(port):
    state = json.loads(ok(request(port, "/api/v1/hp")))
    return state["currentHp"], state["maxHp"], state["recoveryCost"]


def legacy(binary, assets):
    with fixture(encode(supplies())) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                check("full old pack", "5 / 24 slots used" in ok(request(port, "/equipment")), True)
                ok(request(port, REPAIR, dict(rev=37, item=6)))
                reject(port, save, EQUIP, dict(rev=37, item=0), 404, "NOT_FOUND")
            for i, (item, cap) in enumerate(((1, 125), (6, 128), (11, 130), (16, 130))):
                form = dict(rev=37+i, item=item)
                ok(request(port, EQUIP, form))
                check("equip without healing", hp(port), (125, cap, None))
                reject(port, save, EQUIP, form, 409, "STALE_FORM")
            x = fields(save)
            check("worn", x[249:257], [1, 6, 11, 16, 0, 0, 0, 0])
            check("only potions occupy slots", "1 / 24 slots used" in ok(request(port, "/equipment")), True)
            ok(request(port, "/play/use", dict(rev=41, item=2)))
            check("potion clips", hp(port), (130, 130, None))
            check("potion consumed once", fields(save)[50], 2)
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, REMOVE, dict(rev=42, slot=2)))
            check("lower cap", hp(port), (127, 127, None))
            check("raw health", fields(save)[5], 130)
            reject(port, save, "/play/use", dict(rev=43, item=2), 400, "FULL_HP")
            ok(request(port, EQUIP, dict(rev=43, item=6)))
            check("stored health returns", hp(port), (130, 130, None))
        with preserved(save), resume(binary, assets, save, NOW+1) as port:
            check("reopen", hp(port), (130, 130, None))


def exact_wear(binary, assets):
    # Recomputed by checkCampaignWear in armed_replay from original logs.
    # One unprefixed elite on turn 87 versus a two-mouse site with no multiplier.
    for action, args, seed, armor, weapon in [
        (JOURNEY, dict(turns=100, tier=1), 24, 5995, 8995),
        (ROOM, dict(site=22), 9, 5997, 8994),
    ]:
        state = dressed()
        state["seed"] = seed
        with fixture(encode(state)) as save:
            with resume(binary, assets, save, NOW) as port:
                ok(request(port, action, dict(rev=37, **args)))
                check("saved wear " + action, fields(save)[256:269],
                      [4, 1, armor, 60, 6, armor, 60, 11, armor, 60, 16, weapon, 90])
            with preserved(save), resume(binary, assets, save, NOW) as port:
                check("retained hit " + action, hp(port), (129, 130, None))


def replay_after_break(binary, assets):
    # Break the mace on the first player hit. Every subsequent encounter in
    # this journey uses the combat preparation captured when it started.
    worn = dressed([[1, 1, 60], [6, 1, 60], [11, 1, 60], [16, 1, 90]])
    tests = [
        (ROOM, dict(site=22), "/room-log", [0, 15, 0], (130, 130, None)),
        (JOURNEY, dict(turns=2500, tier=1), "/journey", [0, 0, 15], (125, 125, None)),
        (FIGHT, dict(mob=1), "/encounter", [15, 0, 0], (125, 125, None)),
    ]
    for action, args, path, masks, expected in tests:
        with fixture(encode(worn)) as save:
            form = dict(rev=37, **args)
            with resume(binary, assets, save, NOW) as port:
                page = ok(request(port, action, form))
                check("history input masks", fields(save)[253:256], masks)
                check("new active cap", hp(port), expected)
                check("broken label", "Broken" in ok(request(port, "/equipment")), True)
                before = fields(save)
                if action == JOURNEY:
                    check("full trip and stored HP", (before[1], before[5], before[7]), (61500, 126, 68))
                    check("all broken", before[258:269:3], [0]*4)
                if action == ROOM:
                    check("only the weapon wears", before[258:269:3], [1, 1, 1, 0])
                if action == FIGHT:
                    check("typed hit counter", "Your HP 130 → 129" in page, True)
                report = page.split("<aside", 1)[0]
            with resume(binary, assets, save, NOW, (action, form)) as port:
                check("before changing kit", ok(request(port, path)).split("<aside", 1)[0], report)
                ok(request(port, REPAIR, dict(rev=38, item=16)))
                ok(request(port, REMOVE, dict(rev=39, slot=4)))
            with preserved(save), resume(binary, assets, save, NOW+1000) as port:
                # The report is independent of the new item conditions.
                check("original result", ok(request(port, path)).split("<aside", 1)[0], report)
                check("masks survive repair", fields(save)[253:256], masks)


def knockout(binary, assets):
    s = dressed([[1, 1, 60], [6, 1, 60], [11, 1, 60], [16, 1, 90]])
    s.update(hp=1, stamina=0, mana=0, seed=0)
    with fixture(encode(s)) as save:
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, FIGHT, dict(rev=37, mob=10)))
            check("original maximum charged", hp(port), (0, 125, 130))
            reject(port, save, REMOVE, dict(rev=38, slot=3), 400, "IS_RECOVERING")
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, REPAIR, dict(rev=38, item=6)))
            check("repaired while down", hp(port), (0, 128, 130))
            ok(request(port, "/play/recover", dict(rev=39)))
            check("restored with current gear", hp(port), (32, 128, None))
            check("saved price plus broken belt", fields(save)[1], 64000-50-75-130)


def repair_race(binary, assets):
    # This repair destroys the only remaining point of maximum durability.
    s = dressed([[16, 0, 1]])
    raw = encode(s)
    form = dict(rev=37, item=16)
    for discard in (False, True):
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                if discard:
                    frame(port, REPAIR, form, abandon=True)
                    deadline = monotonic()+3
                    while save.read_bytes() == raw:
                        if monotonic() >= deadline:
                            raise TimeoutError("unread repair had no effect")
                        sleep(.01)
                    ok(request(port, "/equipment"))
                else:
                    gate = Barrier(2, timeout=5)

                    def submit(_):
                        gate.wait()
                        return request(port, REPAIR, form)

                    with ThreadPoolExecutor(2) as clients:
                        a, b = sorted(clients.map(submit, range(2)))
                    check("one accepted", (a[0], b[0], b"STALE_FORM" in b[1]), (200, 409, True))
                x = fields(save)
                check("charged once", (x[0], x[1], x[20]),
                      (38, 63887, (1035 * 1664525 + 1013904223) % 2**32))
                check("gone", (x[252], x[257:260]), (0, [16, 0, 0]))
            with preserved(save), resume(binary, assets, save, NOW, (REPAIR, form)) as port:
                reject(port, save, EQUIP, dict(rev=38, item=16), 404, "NOT_FOUND")
                check("unavailable", "Boar Tusk Mace #16" not in ok(request(port, "/equipment")), True)


def invalid(binary, assets):
    s = dressed([[1, 5950, 60], [6, 0, 58], [11, 1, 60]])
    raw = encode(s)
    # The older version rejects 130 raw HP before reading the extension.
    with fixture(raw.replace(b"PR7", b"PR6")) as save:
        refused_start(binary, assets, save, NOW, "INVALID_STATE")
    cases = [raw[:-1], raw + b"0", raw.rsplit(b" ", 1)[0]+b"\n"]
    for i, n in [(249, 2), (249, 6), (250, 26), (251, 1), (252, 11), (63, 5119),
                 (253, 1), (254, 3), (255, 16), (256, 2**32-1), (257, 0),
                 (258, 6001), (258, 6000), (259, 61), (260, 1), (260, 21),
                 (262, 0), (263, 6), (264, 6001), (265, 0)]:
        cases.append(patch(raw, {i:n}))
    for data in cases:
        with fixture(data) as save:
            refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    return len(cases) + 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: gear_restart.py BINARY ASSET_DIR")
    binary, assets = (Path(v).resolve() for v in sys.argv[1:])
    legacy(binary, assets)
    exact_wear(binary, assets)
    replay_after_break(binary, assets)
    knockout(binary, assets)
    repair_race(binary, assets)
    rejected = invalid(binary, assets)
    print(canonical({"passed": ["grant_upgrade", "swaps", "clipped_hp", "potion", "hunt_and_break",
                                "journey_snapshot", "room_snapshot", "repair_during_recovery",
                                "elite_wear", "room_wear",
                                "unread_repair", "duplicate_repair", "destruction", "damaged_gear"],
                     "rejected": rejected}))
