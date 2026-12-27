"""Compare grants, overflow order and claims against original service rolls."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from compare import ROOT, canonical, check, request
from hunt_compare import before_history
from gear_restart import supplies
from lifecycle import NOW, fixture, ok, preserved, reject
from pack_restart import packed, storage
from upgrade import resume


def start(row):
    s = supplies()
    r = row["before"]
    s.update(seed=r["seed"], stock=r["stock"][:6], goods=r["stock"][6:13], extra=r["stock"][13:])
    s["journey"]["gear"] = r["gear"]
    action, arg = row["action"], row["arg"]
    if action == "room":
        # The two ordinary members occupy the newest small site.
        j = s["journey"]
        mob = [1, 4, 8][arg]
        j["sites"][-1].update(family=arg, slots=[mob, 0, 0, 1] * 2)
        j["events"][-1][3] = arg
        if arg == 2:
            # Boars cannot appear at tier one. Their discovery needs 25%.
            j["summary"].update(tier=2, before=7500)
            j["progress"] = 7600
        form = "/play/room", dict(rev=s["rev"], site=22)
    elif action == "journey":
        form = "/play/explore", dict(rev=s["rev"], turns=arg, tier=1)
    else:
        check("hunt", action, "hunt")
        form = "/play/fight", dict(rev=s["rev"], mob=arg)
    return packed(s), form


def verify(save, row, expected, revision, digest):
    """Read the PR8 wrapper and independent stock positions in PR5..PR7."""
    data = before_history(save.read_bytes())
    digest.update(data)
    n = len(row["after"]["sessions"])
    if n:
        prefix = ["PR8", n + 1, 0, 0, len(expected["sessions"])]
        for i, session in enumerate(expected["sessions"], 1):
            prefix.extend([i, NOW, len(session)])
            for code, quantity in session:
                prefix.extend([code, quantity])
        encoded = (" ".join(map(str, prefix)) + " ").encode()
        check("ordered pending rows", data[:len(encoded)], encoded)
        data = data[len(encoded):]
    tag, *fields = data.split()
    x = list(map(int, fields))
    check("revision and draw cursor", (x[0], x[20]), (revision, expected["seed"]))
    check("owned materials", x[42:55] + x[67:72], expected["stock"])
    pos = 249
    discarded = int(revision >= 39)
    site = row["action"] == "room"
    check("inner version", tag, b"PR7" if discarded else b"PR6" if site else b"PR5")
    if discarded:
        check("only glove 1 discarded", x[pos:pos+11], [0]*7 + [1, 1, 0, 0])
        pos += 11
    if site or discarded:
        check("learned recipe", x[pos], expected["recipe"])
        pos += 33 if site else 2
    check("lifetime gear grants", x[pos+3:pos+23], expected["gear"])
    return sum(expected["gear"]) + sum(bool(q) for q in expected["stock"]) - discarded


def play(binary, assets, row, digest):
    raw, (path, form) = start(row)
    after = row["after"]
    waiting = after["sessions"]
    with fixture(raw) as save:
        with resume(binary, assets, save, NOW) as port:
            ok(request(port, path, form))
            used = verify(save, row, after, 38, digest)
            storage(port, save, used, sessions=range(1, len(waiting)+1))
        # A restart must not grant a pending item or lose an earned one.
        with resume(binary, assets, save, NOW) as port:
            if not waiting:
                with preserved(save):
                    ok(request(port, "/inventory"))
                return
            claim = row["claim"]
            ok(request(port, "/play/discard", dict(rev=38, item=19, quantity=1, stash=0)))
            check("free one slot", verify(save, row, after, 39, digest), used-1)
            next_state = deepcopy(after)
            latest = next_state["sessions"].pop()
            for ix in claim["selected"]:
                code, amount = latest[ix]
                if code > 18:
                    next_state["gear"][code-19] += amount
                else:
                    next_state["stock"][code-1] += amount
            fields = [("rev", 39), ("session", len(waiting)), *(("pick", i) for i in claim["picks"])]
            ok(request(port, "/play/claim", fields))
            held = verify(save, row, next_state, 40, digest)
            storage(port, save, held, sessions=range(1, len(waiting)))
            reject(port, save, "/play/claim", fields, 409, "STALE_FORM")
        with resume(binary, assets, save, NOW+1) as port:
            reject(port, save, "/play/claim", dict(rev=40, session=len(waiting)), 410, "LOOT_EXPIRED")


def compare(binary, assets):
    raw = subprocess.run(["node", "realm/checks/pack-rewards.mjs"], cwd=ROOT,
                         env={"PATH": os.environ["PATH"]}, check=True, timeout=90,
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL).stdout
    data = json.loads(raw)
    rows = data["scenarios"]
    digest = sha256()
    actions = Counter()
    sessions = gear = materials = claimed = discarded = fallback = submissions = 0
    for i, row in enumerate(rows):
        try:
            play(binary, assets, row, digest)
        except Exception as exc:
            raise AssertionError(f'campaign {i}, {row["action"]} {row["arg"]}, seed {row["before"]["seed"]}: {exc}') from exc
        actions[row["action"]] += 1
        after = row["after"]
        pending = after["sessions"]
        sessions += len(pending)
        fallback += after["fallback"]
        submissions += 1
        if pending:
            submissions += 4  # discard, claim, stale replay, fresh replay
            taken = len(row["claim"]["selected"])
            claimed += taken
            discarded += len(pending[-1]) - taken
        for group in pending:
            for key, _ in group:
                gear += int(key > 18)
                materials += int(key <= 18)
    check("actions", set(actions), {"hunt", "journey", "room"})
    check("all overflow paths", min(gear, materials, claimed, discarded, fallback) > 0, True)
    return dict(revision=data["revision"], games=len(rows), submissions=submissions, actions=actions,
                sessions=sessions, gear=gear, materials=materials, claimed=claimed, discarded=discarded,
                fallback=fallback, input_sha256=sha256(raw).hexdigest(), output_sha256=digest.hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: pack_compare.py BINARY ASSET_DIR")
    print(canonical(compare(*(Path(s).resolve() for s in sys.argv[1:]))))
