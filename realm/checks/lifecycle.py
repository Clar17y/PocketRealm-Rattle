"""Linux loopback lifecycle checks. Run with python3 -B lifecycle.py BINARY ASSET_DIR."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPResponse
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from time import monotonic, sleep
from urllib.parse import urlencode

from compare import canonical, check, encode, instance, request, server, stopped, unchanged


NOW = 1_700_000_000_000
MAX_REV = 4_294_967_295
HERO = dict(turns=1000, carry=0, turn_at=NOW, champion_until=0, hp=35, hp_at=NOW,
            stamina=18, stamina_at=NOW, mana=5, mana_at=NOW, recovery=0)
REST = "/play/rest"
TRAIN = "/play/train"
RECOVER = "/play/recover"
FORM = "application/x-www-form-urlencoded"
CSP = ("default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
       "font-src 'self'; manifest-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")


@contextmanager
def fixture(raw=None):
    with TemporaryDirectory() as directory:
        save = Path(directory).resolve() / "realm.save"
        if raw is not None:
            save.write_bytes(raw)
        yield save


@contextmanager
def preserved(save):
    previous, raw = save.stat(), save.read_bytes()
    yield
    unchanged(save, previous)
    check("preserved save", save.read_bytes(), raw)
    check("no abandoned save", list(save.parent.glob(".realm.save.tmp.*")), [])


def refused_start(binary, assets, save, epoch, reason):
    with preserved(save):
        result = subprocess.run(
            [binary, save.parent, assets, "0", str(epoch)], cwd=save.parent, env={},
            stdin=subprocess.DEVNULL, capture_output=True, timeout=5,
        )
        check(reason, result.returncode, 1)
        check("no listener announced", result.stdout, b"")
        check("startup refusal", result.stderr, stopped(reason).encode())


def ok(response):
    status, body = response
    check("success", status, 200)
    return body.decode("utf-8")


def error(response, status, code):
    actual, body = response
    check(code, actual, status)
    check("refusal code", re.findall(rb"<small>([A-Z_]+)</small>", body), [code.encode()])


def reject(port, save, path, form, status, code):
    with preserved(save):
        error(request(port, path, form), status, code)


def frame(port, path, form=None, *, origin="same", media=FORM, extra="", abandon=False):
    # Send the entire frame at once, including for early transport refusals.
    host = f"127.0.0.1:{port}"
    method = "GET" if form is None else "POST"
    headers = [f"{method} {path} HTTP/1.1", f"Host: {host}", "Connection: close"]
    body = ""
    if form is not None:
        body = urlencode(form)
        headers.extend([f"Referer: http://{host}/rest", "Sec-Fetch-Site: same-origin",
                        f"Content-Type: {media}", f"Content-Length: {len(body)}"])
        if origin is not None:
            headers.append("Origin: " + (f"http://{host}" if origin == "same" else origin))
    if extra:
        headers.append(extra)
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(("\r\n".join(headers) + "\r\n\r\n" + body).encode("ascii"))
        if abandon:
            sock.shutdown(socket.SHUT_WR)
            return
        with HTTPResponse(sock) as response:
            response.begin()
            check("referrer", response.getheader("Referrer-Policy"), "same-origin")
            check("CSP", response.getheader("Content-Security-Policy"), CSP)
            return response.status, response.read()


def receipt(response, rev, spent, remaining):
    page = ok(response)
    check("receipt", f"Saved · Spent {spent} turn{'s' if spent != 1 else ''} · {remaining:,} remaining" in page, True)
    check("revision", f"<span>Save {rev}</span>" in page, True)


def recovery(binary, assets):
    with fixture() as save, server(binary, assets, save.parent, NOW) as port:
        fallen = dict(HERO, turns=86_400, hp=0, recovery=125)
        check("fallen profile", save.read_bytes(), encode(0, fallen, epoch=NOW))
        with preserved(save):
            check("recovery form", 'name="rev" value="0"' in ok(frame(port, "/rest")), True)
            check("way to a character", '<a href="/characters">Create a character</a>' in ok(frame(port, "/")), True)
        reject(port, save, REST, dict(rev=0, pool=0, turns=1), 400, "IS_RECOVERING")
        receipt(frame(port, RECOVER, dict(rev=0)), 1, 125, 64_675)
        recovered = dict(HERO, turns=64_675, hp=31)
        check("recovered", save.read_bytes(), encode(1, recovered, epoch=NOW))
        reject(port, save, RECOVER, dict(rev=0), 409, "STALE_FORM")

        # Every transport refusal carries an otherwise affordable, current form.
        rest = dict(rev=1, pool=0, turns=2)
        for options, status in [
            (dict(origin=None), 403), (dict(origin="null"), 403),
            (dict(origin="https://127.0.0.1"), 403), (dict(media="text/plain"), 415),
            (dict(extra=f"Content-Length: {len(urlencode(rest))}"), 400),
            (dict(extra="Transfer-Encoding: chunked"), 400),
        ]:
            with preserved(save):
                check(str(options), frame(port, REST, rest, **options), (status, b"Request refused"))
        for form in [dict(pool=0, turns=2), [*rest.items(), ("rev", 1)], dict(rest, rev="01"),
                     dict(rest, rev=MAX_REV + 1), dict(rest, unknown=1)]:
            reject(port, save, REST, form, 400, "INVALID_FORM")
        reject(port, save, REST, dict(rest, turns=0), 400, "INVALID_TURNS")
        reject(port, save, REST, dict(rest, rev=2), 409, "STALE_FORM")
        reject(port, save, "/play/unknown", rest, 404, "NOT_FOUND")
        receipt(frame(port, REST, rest), 2, 2, 64_673)
        check("combined rest", save.read_bytes(),
              encode(2, dict(recovered, turns=64_673, hp=37, stamina=28, mana=11), epoch=NOW))
        reject(port, save, REST, rest, 409, "STALE_FORM")


def simultaneous(binary, assets):
    forms = [dict(rev=0, pool=1, turns=1), dict(rev=0, pool=2, turns=2)]
    outcomes = [dict(HERO, turns=999, stamina=23), dict(HERO, turns=998, mana=11)]
    with fixture(encode(0, HERO)) as save, server(binary, assets, save.parent, NOW) as port:
        with preserved(save):
            ok(request(port, "/rest"))
        start = Barrier(2, timeout=5)

        def submit(form):
            start.wait()
            return request(port, REST, form)

        with ThreadPoolExecutor(2) as clients:
            results = list(clients.map(submit, forms))
        statuses = [status for status, _ in results]
        check("one winner", sorted(statuses), [200, 409])
        winner = statuses.index(200)
        receipt(results[winner], 1, forms[winner]["turns"], outcomes[winner]["turns"])
        error(results[1 - winner], 409, "STALE_FORM")
        check("winning action", save.read_bytes(), encode(1, outcomes[winner], epoch=NOW))
        reject(port, save, REST, forms[winner], 409, "STALE_FORM")


def lost_response(binary, assets):
    form = dict(rev=0, pool=2, turns=2)
    initial = encode(0, HERO)
    expected = encode(1, dict(HERO, turns=998, mana=11), epoch=NOW)
    with fixture(initial) as save:
        with server(binary, assets, save.parent, NOW) as port:
            frame(port, REST, form, abandon=True)
            # Closing without reading proves nothing about delivery. Observe the
            # replacement before restarting, without issuing another mutation.
            deadline = monotonic() + 3
            while (observed := save.read_bytes()) == initial:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("abandoned request produced no visible save")
                sleep(min(0.01, remaining))
            check("unread receipt", observed, expected)
            # A single read lets the serial handler finish syncing before shutdown.
            with preserved(save):
                before = ok(request(port, "/rest"))
        with preserved(save), server(binary, assets, save.parent, NOW) as port:
            reject(port, save, REST, form, 409, "STALE_FORM")
            check("reloaded rest", ok(request(port, "/rest")), before)
            check("single debit", save.read_bytes(), expected)


def interrupted_save(binary, assets):
    # Simulate an external editor ignoring the advisory directory lock. The
    # server must abandon the prepared change and stop using its cached copy.
    for raw, status, reason in [
        (encode(9, dict(HERO, turns=987)), 409, "SAVE_CONFLICT"),
        (b"", 500, "SAVE_FAILURE"),
    ]:
        with fixture(encode(3, HERO)) as save, instance(binary, assets, save.parent, NOW) as (port, proc):
            save.write_bytes(raw)
            with preserved(save):
                error(request(port, REST, dict(rev=3, pool=0, turns=2)), status, reason)
                check("stopped after " + reason, proc.wait(timeout=3), 1)


def limits(binary, assets):
    for raw, epoch, reason in [
        (b"PR1 1 2\n", NOW, "INVALID_SAVE"),
        (encode(0, HERO).rstrip(), NOW, "INVALID_SAVE"),
        (encode(0, dict(HERO, hp=0)), NOW, "INVALID_STATE"),
        (encode(0, HERO), NOW - 1, "CLOCK_RANGE"),
        (encode(0, dict(HERO, mana_at=0)), NOW, "INVALID_SAVE"),
    ]:
        with fixture(raw) as save:
            refused_start(binary, assets, save, epoch, reason)
    with fixture(encode(MAX_REV - 1, HERO)) as save, server(binary, assets, save.parent, NOW) as port:
        refused_start(binary, assets, save, NOW, "save directory is already locked by another owner")
        last = dict(rev=MAX_REV - 1, pool=1, turns=1)
        receipt(request(port, REST, last), MAX_REV, 1, 999)
        check("last write", save.read_bytes(),
              encode(MAX_REV, dict(HERO, turns=999, stamina=23), epoch=NOW))
        reject(port, save, REST, last, 409, "STALE_FORM")
        reject(port, save, REST, dict(last, rev=MAX_REV), 409, "REVISION_LIMIT")


def reads(port, expected):
    turns, hp, pools = [json.loads(ok(request(port, "/api/v1/" + key)))
                        for key in ("turns", "hp", "resources")]
    check("passive reads", (turns["currentTurns"], hp["currentHp"], pools["stamina"]["current"],
                            pools["mana"]["current"]), expected)
    return turns, hp, pools


def cooldown(port, seconds):
    data = json.loads(ok(request(port, "/api/v1/training/cooldown")))
    check("cooldown", data, {"cooldownSeconds": seconds})
    page = ok(request(port, "/training"))
    check("training form", 'action="/play/train"' in page, seconds == 0)
    if seconds:
        unit = "second" if seconds == 1 else "seconds"
        check("countdown", f"available in {seconds} {unit}." in page, True)


def battle(page):
    # Only the adventurer sidebar should change as the clock advances.
    section = re.search(r'<section class="panel content">.*?</section>', page, re.S)
    if not section or '<div class="log">' not in section[0]:
        raise AssertionError("missing battle replay")
    return section[0]


def training(binary, assets):
    # The first post-increment revision yields seed 14, a known two-round
    # Forest Rat fight in realm/training/src/tests.rt.
    rev = 370_862_763
    first = dict(rev=rev - 1, mob=0, odd=6, even=11)
    second = dict(rev=rev, mob=2, odd=8, even=5)
    old = encode(rev, HERO, epoch=NOW, bout=(NOW, 0, 6, 11, 14))
    new = encode(rev + 1, HERO, epoch=NOW, bout=(NOW + 60_000, 2, 8, 5, 1664539))
    initial = (1000, 35, 18, 5)
    expired = (1060, 71, 79, 35)
    with fixture(encode(rev - 1, HERO)) as save:
        with server(binary, assets, save.parent, NOW) as port:
            with preserved(save):
                baseline = reads(port, initial)
                cooldown(port, 0)
            receipt_page = ok(request(port, TRAIN, first))
            log = battle(receipt_page)
            check("first opponent", "Against Forest Rat · 2 rounds" in log, True)
            check("first slots", "Devastating blow and Piercing shot" in log, True)
            check("rounds", re.findall(r"<summary>Round (\d+)", log), ["1", "2"])
            check("first fight", save.read_bytes(), old)
            with preserved(save):
                check("same replay", ok(request(port, "/log")), receipt_page)
                check("other reports", "Only your last training fight is kept here." in receipt_page, True)
                check("training reads", reads(port, initial), baseline)
                cooldown(port, 60)
            reject(port, save, TRAIN, first, 409, "STALE_FORM")
            reject(port, save, TRAIN, second, 409, "TRAINING_COOLDOWN")

        with preserved(save), server(binary, assets, save.parent, NOW + 59_999) as port:
            cooldown(port, 1)
            reads(port, (1059, 70, 79, 35))
            reject(port, save, TRAIN, second, 409, "TRAINING_COOLDOWN")
            check("held replay", battle(ok(request(port, "/log"))), log)

        with server(binary, assets, save.parent, NOW + 60_000) as port:
            with preserved(save):
                cooldown(port, 0)
                check("expired replay", battle(ok(request(port, "/log"))), log)
                current = reads(port, expired)
            reject(port, save, TRAIN, first, 409, "STALE_FORM")
            for invalid in [dict(second, mob=3), dict(second, odd=12), dict(second, even=12)]:
                reject(port, save, TRAIN, invalid, 400, "UNKNOWN_TRAINING_CHOICE")
            fresh = ok(request(port, TRAIN, second))
            check("next opponent", "Against Forest Spider" in battle(fresh), True)
            check("next slots", "Venomous strike and Minor heal" in fresh, True)
            check("second fight", save.read_bytes(), new)
            with preserved(save):
                check("fresh replay", ok(request(port, "/log")), fresh)
                check("uncharged reads", reads(port, expired), current)
                cooldown(port, 60)
            reject(port, save, TRAIN, second, 409, "STALE_FORM")
        # Only the last bout is now in the future. All hero timestamps remain valid.
        refused_start(binary, assets, save, NOW + 59_999, "CLOCK_RANGE")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: lifecycle.py BINARY ASSET_DIR")
    binary, assets = (Path(arg).resolve() for arg in sys.argv[1:])
    for case in (recovery, simultaneous, lost_response, interrupted_save, limits, training):
        case(binary, assets)
    print(canonical({"passed": ["recovery", "rest", "headers", "origin", "malformed", "unknown_target",
                                "stale", "simultaneous", "lost_response_restart", "save_conflict", "save_failure", "invalid_save",
                                "clock_range", "exclusive_owner", "revision_limit", "training",
                                "replay", "cooldown_59999_60000"]}))
