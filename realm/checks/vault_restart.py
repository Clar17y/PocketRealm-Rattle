"""Exercise persistent room outcomes and shared campaign boundaries."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from time import monotonic, sleep
import json
import os
import subprocess
import sys

from compare import ROOT, canonical, check, request
from hunt_compare import before_history
from gear_compare import encode as legacy
from gear_restart import hp
from hunt_restart import patch
from lifecycle import NOW, fixture, frame, ok, preserved, refused_start, reject
from pack_restart import storage
from upgrade import resume
from vault_world import encode
from world_compare import BASE
from world_restart import veteran

PLAY = "/play/world-room"
LOG = "/room-log"
FORM = dict(rev=37, site=3)


def source():
    raw = subprocess.run(["node", "realm/checks/vault-world.mjs"], cwd=ROOT, check=True,
                         env={"PATH":os.environ["PATH"]}, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, timeout=120).stdout
    return {c["group"]:c for c in json.loads(raw)["games"]}


def initial(cases, name, full=False):
    state = dict(cases[name]["initial"])
    if full:
        # Insert 24 extra pristine gloves, leaving battle inputs untouched.
        state["gear"] = {"1":24}
    return encode(state)


def play_path(binary, assets):
    # Start with the older two-zone campaign. Find a site by exploration
    # rather than fabricating any room or PR9 metadata.
    with fixture(legacy(veteran())) as save:
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, "/play/travel", dict(rev=37, destination=2)))
            ok(request(port, "/play/explore", dict(rev=38, tier=1, turns=2500)))
            check("original format", before_history(save.read_bytes())[:4], b"PR9 ")
            reject(port, save, "/play/room", dict(rev=39, site=3), 400, "WRONG_ZONE")
            page = ok(request(port, PLAY, dict(rev=39, site=3)))
            for phrase in ("9 rounds", "Spent 150 turns", "+54 Melee XP", "+16 character XP",
                           "5 × Ancient Bark", "Site cleared"):
                check("earned " + phrase, phrase in page, True)
            check("new format", before_history(save.read_bytes())[:5], b"PR10 ")
            reject(port, save, PLAY, dict(rev=40, site=3), 404, "NOT_FOUND")
        with resume(binary, assets, save, NOW, (PLAY, dict(rev=39, site=3))) as port:
            check("first log", "Ancient Bark" in ok(request(port, LOG)), True)
            ok(request(port, "/play/travel", dict(rev=40, destination=1)))
            reject(port, save, PLAY, dict(rev=41, site=5), 400, "WRONG_ZONE")
            check("log after travel", "Ancient Bark" in ok(request(port, LOG)), True)
            ok(request(port, "/play/room", dict(rev=41, site=22)))
            check("now local", before_history(save.read_bytes()).startswith(b"PR10 0 "), True)
        with resume(binary, assets, save, NOW+1) as port:
            check("local log wins tie", "Site #22" in ok(request(port, LOG)), True)
            ok(request(port, "/play/travel", dict(rev=42, destination=2)))
            ok(request(port, PLAY, dict(rev=43, site=5)))
        with preserved(save), resume(binary, assets, save, NOW+1) as port:
            check("now remote", "Site #5 " in ok(request(port, LOG)), True)


def claims(binary, assets, cases):
    for case, expected, rows in [
        ("gear-34", 0, [(BASE+21,101),(BASE+57,2),(BASE+23,20),(BASE+233,1)]),
        ("recipe-36", 2**35, [(BASE+31,42),(BASE+32,27),(BASE+58,2)]),
    ]:
        with fixture(initial(cases, case, full=True)) as save:
            with resume(binary, assets, save, NOW) as port:
                storage(port, save, 24)
                ok(request(port, PLAY, FORM))
                tokens = before_history(save.read_bytes()).split()
                check("learned independently", tokens[:4], [b"PR10", b"1", str(expected).encode(), b"0"])
                parts = save.read_bytes().split(b" PR8 ")[1].split(b" PR7 ")[0]
                check("deferred in order", list(map(int, parts.split())),
                      [2,0,0,1,1,NOW,len(rows),*(x for r in rows for x in r)])
                storage(port, save, 24, sessions=[1])
                ok(request(port, "/play/discard", dict(rev=38, item=39, quantity=1, stash=0)))
            with resume(binary, assets, save, NOW+599999) as port:
                form = [("rev",39),("session",1),("pick",len(rows)-1),("pick",0)]
                page = ok(request(port, "/play/claim", form))
                check("one free slot", f"1 claimed · {len(rows)-1} discarded" in page, True)
                key, qty = rows[-1]
                check("selected entry saved", f" 1 {key-BASE} {qty} 0 ".encode() in save.read_bytes(), True)
                reject(port, save, "/play/claim", form, 409, "STALE_FORM")
            with resume(binary, assets, save, NOW+600000) as port:
                storage(port, save, 24)
                reject(port, save, "/play/claim", dict(rev=40, session=1), 410, "LOOT_EXPIRED")
                reject(port, save, PLAY, dict(rev=40, site=3), 404, "NOT_FOUND")
                inventory = ok(request(port, "/inventory"))
                if expected:
                    check("learned at capacity", "Ethereal Robes" in inventory, True)
                else:
                    check("claimed gear", "Alpha Pelt Chest" in inventory, True)


def last_tick(binary, assets, cases):
    with fixture(initial(cases, "zero-hp-win", full=True)) as save:
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, PLAY, FORM))
            check("not a knockout", hp(port), (0,125,None))
            reject(port, save, PLAY, dict(rev=38, site=4), 400, "NO_HP")
            storage(port, save, 24, sessions=[1])
        with preserved(save), resume(binary, assets, save, NOW+1666) as port:
            check("still zero", hp(port), (0,125,None))
            check("winner", "Site cleared" in ok(request(port, LOG)), True)
        with resume(binary, assets, save, NOW+1667) as port:
            check("first passive point", hp(port), (1,125,None))
            ok(request(port, "/play/rest", dict(rev=38, pool=0, turns=20)))
        with resume(binary, assets, save, NOW+600000) as port:
            storage(port, save, 24)
            reject(port, save, "/play/claim", dict(rev=39, session=1), 410, "LOOT_EXPIRED")


def retries(binary, assets, cases):
    story = cases["four"]
    winners = [step["stored"] for step in story["steps"] if step["stored"]]
    check("four-room fixture", len(winners), 4)
    expected = encode(winners[-1])
    form = dict(rev=40, site=3)
    for lost in (False, True):
        with fixture(encode(winners[-2])) as save:
            with resume(binary, assets, save, NOW) as port:
                if lost:
                    frame(port, PLAY, form, abandon=True)
                    end = monotonic() + 4
                    while before_history(save.read_bytes()) != expected:
                        if monotonic() > end:
                            raise TimeoutError("lost-reply chest")
                        sleep(.01)
                else:
                    barrier = Barrier(2)
                    def finish(_):
                        barrier.wait(timeout=3)
                        return request(port, PLAY, form)[0]
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        check("one winner", sorted(pool.map(finish, range(2))), [200,409])
                check("one chest", before_history(save.read_bytes()), expected)
            with preserved(save), resume(binary, assets, save, NOW, (PLAY,form)) as port:
                check("last room", "Room 4 of 4" in ok(request(port, LOG)), True)
                reject(port, save, PLAY, dict(rev=41, site=3), 404, "NOT_FOUND")


def invalid(binary, assets, cases):
    first = encode(cases["four"]["steps"][0]["stored"])
    final = encode(cases["recipe-36"]["steps"][0]["stored"])
    with fixture(first) as save, resume(binary, assets, save, NOW) as port:
        ok(request(port, LOG))
    broken = [first[:-1], first + b"0", first.replace(b" PR9 ", b" PR8 "),
              first.replace(b"PR10 1", b"PR10 01"), first.replace(b"PR10 1", b"PR10  1")]
    for index, value in [
        (0,0),(0,2),(1,1),(1,2**36),(2,2**32-1),(3,99),(4,0),(4,15),(5,1),(6,0),(6,2),
        (7,0),(8,0),(9,1),(9,99),(10,4),(11,0),(11,2),(12,1),(12,5),(13,0),(14,300),
        (15,54),(16,0),(16,101),(17,16),(19,2**31),(20,0),(20,6),(21,0),(21,1000),(22,1),
        (23,11),(24,0),(25,0),(25,2),(26,11),(27,1),(28,0),(29,0),(30,1),(31,1),
        (32,2**32-1),(33,99),
    ]:
        broken.append(patch(first,{index:value}))
    for index, value in [(1,0),(1,2**35-1),(6,19),(20,0),(22,10),(23,2),(24,2**36)]:
        broken.append(patch(final,{index:value}))
    for index, data in enumerate(broken):
        with fixture(data) as save:
            try:
                refused_start(binary, assets, save, NOW, "INVALID_SAVE")
            except (AssertionError,subprocess.TimeoutExpired) as exc:
                raise AssertionError(f"malformed PR10 record {index} {exc}") from exc
    with fixture(patch(first,{7:NOW+1})) as save:
        refused_start(binary, assets, save, NOW, "CLOCK_RANGE")
    return len(broken)


def run(binary, assets):
    cases = source()
    play_path(binary, assets)
    for f in (claims,last_tick,retries):
        f(binary, assets, cases)
    return dict(passed=["play_path","claims","last_tick","retries","invalid"],
                rejected=invalid(binary, assets, cases))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: vault_restart.py BINARY ASSET_DIR")
    print(canonical(run(*(Path(s).resolve() for s in sys.argv[1:]))))
