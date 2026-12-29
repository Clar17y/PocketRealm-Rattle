"""Accounts, sessions, recovery and settings of a private game over loopback HTTP.

Run with python3 -B account_restart.py BINARY ASSETS. All names are synthetic. Every
password and code is random and dies with its folder. The report holds only counts,
and a failure names lines of this file instead of a reply.
"""
from contextlib import contextmanager
from hashlib import pbkdf2_hmac
from html import escape
import os
from pathlib import Path
import re
from secrets import token_hex
import select
import signal
from struct import pack, unpack
import subprocess
import sys
from tempfile import TemporaryFile
from time import monotonic, sleep, time

import casino_restart as casino
import friend_restart as party
from arrival_restart import Page
from build_restart import split_outer
from compare import canonical, stopped
from controlled import controlled
from friend_restart import A, B, C, HEX, NAMES, expect, front, line, member, require, server, session
from lifecycle import fixture

DOORS = {
    "/login": ["name", "password"],
    "/register": ["name", "code", "password", "confirm"],
    "/forgot-password": ["name"],
    "/reset-password": ["name", "code", "password", "confirm"],
}
ROUNDS = 1_000_000
NO_INVITE = "This invitation does not open an account for that name."
NO_CODE = "Invalid or expired recovery code"
SHORT = "Password must be at least 10 characters"
LONG = "Password must be at most 100 characters"
COMMON = "That password is too common — please choose something less guessable"
MISMATCH = "Passwords do not match."
WRONG = "Invalid credentials"
FORM = "Fill in every field and try again."
LOCK = "Account temporarily locked. You can try again in 15 minutes at the latest."
BUSY = "Too many login attempts. You can try again in 15 minutes at the latest."
ENDED = "You ended this session from another one."
REPLACED = "You signed in somewhere else, which ended this session."
CHANGED = "Your password changed. Sign in again."
RESET = "Password reset successfully. Please log in with your new password."
UPDATED = "Password updated. Please log in again."
FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
SWITCHES = "people texts lore attacks scouts bosses victories bank recruits expeditions".split()
DEFAULTS = dict(explore=100, rest=100, batch=0, health=1, confirm=2, forge=3, **dict.fromkeys(SWITCHES, 1))

# Everything that must never appear in a reply or a file, and every reply.
secrets, replies = {party.PASSWORD}, []
plain = party.frame


def frame(*args, **options):
    reply = plain(*args, **options)
    if options.get("abandon"):
        return None
    replies.append(reply)
    secrets.update(re.findall(r"=(" + HEX + ")", reply[1].get("Set-Cookie", "")))
    return reply


def told(reply, status, message, role="alert"):
    body = expect(reply, status).decode()
    require(re.findall(r'role="(alert|status)">([^<]*)<', body) == [(role, escape(message))], "message")
    return body


def fresh():
    secrets.add(value := "T-" + token_hex(8))
    return value


def stored(save):
    file = save.with_name("accounts.save")
    return party.accounts(file.read_bytes(), save.read_bytes()) if file.exists() else {}


def opens(record, password):
    rounds, salt, digest = unpack("<I16s32s", record)
    return rounds == ROUNDS and pbkdf2_hmac("sha256", password.encode(), salt, rounds) == digest


def play(live, name, password=party.PASSWORD, rev=1, agent=None):
    """Sign in with any password and return the client."""
    moved = party.frame(live.port, "/login", dict(name=name, password=password), timeout=party.SLOW,
                        extra=(f"User-Agent: {agent}",) if agent else ())
    require(moved[0] == 303, "sign-in")
    scope, cookie = session(moved[1])
    client = party.Client(live.port, name, scope, cookie, rev)
    client.page(client.request("/"))
    return client


def account(client, path="/settings/account", status=200, **fields):
    """One request to the account page. Return its page, the End buttons and the reply."""
    form = dict(csrf=client.csrf, **fields) if fields else None
    reply = client.request(path, form, timeout=party.SLOW)
    page = Page(expect(reply, status).decode())
    return page, page.values(client.base+"/play/end-session", "session"), reply


def wrong_codes(live, guess, message):
    """Twenty guesses. None may cost a slow calculation or keep the right code out later."""
    def work():
        times = Path(f"/proc/{live.proc.pid}/stat").read_text().rsplit(")", 1)[1].split()[11:13]
        return sum(map(int, times)) / os.sysconf("SC_CLK_TCK")

    start = work()
    for _ in range(20):
        told(guess(token_hex(32)), 400, message)
    require(work() < start + 1, "processor time of wrong codes")


def registration(app):
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            for path, names in DOORS.items():
                page = Page(expect(party.frame(live.port, path), 200).decode())
                require([(p, [c["name"] for c in f]) for p, f in page.forms] == [(path, names)], "door form")
            require([(p, [c["name"] for c in f]) for p, f in Page(expect(front(live.port), 200).decode()).forms]
                    == party.LOGIN, "start page")
            code = live.codes[A]
            with party.guard(save):
                # An unknown name, a foreign code and a code with a gap get one answer.
                answers = {told(live.register(name, key), 400, NO_INVITE).replace(f'value="{name}"', "")
                           for name, key in ((A, code[:32]+" "+code[32:]), (B, code), ("Nobody", code))}
                require(len(answers) == 1, "one answer")
                wrong_codes(live, lambda key: live.register(B, key), NO_INVITE)
                for password, message in (("short", SHORT), ("a"*101, LONG), ("PASSWORD123", COMMON)):
                    told(live.register(A, code, password), 400, message)
                told(live.submit("/register", name=A, code=code, password=party.PASSWORD, confirm="x"*12), 400, MISMATCH)
                require(not stored(save), "no account yet")
            file = member(save, B)
            good = file.read_bytes()
            file.write_bytes(b"invalid")
            with party.guard(save):
                told(live.register(B, live.codes[B]), 503, "This game could not be opened.")
                require(not stored(save), "refused account")
            file.write_bytes(good)
            b = live.login(B)
            require(set(stored(save)) == {B} and opens(stored(save)[B], party.PASSWORD), "stored hash")
            told(live.register(B, live.codes[B]), 400, NO_INVITE)
            # The printed address brings a signed-in browser back to its game.
            moved = party.frame(live.port, "/")
            home = party.frame(live.port, moved[1]["Location"], cookie=b.cookie)
            require(home[0] == 303 and home[1]["Location"] == b.base+"/", "return to the game")
            for path in (moved[1]["Location"], b.base+"/"):
                reply = party.frame(live.port, path[:-1], cookie=b.cookie)
                require(reply[0] == 303 and reply[1]["Location"] == path, "address without its last slash")
            first = live.scope
        with server(app, save, ("party",)) as live:
            secrets.update(live.seen)
            require(set(live.codes) == {A, C} and live.registered == {B}, "invitations after a restart")
            told(party.frame(live.port, b.base+"/", cookie=b.cookie), 403, "The game has restarted. Sign in again.")
            again = live.login(B)
            require(live.scope != first and set(stored(save)) == {B}, "account after a restart")
            # Whatever a terminal adds around a code when it is copied does not count.
            live.codes[A] = f" \t{live.codes[A]} \r\n"
            told(again.request("/logout", again.fields()), 200, "Signed out.", "status")
            told(again.request("/"), 403, "Sign in to continue.")
            live.login(A)
            # The browser vanishes before the answer. The account is there all the same.
            form = dict(name=C, code=live.codes[C], password=party.PASSWORD, confirm=party.PASSWORD)
            party.frame(live.port, "/register", form, abandon=True)
            end = monotonic() + party.SLOW
            while C not in stored(save):
                require(monotonic() < end, "stored account")
                sleep(.05)
            told(live.register(C, live.codes[C]), 400, NO_INVITE)
            play(live, C)
            require(set(stored(save)) == {A, B, C}, "all accounts")


def guessing(app):
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            a, b = live.login(A), live.login(B)
            with party.guard(save):
                # None of these reaches the password, so none of them uses up an attempt.
                form = dict(name=A, password=party.PASSWORD)
                for origin in (None, "null", "http://127.0.0.1"):
                    for path in DOORS:
                        expect(party.frame(live.port, path, form, origin=origin), 403)
                for bad in ({}, dict(name=A), dict(password=party.PASSWORD, name=A), dict(form, code="x"),
                            [*form.items(), *form.items()]):
                    told(party.frame(live.port, "/login", bad), 400, FORM)
                unknown = told(live.submit("/login", name="Nobody", password=fresh()), 401, WRONG)
                missing = told(live.submit("/login", name=C, password=fresh()), 401, WRONG)
                wrong = told(live.submit("/login", name=A, password=fresh()), 401, WRONG)
                require(unknown.replace("Nobody", A) == missing.replace(C, A) == wrong, "one answer")
                for name in (A, C):
                    for _ in range(4):
                        told(live.submit("/login", name=name, password=fresh()), 401, WRONG)
                # The right password gets no other answer than a wrong one, and nor does a name without an account.
                locked = {told(live.submit("/login", name=name, password=p), 423, LOCK).replace(name, A)
                          for name, p in ((A, fresh()), (A, party.PASSWORD), (C, fresh()))}
                require(len(locked) == 1, "locked answer")
                told(live.submit("/login", name=B, password=fresh()), 401, WRONG)
                play(live, B)
                a.page(a.request("/"))
                for _ in range(3):
                    told(live.submit("/login", name=A, password=party.PASSWORD), 423, LOCK)
                told(live.submit("/login", name=A, password=party.PASSWORD), 429, BUSY)
                # Guesses in an open session lock the change of the password and nothing else.
                new = fresh()
                for current, status, message in (*((fresh(), 401, "Current password is incorrect") for _ in range(5)),
                                                 (party.PASSWORD, 423, LOCK)):
                    _, _, reply = account(b, "/play/password", status, current=current, password=new, confirm=new)
                    told(reply, status, message)
                play(live, B)
            # Nobody at the door can keep a signed-in member from a new password.
            told(a.request("/play/password", dict(csrf=a.csrf, current=party.PASSWORD, password=new, confirm=new),
                           timeout=party.SLOW), 200, UPDATED, "status")
            play(live, A, new)
            # The same goes for the invitation of a locked name.
            live.login(C)
            play(live, C)
            for _ in range(5):
                told(live.submit("/login", name=B, password=fresh()), 401, WRONG)
            told(live.submit("/login", name=B, password=party.PASSWORD), 423, LOCK)
        # Attempts and locks live in memory, like sessions.
        with party.guard(save), server(app, save, ("party",)) as live:
            play(live, B)


def sessions(app):
    with fixture() as save, server(app, save) as live:
        secrets.update(live.seen)
        a = live.login(A)
        browsers = [live.login(B) for _ in range(7)]
        browsers += [play(live, B, agent=agent) for agent in ("<b>Mine</b>/1.0 (Windows)", FIREFOX)]
        with party.guard(save):
            told(browsers[0].request("/"), 403, REPLACED)
            last = browsers[-1]
            page, others, _ = account(last)
            require(len(others) == len(set(others)) == 7, "session list")
            # A browser is named in the game's own words, never in those of its request.
            names = re.findall(r"<li><b>([^<]*)</b> <span>(.*?)Signed in", page.html)
            require(names == [("This browser", "Firefox on Linux · "), ("Windows", ""), *[("Another browser", "")]*6]
                    and "Mine" not in page.html, "named sessions")
            # The list is ordered by last use, so this ends the browser before.
            page, left, reply = account(last, "/play/end-session", session=others[0])
            told(reply, 200, "Session ended.", "status")
            require(left == others[1:], "ended session")
            told(browsers[-2].request("/"), 403, ENDED)
            _, _, reply = account(last, "/play/end-session", 400, session=others[0])
            told(reply, 400, "That session has already ended.")
            # No number ends the own session or one of another member.
            for number in set(range(1, 13)) - set(map(int, left)):
                account(last, "/play/end-session", 400, session=number)
            a.page(a.request("/"))
            _, left, reply = account(last, "/play/end-sessions", others=1)
            told(reply, 200, "6 other sessions ended.", "status")
            require(not left, "only session")
            for browser in browsers[1:-2]:
                told(browser.request("/"), 403, ENDED)
            for path, fields, status in (("/play/end-session", {}, 400), ("/play/end-session", dict(session="x"), 400),
                                         ("/play/end-sessions", dict(others=2), 404),
                                         ("/play/password", dict(current="x"), 400)):
                expect(last.request(path, dict(csrf=last.csrf, **fields)), status)
            expect(last.request("/play/end-sessions", dict(csrf=a.csrf, others=1)), 403)
            page = expect(last.request("/play/password"), 404, "NOT_A_PAGE").decode()
            require(f'href="{last.base}/settings/account">Back to Account<' in page, "the way back")
            last.page(last.request("/"))
            a.page(a.request("/"))


def change(app):
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            other, a, b = live.login(A), live.login(A), live.login(B)
            new, before = fresh(), stored(save)

            def submit(status, message, current, password, confirm):
                _, _, reply = account(a, "/play/password", status, current=current, password=password, confirm=confirm)
                told(reply, status, message)

            with party.guard(save):
                submit(400, "New password confirmation does not match.", party.PASSWORD, new, new+"x")
                submit(400, SHORT, party.PASSWORD, "short", "short")
                submit(401, "Current password is incorrect", fresh(), new, new)
                other.page(other.request("/"))
            reply = a.request("/play/password", dict(csrf=a.csrf, current=party.PASSWORD, password=new, confirm=new),
                              timeout=party.SLOW)
            told(reply, 200, UPDATED, "status")
            require(session(reply[1], clear=True)[0] == live.scope, "cleared cookie")
            after = stored(save)
            require(opens(after[A], new) and after[B] == before[B] and after[A][4:20] != before[A][4:20], "new hash")
            told(a.request("/"), 403, CHANGED)
            told(other.request("/"), 403, CHANGED)
            b.page(b.request("/"))
            told(live.submit("/login", name=A, password=party.PASSWORD), 401, WRONG)
            # Everything that a browser can type arrives unchanged.
            a, odd = play(live, A, new), " +&=%ü€\U0001f511\\\"<" + token_hex(4)
            secrets.add(odd)
            told(a.request("/play/password", dict(csrf=a.csrf, current=new, password=odd, confirm=odd), timeout=party.SLOW),
                 200, UPDATED, "status")
            require(opens(stored(save)[A], odd), "exact characters")
            play(live, A, odd)
        with server(app, save, ("party",)) as live:
            play(live, A, odd)


def forgot(live, name, status=200):
    """The page after asking for a code, without the name in it."""
    return expect(live.submit("/forgot-password", name=name), status).decode().replace(f'value="{name}"', "")


def issued(live):
    code = re.fullmatch(f"Recovery {A} ({HEX})", line(live.proc.stdout))
    require(code and code[1] not in secrets, "code on the host's terminal")
    secrets.add(code[1])
    return code[1]


def recovery(app):
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            live.login(A)
            live.login(B)
        with server(app, save, ("party",)) as live:
            secrets.update(live.seen)
            a, b = live.login(A), live.login(B)

            def reset(code, password, confirm=None):
                return live.submit("/reset-password", name=A, code=code, password=password, confirm=confirm or password)

            new = fresh()
            with party.guard(save):
                # The next line on the terminal belongs to A, so nothing else was issued.
                pages = {forgot(live, name) for name in ("Nobody", C, A)}
                require(len(pages) == 1, "one answer")
                first = issued(live)
                forgot(live, A)
                second = issued(live)
                told(reset(first, new), 400, NO_CODE)
                wrong_codes(live, lambda key: reset(key, new), NO_CODE)
                told(reset(second, "short"), 400, SHORT)
                told(reset(second, new, new+"x"), 400, MISMATCH)
                a.page(a.request("/"))
                # Somebody has locked the name and used up its attempts. The new password works at once all the same.
                for status, message in (*[(401, WRONG)]*5, *[(423, LOCK)]*4, (429, BUSY)):
                    told(live.submit("/login", name=A, password=fresh()), status, message)
            told(reset(second, new), 200, RESET, "status")
            require(opens(stored(save)[A], new), "reset hash")
            told(a.request("/"), 403, CHANGED)
            b.page(b.request("/"))
            with party.guard(save):
                told(reset(second, fresh()), 400, NO_CODE)
                told(live.submit("/login", name=A, password=party.PASSWORD), 401, WRONG)
                a = play(live, A, new)
                forgot(live, A)
                third = issued(live)
                told(live.submit("/forgot-password", name=A), 429, "Too many password reset requests. You can try again in an hour at the latest.")
                told(reset(third, "short"), 400, SHORT)
            # That code still worked. A new password ends it.
            last = fresh()
            told(a.request("/play/password", dict(csrf=a.csrf, current=new, password=last, confirm=last),
                           timeout=party.SLOW), 200, UPDATED, "status")
            with party.guard(save):
                told(reset(third, fresh()), 400, NO_CODE)
                play(live, A, last)


def unseen(app):
    """The game outlives its terminal. A code that nobody saw changes nothing, not even the older code."""
    with fixture() as save, server(app, save) as live:
        secrets.update(live.seen)
        a = live.login(A)
        page, code = forgot(live, A), issued(live)
        live.proc.stdout.close()
        with party.guard(save):
            require(forgot(live, A) == page == forgot(live, "Nobody"), "one answer")
            a.page(a.request("/"))
        new = fresh()
        told(live.submit("/reset-password", name=A, code=code, password=new, confirm=new), 200, RESET, "status")
        play(live, A, new)
    with fixture() as save:
        # Without a terminal at the start, nobody could learn the address or an invitation.
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer) as closed:
            ended = subprocess.run([app[0], save.parent, app[1], "0", str(party.NOW), *party.PARTY], cwd=save.parent, env={},
                                   stdin=subprocess.DEVNULL, stdout=closed, stderr=subprocess.PIPE, timeout=5)
        require((ended.returncode, ended.stderr) == (1, stopped("CANNOT_PRINT_ADDRESS").encode()), "reason to stop")


@contextmanager
def window(app, save):
    """The game in a terminal of its own. Yield the process and the terminal's inner end."""
    # Only Linux has these two, and the offline checks of the timings load this file anywhere.
    import fcntl
    import termios
    outside, inside = os.openpty()
    mode = termios.tcgetattr(inside)
    mode[1] &= ~termios.OPOST  # Lines end as they do in a pipe.
    termios.tcsetattr(inside, termios.TCSANOW, mode)

    def own():
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        fcntl.ioctl(0, termios.TIOCSCTTY, 0)

    proc = subprocess.Popen([app[0], save.parent, app[1], "0", str(party.NOW), "party"], cwd=save.parent, env={}, stdin=inside,
                            stdout=inside, stderr=party.ERRORS, start_new_session=True, preexec_fn=own)
    proc.stdout = os.fdopen(outside, "rb", 0)
    try:
        yield proc, inside
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)
        proc.stdout.close()
        os.close(inside)


def paused(app):
    """Ctrl+S in the terminal holds up nobody. Closing its window ends the game like any other program."""
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            live.login(A)
            live.login(B)
        with window(app, save) as (proc, inside):
            def key(value, writable):
                os.write(proc.stdout.fileno(), value)
                end = monotonic() + 5
                while bool(select.select([], [inside], [], .05)[1]) != writable:
                    require(monotonic() < end, "terminal key")

            live = party.Server(proc, NAMES, {A, B})
            secrets.update(live.seen)
            live.login(A)
            b = live.login(B)
            page, code = forgot(live, A), issued(live)
            key(b"\x13", False)
            with party.guard(save):
                require(forgot(live, A) == page == forgot(live, "Nobody"), "one answer")
                b.page(b.request("/"))
                # The host never saw a newer code, so this one still counts.
                told(live.submit("/reset-password", name=A, code=code, password="short", confirm="short"), 400, SHORT)
            key(b"\x11", True)
            # Nothing was kept for later. The next line belongs to the next request.
            forgot(live, A)
            code, new = issued(live), fresh()
            told(live.submit("/reset-password", name=A, code=code, password=new, confirm=new), 200, RESET, "status")
            proc.stdout.close()
            require(proc.wait(timeout=5) == -signal.SIGHUP, "closed window")
        with server(app, save, ("party",)) as live:
            secrets.update(live.seen)
            require(live.registered == {A, B}, "accounts after the window closed")
            play(live, A, new)


def absent(app):
    """Nobody has to be signed in when the wheel stops. Two players win or lose after every session has ended."""
    with fixture() as save, casino.clock("live"), server(app, save) as live:
        secrets.update(live.seen)
        a, b, c = casino.begin(live)
        casino.bet(a, casino.RED, 100)
        casino.bet(b, casino.BLACK, 100)
        for client in (a, c):
            expect(client.request("/logout", client.fields()), 200)
        new = fresh()
        told(b.request("/play/password", dict(csrf=b.csrf, current=party.PASSWORD, password=new, confirm=new),
                       timeout=party.SLOW), 200, UPDATED, "status")
        for client in (a, b, c):
            expect(client.request("/"), 403)
        state = casino.files(save)
        stop = casino.record(state[casino.ALDER])[0]["begun"] + 60_000
        require(time()*1000 < stop, "sessions ended before the payment")
        paid = state | {name: casino.settled(state[name]) for name in (casino.ALDER, casino.BRIAR)}
        while casino.files(save) != paid:
            require(time()*1000 < stop + 10_000, "payment without a session")
            sleep(.2)
        require(time()*1000 >= stop, "not before the wheel stopped")
        live.login(A, a.rev)
        play(live, B, new, b.rev)


def storage(app):
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            a = live.login(A)
            file = save.with_name("accounts.save")
            one = file.read_bytes()
            live.login(C)
        good = file.read_bytes()
        require(file.stat().st_mode & 0o777 == 0o600, "private file")
        damage = [good[:-1], good+b"\0", b"", good[:12]]
        # Magic, creation time, count, name, flag, no rounds and one too many.
        for at, raw in ((3, b"2"), (4, bytes([good[4] ^ 1])), (12, b"\2"), (14, b"a"), (19, b"\2"), (19, b"\0"),
                        (20, b"\0"*4), (20, pack("<I", ROUNDS+1))):
            damage.append(good[:at] + raw + good[at+len(raw):])
        for raw in damage:
            require(raw != good, "different file")
            file.write_bytes(raw)
            party.refused(app, save, ("party",))
        file.write_bytes(good)
        with server(app, save, ("party",)) as live:
            secrets.update(live.seen)
            b, a = live.login(B), live.login(A)
            # An older valid copy appears while the game runs. It must win, and the game stops.
            file.write_bytes(one)
            new = fresh()
            expect(a.request("/play/password", dict(csrf=a.csrf, current=party.PASSWORD, password=new, confirm=new),
                             timeout=party.SLOW), 503)
            require(live.proc.wait(timeout=5) == 1 and file.read_bytes() == one, "stopped without a write")
        with server(app, save, ("party",)) as live:
            require(live.registered == {A}, "accounts of the restored file")
    with fixture() as save:
        # Passwords without their group cannot start a new one.
        save.with_name("accounts.save").write_bytes(good)
        party.refused(app, save)
    return len(damage)


def interrupted(live, save):
    """Race the registration write, whether or not the exchange has already happened."""
    file = save.with_name("accounts.save")
    old = file.read_bytes()
    end = monotonic() + party.SLOW
    while monotonic() < end:
        if any(n.startswith(".realm.save.tmp.") for n in os.listdir(save.parent)) or file.read_bytes() != old:
            live.proc.kill()
            live.proc.wait(timeout=5)
            return
    raise AssertionError("no write to interrupt")


def crashes(app):
    """After a crash the account opens with the old or the new password, never with both or none.

    Return the number of moments at which the game died, before and after the exchange of the file."""
    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            live.login(A)
            form = dict(name=B, code=live.codes[B], password=party.PASSWORD, confirm=party.PASSWORD)
            party.frame(live.port, "/register", form, abandon=True)
            interrupted(live, save)
        with server(app, save, ("party",)) as live:
            secrets.update(live.seen)
            # The account exists, or there is a new invitation for it.
            live.login(B)
        file, current, seen = save.with_name("accounts.save"), party.PASSWORD, set()
        with controlled(app[0]) as (command, hand):
            hand.clock(party.NOW)
            for wrote in (0, 1):
                with server((command, app[1]), save, ("party",)) as live:
                    secrets.update(live.seen)
                    a, before, new = play(live, A, current), file.read_bytes(), fresh()
                    with hand.replacing(live.proc, wrote):
                        a.request("/play/password", dict(csrf=a.csrf, current=current, password=new, confirm=new), abandon=True)
                record = stored(save)[A]
                changed = opens(record, new)
                require(changed == wrote and opens(record, current) != changed, "only the expected password")
                require(changed or file.read_bytes() == before, "old file or new password")
                seen.add(changed)
                current = new if changed else current
        require(len(seen) == 2, "a crash before and after the exchange")
        with server(app, save, ("party",)) as live:
            secrets.update(live.seen)
            play(live, A, current)
            live.login(B)
        return len(seen)


def settings(app):
    chosen = dict(explore=250, rest=50, batch=1, health=0, confirm=5, forge=0, **dict.fromkeys(SWITCHES, 0))

    def shown(client):
        page = client.page(client.request("/settings"))
        picks = re.findall(r'<select name="(\w+)".*?<option value="(\d+)" selected>', page.html, re.S)
        require(client.base+"/settings/account" in page.links, "settings tabs")
        return {"explore": int(page.values(client.base+"/play/settings", "explore")[0]), **{k: int(v) for k, v in picks}}

    with fixture() as save:
        with server(app, save) as live:
            secrets.update(live.seen)
            a, b = live.login(A), live.login(B)
            file = member(save, A)
            birth = file.read_bytes()
            require(shown(a) == DEFAULTS, "original defaults")
            with party.guard(save):
                for bad in (dict(explore=255), dict(explore=90), dict(explore=2510), dict(rest=0), dict(rest=60),
                            dict(batch=2), dict(health=2), dict(confirm=6), dict(forge=6), dict(explore="x"), *({key: 2} for key in SWITCHES)):
                    expect(a.request("/play/settings", a.fields(1, **{**DEFAULTS, **bad})), 400, "INVALID_FORM")
                expect(a.request("/play/settings", a.fields(1, explore=100)), 400, "INVALID_FORM")
            reply = a.request("/play/settings", a.fields(1, **chosen))
            a.rev = 2
            a.page(reply, saved=True)
            raw = file.read_bytes()
            require(split_outer(raw, 36)[1].startswith(b"PR36 16 4 250 5 50 6 1 7 0 8 5 10 0 11 0 12 0 13 0 14 0 15 0 16 0 17 0 18 0 19 0 20 0 ") and shown(a) == chosen, "saved settings")
            with party.guard(save):
                expect(a.request("/play/settings", a.fields(1, **DEFAULTS)), 409, "STALE_FORM")
            require(shown(b) == DEFAULTS, "personal settings")
        with server(app, save, ("party",)) as live:
            a = live.login(A, 2)
            require(shown(a) == chosen and file.read_bytes() == raw, "settings after a restart")
            reply = a.request("/play/settings", a.fields(2, **DEFAULTS))
            a.rev = 3
            a.page(reply, saved=True)
            require(shown(a) == DEFAULTS and not split_outer(file.read_bytes(), 36)[1].startswith(b"PR36 "), "no record for defaults")
            require(len(birth) == len(file.read_bytes()), "only the revision differs")


def silent(saves, log):
    """No reply, no file and no error holds a password, a code or a cookie."""
    needles = [s.encode() for s in secrets if len(s) >= 12]
    for status, headers, body in replies:
        head = "\n".join(f"{k}: {v}" for k, v in headers.items() if k != "Set-Cookie").encode()
        require(not any(n in body or n in head for n in needles), "private reply")
    for raw in [*saves, log]:
        require(not any(n in raw for n in needles), "private save")
    # Fixed codes and sentences. Every secret has digits.
    require(re.fullmatch(rb"(PocketRealm stopped\. [A-Za-z_ ]+\n)+", log), "only reasons on the error output")
    return len(needles)


def run(binary, assets):
    app = binary.resolve(), assets.resolve()
    files = []
    keep = party.snapshot

    def snapshot(save, *, polling=False):
        found = keep(save, polling=polling)
        files.extend(entry[2] for entry in found.values())
        return found

    party.frame, party.snapshot = frame, snapshot
    with TemporaryFile() as party.ERRORS:
        registration(app)
        guessing(app)
        sessions(app)
        change(app)
        recovery(app)
        unseen(app)
        paused(app)
        damaged = storage(app)
        settings(app)
        counts = dict(replies=len(replies), saves=len(files))
        # How often these two look at the files is up to chance, so nothing after this is counted.
        absent(app)
        moments = crashes(app)
        party.ERRORS.seek(0)
        searched = silent(files, party.ERRORS.read())
    return dict(players=len(NAMES), damagedFiles=damaged, crashMoments=moments, **counts,
                secretsSearched=searched > 60)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: account_restart.py BINARY ASSETS")
    try:
        print(canonical(run(Path(sys.argv[1]), Path(sys.argv[2]))))
    except Exception as exc:
        # An exception may quote a request. Report only where it happened.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit("account_restart failed at lines " + ", ".join(lines))
