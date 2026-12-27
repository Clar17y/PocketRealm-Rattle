"""Casino rounds in private Linux games. Run with python3 -B casino_restart.py BINARY ASSETS.

The expected numbers and payments are worked out here, from the saved word and
the numbers of each place. Only counts reach the summary. Saves, words, forms
and pages stay private.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import re
from struct import pack, unpack
import sys
from threading import Barrier
from time import monotonic, sleep, time
from unittest.mock import patch as replaced

import friend_restart as party
import rotations_restart as rotations
from boss_restart import start
from boss_saves import fought, news as boss_news, scheduled
from build_restart import player, split_outer
from chat_records import announcements
from compare import canonical, instance, request
from friend_restart import A, B, C, NAMES, PARTY, expect, fixture, require
from hunt_restart import patch
from lifecycle import NOW
from test_board import lit

TABLE = "casino.save"
ALDER, BRIAR, CEDAR = MEMBERS = tuple(f"member-P{i:02}.save" for i in (1, 2, 3))
EXCHANGE, BET, TRAVEL = "/play/casino-exchange", "/play/casino-bet", "/play/travel"
GOLD = 21
# A save adds this to the word, so that every word has ten digits.
WIDE = 2**32
LIMIT = 65_536
REDS = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
WHEEL = set(range(1, 37))
# Place, winning numbers and multiple of the stake.
RED, BLACK, DOZEN, COLUMN, CORNER, PAIR = 37, 38, 41, 44, 47, 69
WINS = {n: ({n}, 36) for n in range(37)} | {
    RED: (REDS, 2), BLACK: (WHEEL - REDS, 2), 39: (set(range(1, 37, 2)), 2), 40: (set(range(2, 37, 2)), 2),
    DOZEN: (set(range(1, 13)), 3), COLUMN: (set(range(1, 37, 3)), 3), CORNER: ({1, 2, 4, 5}, 9), PAIR: ({0, 1}, 18)}


def lands(word):
    return word * 37 >> 32


def promised(text):
    """The winning numbers that a button or a finished bet names."""
    groups = {"Red": REDS, "Black": WHEEL - REDS, "Odd": set(range(1, 37, 2)), "Even": set(range(2, 37, 2)),
              "1st 12": set(range(1, 13)), "2nd 12": set(range(13, 25)), "3rd 12": set(range(25, 37))}
    if text in groups:
        return groups[text]
    n = [int(x) for x in re.findall(r"\d+", text)]
    return set(range(n[0], 37, 3)) if text.startswith("Col") else set(n)


def pays(bet, n):
    numbers, multiple = WINS[bet[0]]
    return multiple * bet[1] if n in numbers else 0


def table(raw):
    magic, created, number, started, word = unpack("<4sQIQI", raw[:28])
    require(magic == b"PRC1" and created == NOW, "table header")
    return number, started, word, list(raw[28:])


def tabled(number, started, word, results, created=NOW):
    return pack("<4sQIQI", b"PRC1", created, number, started, word) + bytes(results)


KEYS = ("exchanges", "exchanged", "placed", "wagered", "paid", "peak", "round", "begun", "word")


def record(raw):
    """The casino part of a save as a dict, and the save without it."""
    newer, inner = split_outer(raw, 32)
    if not inner.startswith(b"PR32 "):
        return dict.fromkeys(KEYS, 0) | dict(bets=[], past=[], results=None), raw
    words = inner.split(b" ")
    x = iter(words[1:])
    r = {key: int(next(x)) for key in KEYS}
    r["word"] -= WIDE
    r["bets"] = [(int(next(x)), int(next(x))) for _ in range(int(next(x)))]
    r["past"] = [tuple(int(next(x)) for _ in range(4)) for _ in range(int(next(x)))]
    count = int(next(x))
    r["results"] = [int(next(x)) for _ in range(count-1)] if count else None
    return r, newer + b" ".join(x)


def recorded(r, rest):
    x = [r[key] + WIDE*(key == "word") for key in KEYS] + [len(r["bets"])] + [n for bet in r["bets"] for n in bet]
    x += [len(r["past"])] + [n for row in r["past"] for n in row]
    x += [0] if r["results"] is None else [len(r["results"])+1, *r["results"]]
    newer, rest = split_outer(rest, 32)
    return newer + b"PR32 " + " ".join(map(str, x)).encode() + b" " + rest


def goals(raw):
    """The unlocked casino achievements of a save with their time and whether they are claimed."""
    x = iter([int(n) for n in raw.split(b"PR24 ", 1)[1].split(b" ")[:400] if n.isdigit()])
    for _ in range(12):
        next(x)
    for _ in range(2*next(x)):
        next(x)
    found = [(next(x), next(x), next(x)) for _ in range(next(x))]
    return {number: (at, claimed) for number, at, claimed in found if 121 <= number <= 130}


def quests(raw):
    """Tokens and the four quests of a save. A quest has number, kind, level, target, progress and reward first."""
    x = [int(n) for n in raw.split(b"PR22 ", 1)[1].split(b" ")[:53]]
    return x[4], [x[13+10*i:23+10*i] for i in range(4)]


def purse(raw):
    return int(player(raw)[1].split()[1+GOLD])


def settled(raw):
    """The exact file after the payment, or the same bytes if nothing is due."""
    r, rest = record(raw)
    if not r["bets"]:
        return raw
    n = lands(r["word"])
    won = sum(pays(bet, n) for bet in r["bets"])
    gold = purse(raw) + won
    r["past"] = ([(r["round"], n, *bet) for bet in reversed(r["bets"])] + r["past"])[:50]
    r["paid"] += won
    r["peak"] = max(r["peak"], gold) if won else r["peak"]
    r["bets"] = []
    outer, base = player(rest)
    return recorded(r, outer + patch(base, {GOLD: gold}))


@contextmanager
def clock(value):
    with replaced.object(party, "NOW", value):
        yield


def entries(save):
    # A start may bring a world boss, depending on its clock. That changes no character.
    # On a real clock the desk of the host writes once a minute how long the answers took.
    return {path.name: info for path, info in party.saves(save).items() if path.name not in ("encounters.save", "operations.save")}


@contextmanager
def writes(save, *names):
    before = entries(save)
    yield
    after = entries(save)
    require({k for k in before.keys() | after.keys() if before.get(k) != after.get(k)} == set(names), "exact writes")


def files(save):
    return {name: info[2] for name, info in entries(save).items()}


@contextmanager
def root(records):
    with fixture() as save:
        for name, raw in records.items():
            save.with_name(name).write_bytes(raw)
        # Sign-in has its own driver. Here it only has to be quick.
        save.with_name("accounts.save").write_bytes(party.enrolled(records[save.name]))
        yield save


def accepted(client, path, **values):
    if path == BET:
        values.setdefault("spin", 1)
    html = expect(client.request(path, client.fields(client.rev, **values)), 200).decode()
    client.rev += 1
    require('role="status">Saved' in html and f'name="rev" value="{client.rev}"' in html, "receipt and next revision")
    return html


def exchange(client, turns):
    return accepted(client, EXCHANGE, turns=turns)


def bet(client, place, amount, spin=1):
    return accepted(client, BET, spin=spin, place=place, amount=amount)


def denied(client, status, code, path, rev=None, **values):
    if path == BET:
        values.setdefault("spin", 1)
    expect(client.request(path, client.fields(client.rev if rev is None else rev, **values)), status, code)


def see(client, page="/casino"):
    return expect(client.request(page), 200).decode()


def news(html):
    """The messages at the table, without what follows them."""
    return html.split('<div id="news">')[1].split("<section", 1)[0]


def chips(html):
    """Where chips lie on each button, the player's own, those of others and the written number."""
    found = {}
    for place, rest in re.findall(r'name="place" value="(\d+)" required><span>[^<]*</span>(.*?)</label>', html):
        for side, pile, count in re.findall(r'<b class="chips([^"]*)" aria-hidden="true">((?:<i[^>]*></i>)*)(?:<u>x(\d+)</u>)?</b>', rest):
            found.setdefault(int(place), []).append((side, pile.count("<i>"), pile.count('<i class="other">'), int(count or 0)))
    return found


def piled(own, others, numbers):
    """The same from the saved bets and the numbers that each place names."""
    found = {}
    for place in sorted({place for place, _ in own+others}):
        mine, every = (sum(p == place for p, _ in bets) for bets in (own, own+others))
        n, button, side = sorted(numbers[place]), place, ""
        if place >= CORNER:
            button = n[0] or n[1]
            side = " corner" if len(n) == 4 else " above" if not n[0] else " beside" if n[1] == n[0]+1 else " below"
        found.setdefault(button, []).append((side, min(mine, 3), min(every, 3)-min(mine, 3), every if every > 3 else 0))
    return found


def begin(live, turns=2_000):
    """All three are in town and have gold. Nobody has placed a bet."""
    clients = [live.login(name) for name in NAMES]
    for client in clients:
        for path, values in ((EXCHANGE, dict(turns=1)), (BET, dict(spin=1, place=1, amount=1)),
                             (BET, dict(spin=1, place=1, amount=1_001)), (BET, dict(spin=1, place=129, amount=1))):
            denied(client, 403, "NOT_IN_TOWN", path, **values)
        denied(client, 400, "INVALID_BET", BET, place=1, amount=0)
        expect(client.request(TRAVEL, client.fields(client.rev, destination=0)), 200)
        client.rev += 1
        exchange(client, turns)
    return clients


def refusals(save, a, b):
    with writes(save):
        for turns, code in ((0, "INVALID_TURNS"), (95_041, "INSUFFICIENT_TURNS")):
            denied(a, 400, code, EXCHANGE, turns=turns)
        for place, amount in ((129, 1), (37, 0), (37, 1001)):
            denied(a, 400, "INVALID_BET", BET, place=place, amount=amount)
        for form in (dict(place=1), dict(place=1, amount="1.5"), dict(place="red", amount=1), dict(place=1, amount=1, word=7)):
            denied(a, 400, "INVALID_FORM", BET, **form)
        for rev in (a.rev-1, a.rev+1):
            denied(a, 409, "STALE_FORM", BET, rev=rev, place=1, amount=1)
        good = a.fields(a.rev, spin=1, place=1, amount=1)
        expect(a.request(BET, dict(good, player=B)), 400, "WRONG_CHARACTER")
        expect(a.request(BET, dict(good, csrf=b.csrf)), 403)
        expect(party.frame(a.port, a.base+BET, good, cookie=b.cookie), 403)
        expect(a.request(BET), 404, "NOT_A_PAGE")


def opening(app):
    """The first bet of three players, up to one that everybody sees. Returns the folder in play."""
    with fixture() as save, party.server(app, save) as live:
        a, b, c = begin(live)
        refusals(save, a, b)
        require('data-phase="0"' in see(a) and TABLE not in files(save), "idle table")
        first = a.fields(a.rev, spin=1, place=RED, amount=100)
        with writes(save, TABLE, ALDER):
            html = bet(a, RED, 100)
        # The page loads again when the wheel stops, not when betting closes. The amount stays.
        require('http-equiv="refresh" content="60;' in html and '<fieldset class="board">' in html
                and html.count('max="1000" value="100" required>') == 3, "a choice is not lost")
        opened = files(save)[TABLE]
        with writes(save):
            expect(a.request(BET, first), 409, "STALE_FORM")
        with writes(save, ALDER):
            bet(a, BLACK, 100)
        for place, amount in ((0, 10), (DOZEN, 30), (CORNER, 7)):
            with writes(save, BRIAR):
                bet(b, place, amount)
        state = files(save)
        number, started, word, results = table(state[TABLE])
        require((number, started, results) == (1, NOW, []) and state[TABLE] == opened, "one round")
        for name, gold, bets in ((ALDER, 1_800, [(RED, 100), (BLACK, 100)]), (BRIAR, 1_953, [(0, 10), (DOZEN, 30), (CORNER, 7)])):
            r, _ = record(state[name])
            require(purse(state[name]) == gold and r["bets"] == bets and r["wagered"] == 2_000-gold
                    and (r["round"], r["begun"], r["word"]) == (1, NOW, word), "stake and copy of the round")
        with writes(save):
            for client in (a, b, c):
                html = see(client)
                require("Live Bets (5)" in html and 'data-phase="1"' in html and "data-number" not in html, "shared table")
                require((f"<bdi>{A}</bdi>" in html) == (client is not a), "names")
        for i in range(10):
            bet(a, i, 1)
        with writes(save):
            denied(a, 400, "BET_LIMIT", BET, place=1, amount=1)
        return state


def pages(app, state, moment):
    """Everything three players can read or be refused at that moment, without the random parts of the address."""
    seen = []
    with root(state) as save, clock(NOW+moment), writes(save), party.server(app, save, ("party",)) as live:
        for name, rev in zip(NAMES, (5, 6, 3)):
            client = live.login(name, rev)
            for path in ("/", "/casino", "/character", "/achievements", "/quests", "/leaderboard", "/friends", "/mail",
                         "/bosses", "/log", "/api/v1/turns", "/api/v1/hp", "/casino/wait", "/casino/", "/casino?word=1", "/casino.save"):
                seen.append(client.request(path))
            for form in (dict(place=1), dict(place=129, amount=1), dict(place=1, amount=5_000)):
                seen.append(client.request(BET, client.fields(rev, spin=1, **form)))
            if moment >= 50_000:
                seen.append(client.request(BET, client.fields(rev, spin=1, place=1, amount=1)))
                expect(seen[-1], 400, "BETTING_CLOSED")
    return [(status, re.sub(rb"[0-9a-f]{32,64}", b"", body)) for status, _, body in seen]


def reworded(state, word):
    """The same folder with another word for the current round."""
    number, started, _, results = table(state[TABLE])
    result = state | {TABLE: tabled(number, started, word, results)}
    for name in MEMBERS:
        r, rest = record(state[name])
        if r["round"] == number:
            result[name] = recorded(r | dict(word=word), rest)
    return result


def silence(app, state):
    """Two folders with different numbers look the same until the wheel stops."""
    word = table(state[TABLE])[2]
    other = reworded(state, word ^ 1 << 31)
    require(lands(word) != lands(word ^ 1 << 31), "different numbers")
    compared = 0
    for moment in (1, 49_999, 50_000, 59_999):
        x, y = pages(app, state, moment), pages(app, other, moment)
        require(x == y, "a page depends on the coming number")
        compared += len(x)
    return compared


def payment(app, state):
    after = {name: settled(raw) if name in MEMBERS else raw for name, raw in state.items()}
    word = table(state[TABLE])[2]
    n = lands(word)
    # Whatever is interrupted, the next start completes the same payments.
    for done in ((), (ALDER,), (BRIAR,), (ALDER, BRIAR)):
        with root(state | {name: after[name] for name in done}) as save:
            with clock(NOW+60_000):
                left = {ALDER, BRIAR} - set(done)
                with writes(save, *left), party.server(app, save, ("party",)) as live:
                    require(files(save) == after, "exact payments")
                    a, c = live.login(A, 5), live.login(C, 3)
                    html = see(a)
                    require(f'data-number="{n}"' in html and 'data-phase="3"' in html and see(c).count(f"<bdi>{A}</bdi>") == 2, "result")
                    require("1 red" in html if n in REDS else ("1 green" if n == 0 else "1 black") in html, "history")
                    require('<fieldset class="board" disabled>' in html and "refresh" in html, "no choice before the next round")
                    denied(a, 400, "BETTING_CLOSED", BET, place=1, amount=1)
            with writes(save), clock(NOW+3_600_000), party.server(app, save, ("party",)) as live:
                require("Spin #1" in see(live.login(B, 6)), "paid once")
    with root(state) as save, clock(NOW+65_000), party.server(app, save, ("party",)) as live:
        c = live.login(C, 3)
        with writes(save, TABLE, CEDAR):
            bet(c, PAIR, 20, spin=2)
        state = files(save)
        number, started, fresh, results = table(state[TABLE])
        require((number, started, results) == (2, NOW+65_000, [n]), "second round")
        require({name: state[name] for name in (ALDER, BRIAR)} == {name: after[name] for name in (ALDER, BRIAR)}, "others kept")
    return state


def everywhere(app):
    """Every button once. The payment and the history must match its text, not its hidden number."""
    won = 0
    with fixture() as save:
        with party.server(app, save) as live:
            begin(live, 10_000)
        revs = [3, 3, 3]
        for turn, n in enumerate((0, 1, 17, 36)):
            at = NOW + turn*65_000
            with clock(at), party.server(app, save, ("party",)) as live:
                clients = [live.login(name, rev) for name, rev in zip(NAMES, revs)]
                texts = re.findall(r'name="place" value="(\d+)" required><span>([^<]*)</span>', see(clients[0]))
                buttons = {int(place): promised(text) for place, text in texts}
                require(len(texts) == 129 and sorted(buttons) == list(range(129))
                        and len({frozenset(numbers) for numbers in buttons.values()}) == 129, "129 different buttons")
                for i, client in enumerate(clients):
                    for place in range(129)[36*turn+12*i:36*turn+12*i+12]:
                        bet(client, place, 100 + place, spin=turn+1)
                revs = [client.rev for client in clients]
            state = reworded(files(save), (n * 2**32 + 36) // 37)
            for name in (TABLE, *MEMBERS):
                save.with_name(name).write_bytes(state[name])
            with replaced.dict(WINS, {place: (numbers, 36 // len(numbers)) for place, numbers in buttons.items()}):
                after = {name: settled(state[name]) for name in MEMBERS}
                with clock(at+60_000), party.server(app, save, ("party",)) as live:
                    # A restart can also spawn a boss. Both notices are independent of the wheel.
                    require(files(save) == state | after | announcements(scheduled(save)), "payments as the buttons say")
                    for name, member, rev in zip(NAMES, MEMBERS, revs):
                        html = see(live.login(name, rev))
                        rows = re.findall(r"<li>([^<·]*) · ([\d,]+) g · <strong>([+-][\d,]+) g</strong> <small>Spin #(\d+): (\d+) ", html)
                        shown = [(promised(text), stake, net) for text, stake, net, spin, number in rows if (spin, number) == (str(turn+1), str(n))]
                        bets = record(state[member])[0]["bets"][::-1]
                        require(shown == [(buttons[place], f"{stake:,}", f"{pays((place, stake), n)-stake:+,}") for place, stake in bets], "history")
                        require(f"<strong>{purse(after[member]):,} gold</strong>" in html, "balance")
                        won += sum(pays(bet, n) != 0 for bet in bets)
    return won


def shared(app):
    """What lies on the table, the buttons with an amount and the page that waits."""
    def stakes(html):
        rows = [re.findall(r'<button name="stake" value="(\d+)"( disabled)?>Bet (\d+)</button>', form) for form in html.split('/play/casino-bet#news"')[1:]]
        require(len(rows) == 3 and rows[0] == rows[1] == rows[2] and all(value == text for value, _, text in rows[0]), "the same buttons in each form")
        return [int(value) for value, off, _ in rows[0] if not off]

    def plain(html):
        return re.sub(r"[0-9a-f]{32,64}", "", html)

    def look(clients, seconds):
        """Both pages of every player, with the time until they load again."""
        with writes(save):
            state = files(save)
            bets = {name: record(state[name])[0]["bets"] or [row[2:] for row in reversed(record(state[name])[0]["past"])] for name in MEMBERS}
            for client, name in zip(clients, MEMBERS):
                html, waits = see(client), see(client, "/casino/wait")
                tags = [re.findall(r'<meta http-equiv="refresh" content="([^"]*)">', page) for page in (html, waits)]
                others = [bet for other in MEMBERS if other != name for bet in bets[other]]
                require(chips(html) == chips(waits) == (piled(bets[name], others, numbers) if seconds else {}), "chips")
                require((f'href="{client.base}/casino/wait"' in html) == (not seconds), "a page for waiting")
                if seconds:
                    require(tags == [[f"{seconds};url=casino"], [f"{seconds};url=wait"]], "reload at the next step")
                    require(plain(html) == plain(waits).replace("url=wait", "url=casino"), "the ordinary table")
                    continue
                require(tags == [[], ["5;url=wait"]], "a choice is not lost")
                active = [tag for tag in re.findall(r"<(?:button|input|select|textarea)[^>]*>", waits.split('class="casino-page"')[1])
                          if "disabled" not in tag and 'type="hidden"' not in tag and 'type="radio"' not in tag]
                require(not active and '<fieldset class="board">' not in waits and 'id="exchange"' not in waits, "nothing to lose while it waits")
        return 2*len(clients)

    with fixture() as save:
        with party.server(app, save) as live:
            clients = a, b, c = begin(live, 160)
            html = see(a)
            numbers = {int(place): promised(text) for place, text in re.findall(r'name="place" value="(\d+)" required><span>([^<]*)</span>', html)}
            spots = {tuple(sorted(n)): place for place, n in numbers.items() if place >= CORNER}
            # What lights up under a group is what the group pays for.
            colors = {f".{name}": {int(n) for color, n in re.findall(r'<label class="(\w+)[^"]*"><input[^>]*><span>(\d+)</span>', html) if color == name}
                      for name in ("red", "black")}
            groups = {place: numbers[place] for place in range(RED, CORNER)}
            for rules in lit((app[1]/"style.css").read_text(encoding="utf-8")):
                require({place: colors[rule] if isinstance(rule, str) else rule for place, rule in rules.items()} == groups, "lit numbers")
            views = look(clients, 0)
            require(stakes(html) == [10, 50, 100], "the original amounts")
            with writes(save, TABLE, CEDAR):
                html = accepted(c, BET, place=RED, amount=7, stake=100)
            require("Saved · Bet 100 gold on Red</div>" in news(html) and stakes(html) == [10, 50, 60], "the button counts")
            with writes(save):
                for stake, code in ((100, "NOT_ENOUGH_GOLD"), (0, "INVALID_BET"), (1_001, "INVALID_BET"), ("", "INVALID_FORM"), ("1.5", "INVALID_FORM")):
                    denied(c, 400, code, BET, place=RED, amount=7, stake=stake)
            require('href="#exchange"' not in html, "still some gold")
            html = accepted(c, BET, place=17, amount=1_000, stake=60)
            require(stakes(html) == [] and html.count("<button disabled>Not enough gold</button>") == 3 and 'href="#exchange"' in html
                    and record(files(save)[CEDAR])[0]["bets"] == [(RED, 100), (17, 60)], "everything is on the table")
            # One, two, three and more chips, of one player and of several.
            for client, places in ((a, (0, 17, 17, RED, 20, 20, 20, 20, spots[17, 18], spots[0, 2], spots[1, 2, 4, 5], spots[17, 20])),
                                   (b, (0, 0, RED, RED, DOZEN, COLUMN, 40, spots[17, 18], spots[1, 2, 4, 5], spots[2, 5], spots[2, 5]))):
                for place in places:
                    bet(client, place, 1)
            views += look(clients, 60)
        # Everything stays until the next round can start.
        for moment, seconds in ((49_999, 11), (50_000, 10), (59_999, 1), (60_000, 5), (64_999, 1), (65_000, 0)):
            with clock(NOW+moment), party.server(app, save, ("party",)) as live:
                views += look([live.login(name, rev) for name, rev in zip(NAMES, (15, 14, 5))], seconds)
    return views


def interrupted(app):
    """The table reached the disk and the bet did not."""
    with fixture() as save:
        with party.server(app, save) as live:
            a, _, _ = begin(live)
            before = files(save)
            bet(a, RED, 50)
            after = files(save)
    with root(before | {TABLE: after[TABLE]}) as save, clock(NOW+1_000):
        with writes(save), party.server(app, save, ("party",)) as live:
            require("Live Bets (0)" in see(live.login(A, 3)), "round without bets")
        with party.server(app, save, ("party",)) as live:
            with writes(save, ALDER):
                bet(live.login(A, 3), RED, 50)
        require(files(save) == after, "the same bet as without the interruption")
    with root(before | {ALDER: after[ALDER]}) as save:
        party.refused(app, save, ("party",))


def retries(app):
    with fixture() as save, party.server(app, save) as live:
        a, b, _ = begin(live)
        form = a.fields(a.rev, spin=1, place=RED, amount=50)
        before = files(save)[ALDER]
        a.request(BET, form, abandon=True)
        deadline = monotonic()+5
        while files(save)[ALDER] == before:
            require(monotonic() < deadline, "lost reply")
            sleep(.01)
        with writes(save):
            expect(a.request(BET, form), 409, "STALE_FORM")
        require(purse(files(save)[ALDER]) == 1_950, "one stake")
    with fixture() as save, party.server(app, save) as live:
        a, b, _ = begin(live)
        start = Barrier(4, timeout=5)

        def submit(client):
            start.wait()
            return client.request(BET, client.fields(3, spin=1, place=RED, amount=50))[0]

        with ThreadPoolExecutor(4) as workers:
            require(sorted(workers.map(submit, (a, a, b, b))) == [200, 200, 409, 409], "one bet each")
        state = files(save)
        require(table(state[TABLE])[0] == 1 and all(record(state[name])[0]["round"] == 1 for name in (ALDER, BRIAR)), "one table")


def damaged(app, state):
    number, started, word, results = table(state[TABLE])
    raw = state[TABLE]
    r, rest = record(state[CEDAR])
    alder, tail = record(settled(state[ALDER]))
    bad = [{k: v for k, v in state.items() if k != TABLE}]
    for value in (raw[:-1], raw+b"\0", raw[:20], b"X"+raw[1:], tabled(number, started, word, results, NOW+1),
                  tabled(number+1, started, word, results), tabled(number, started+1, word, results),
                  tabled(number, started, word ^ 1, results), tabled(number, started, word, [37]),
                  tabled(number, started, word, [(results[0]+1) % 37]), tabled(1, NOW, word, []),
                  tabled(number+1, started+64_999, word, [lands(word), *results])):
        bad.append(state | {TABLE: value})
    for change in (dict(word=word ^ 1), dict(word=word-WIDE), dict(word=word+WIDE), dict(begun=started+1), dict(results=results), dict(wagered=21), dict(paid=1),
                   dict(bets=[(PAIR, 1_001)]), dict(peak=0), dict(placed=2)):
        bad.append(state | {CEDAR: recorded(r | change, rest)})
    past = alder["past"]
    for change in (dict(past=past[1:]), dict(past=[(1, (past[0][1]+1) % 37, *past[0][2:]), *past[1:]]), dict(round=2)):
        bad.append(state | {ALDER: recorded(alder | change, tail)})
    # Unchanged folders start at this time, so only their changes are refused.
    for sound in (state, state | {ALDER: recorded(alder, tail)}):
        with root(sound) as save:
            start(app, save, NOW+200_000)
    for folder in bad:
        with root(folder) as save, clock(NOW+200_000):
            party.refused(app, save, ("party",))
    # A member's file is no solo character, whatever its name.
    with fixture() as save:
        save.with_name(f"character-{A}.save").write_bytes(state[ALDER])
        with instance(*app, save.parent, NOW+65_000) as (port, _):
            require(request(port, f"/c/{A}/casino")[0] == 503, "group save refused alone")
    # Nor does the unnamed campaign start without its own table.
    with fixture() as save:
        with instance(*app, save.parent, NOW) as (port, _):
            rev = int(re.search(rb'name="rev" value="(\d+)"', request(port, "/casino")[1])[1])
            for route, values in ((EXCHANGE, dict(turns=500)), (BET, dict(spin=1, place=RED, amount=10))):
                require(request(port, route, dict(rev=rev, **values))[0] == 200, "unnamed campaign")
                rev += 1
        r, rest = record(save.read_bytes())
        require(r["results"] == [], "own table")
        save.write_bytes(recorded(r | dict(results=None), rest))
        party.refused(app, save, ())
    return len(bad)+1


def measured(app):
    """No refusal of a full save depends on the word, however often somebody asks."""
    attempts = 40

    @contextmanager
    def seats(state, *names):
        with root(state) as save, party.server(app, save, ("party",)) as live:
            yield save, *(live.login(name, revs[name]) for name in names)

    with fixture() as save:
        with party.server(app, save) as live:
            a, b, _ = begin(live)
            for path, values in (("/play/template-new", dict(name="Long", **rotations.slot(2, 3, effect="x", then=1))),
                                 ("/play/template-add", dict(id=1, **rotations.slot(2, 1, threshold=5, then=1)))):
                expect(a.request(path, a.fields(a.rev, **values)), 200)
                a.rev += 1
            revs = {A: a.rev, B: b.rev}
        state = files(save)
    with seats(state, A) as (save, a):
        bet(a, 5, 10)
        grow = len(files(save)[ALDER]) - len(state[ALDER])

    def filled(spare):
        """The same campaign with exactly that many free bytes. A letter takes two, another digit one."""
        letters, odd = divmod(LIMIT-spare-len(state[ALDER]), 2)
        raw = state[ALDER].replace(b" 2 3 0 0 78 1 ", b" 2 3 0 0 78" + b"78"*letters + b" 1 ")
        raw = raw.replace(b" 2 1 0 5 - 1 ", b" 2 1 0 50 - 1 ") if odd else raw
        require(len(raw) == LIMIT-spare, "exact size")
        return state | {ALDER: raw}

    with seats(filled(grow-1), A, B) as (save, a, b):
        with writes(save):
            for _ in range(attempts):
                denied(a, 400, "CAMPAIGN_LIMIT", BET, place=5, amount=10)
        bet(b, RED, 10)
        opened = {name: files(save)[name] for name in (TABLE, BRIAR)}
    for _ in range(5):
        with seats(filled(grow), A) as (save, a):
            bet(a, 5, 10)
            require(len(files(save)[ALDER]) == LIMIT, "the last byte")
    # The same at a table that somebody else opened, with a short and with a long word.
    for spare, status in ((grow-1, 400), (grow, 200)):
        seen = []
        for word in (7, 4_000_000_000):
            with seats(reworded(filled(spare) | opened, word), A) as (save, a):
                code, _, body = a.request(BET, a.fields(a.rev, spin=1, place=5, amount=10))
                seen.append((code, re.sub(rb"[0-9a-f]{32,64}", b"", body), len(files(save)[ALDER])))
        require(seen[0] == seen[1] and seen[0][0] == status, "a full save shows something of the word")
    return attempts


def turned_back(app):
    """The clock goes back after everybody has seen the number. No bet on it is taken."""
    with fixture() as save:
        with party.server(app, save) as live:
            a, _, _ = begin(live)
            bet(a, RED, 100)
        with clock(NOW+61_000), party.server(app, save, ("party",)) as live:
            n = int(re.search(r'data-number="(\d+)"', see(live.login(B, 3)))[1])
        # Without the file of the world bosses. If one came, it would refuse an earlier clock for everybody.
        state = files(save)
    moments = (45_000, 1_000, 64_999)
    for moment in moments:
        at = NOW + moment
        # At 45 seconds the startup draw puts the wolf in Deep Forest.
        notices = boss_news(at, fought(1, 2, at)) if moment == 45_000 else []
        with root(state) as save, clock(at), party.server(app, save, ("party",)) as live:
            require(files(save) == state | announcements(notices), "only the scheduled notices at startup")
            with writes(save):
                for name, rev in ((B, 3), (A, 4)):
                    client = live.login(name, rev)
                    denied(client, 400, "BETTING_CLOSED", BET, place=n, amount=1_000)
                    html = see(client)
                    require(f'data-number="{n}"' in html and 'data-phase="3"' in html, "the round stays over")
    with root(state) as save, clock(NOW+65_000), party.server(app, save, ("party",)) as live:
        require('data-phase="1"' in bet(live.login(B, 3), n, 1_000, spin=2) and table(files(save)[TABLE])[0] == 2, "next round")
    return len(moments)


def emptied(app):
    """A full file gives up the sites that every opponent has left, so its round is paid at once."""
    later = NOW + 100*3_600_000
    with fixture() as save:
        with party.server(app, save) as live:
            a = live.login(A)
            expect(a.request("/play/explore", a.fields(a.rev, turns=100, tier=1)), 200)
            a.rev += 1
            require('name="site"' in expect(a.request("/sites"), 200).decode(), "found a site")
        with clock(later), party.server(app, save, ("party",)) as live:
            a, b = live.login(A, a.rev), live.login(B)
            for client in (a, b):
                expect(client.request(TRAVEL, client.fields(client.rev, destination=0)), 200)
                client.rev += 1
                exchange(client, 2_000)
            text = rotations.slot(2, 3, effect="x", then=1)
            expect(a.request("/play/template-new", a.fields(a.rev, name="Long", **text)), 200)
            a.rev += 1
            for _ in range(12):
                bet(a, RED, 10)
            bet(b, RED, 10)
        state = files(save)
        head, tail = state[ALDER].split(b" 2 3 0 0 78 1 ")
        full = head + b" 2 3 0 0 78" + b"78" * ((LIMIT-len(state[ALDER]))//2) + b" 1 " + tail
        paid = settled(full)
        require(len(full) <= LIMIT < len(paid), "no room for the payment")
        save.with_name(ALDER).write_bytes(full)
        with writes(save, ALDER, BRIAR), clock(later+65_000), party.server(app, save, ("party",)) as live:
            after = files(save)
            require(after[BRIAR] == settled(state[BRIAR]), "the others are paid")
            (mine, rest), (due, other) = record(after[ALDER]), record(paid)
            require(mine == due and purse(rest) == purse(other), "paid at once")
            require(player(rest)[0] == player(other)[0] and len(after[ALDER]) <= LIMIT, "only the journal is shorter")
            require("save file is full" not in see(live.login(A, a.rev)), "nothing waits")


def crowded(app):
    """One member's file has no room for the payment. It waits, the others are paid, and room brings it."""
    word = 3_000_000_000

    def seated(name, bets, before=b""):
        r, rest = record(party.campaign(name))
        outer, base = player(rest)
        staked = sum(amount for _, amount in bets)
        r |= dict(exchanges=1, exchanged=2_000, placed=len(bets), wagered=staked, peak=2_000, round=1, begun=NOW, word=word, bets=bets)
        return recorded(r, before + outer + patch(base, {0: 10+len(bets), 17: 0, 18: 1, GOLD: 2_000-staked}))

    def stuffed(size):
        # Two action templates. Each character of their texts takes two bytes.
        texts = ["x" * ((size+i)//12) for i in range(12)]
        rows = [rotations.record(1 + i//6, "Long", *(rotations.slot(2, 3, effect=x, then=1) for x in texts[i:i+6])) for i in (0, 6)]
        return seated(A, [(RED, 10)]*12, rotations.library(3, 2, *rows))

    full = stuffed(31_000 + (LIMIT - len(stuffed(31_000)))//2)
    paid = settled(full)
    require(len(full) <= LIMIT < len(paid), "no room for the payment")
    state = {"realm.save": party.world(), TABLE: tabled(1, NOW, word, []),
             ALDER: full, BRIAR: seated(B, [(RED, 10)]), CEDAR: party.campaign(C)}
    with root(state) as save, clock(NOW+65_000):
        with writes(save, BRIAR), party.server(app, save, ("party",)) as live:
            require(files(save)[BRIAR] == settled(state[BRIAR]), "the others are paid")
            a = live.login(A, 22)
            require("your save file is full" in see(a), "the reason")
            denied(a, 400, "CAMPAIGN_LIMIT", BET, place=RED, amount=10)
        with writes(save, ALDER), party.server(app, save, ("party",)) as live:
            a = live.login(A, 22)
            expect(a.request("/play/template-delete", a.fields(22, id=1)), 200)
            require("your save file is full" not in see(a), "nothing waits any more")
            after, before = files(save)[ALDER], record(paid)[0]
            require(purse(after) == purse(paid) and record(after)[0] == before and not before["bets"], "paid once there is room")
    # Alone, the page says the same, and whatever fits without the payment is still possible.
    r, rest = record(full)
    with fixture() as save:
        path = save.with_name(f"character-{A}.save")
        path.write_bytes(recorded(r | dict(results=[]), rest))
        with instance(*app, save.parent, NOW+65_000) as (port, _):
            def act(route, rev, **values):
                require(request(port, f"/c/{A}{route}", dict(player=A, rev=rev, **values))[0] == 200, "still possible")
                return record(path.read_bytes())[0]

            def full_page():
                return "your save file is full" in request(port, f"/c/{A}/casino")[1].decode()

            require(full_page(), "the reason")
            require(act("/play/template-rename", 22, id=1, name="L")["bets"] and full_page(), "still waiting")
            require(act("/play/template-delete", 23, id=1)["bets"] and not full_page(), "room")
            require(act(EXCHANGE, 24, turns=1)["paid"] == record(paid)[0]["paid"]
                    and purse(path.read_bytes()) == purse(paid)+1, "paid with the next action")


def alone(app):
    """A solo character has its own table and pays with the next action."""
    with fixture() as save:
        path = save.with_name(f"character-{A}.save")
        home = f"/c/{A}"

        def act(port, route, rev, status=200, name=A, **values):
            result = request(port, f"/c/{name}{route}", dict(player=name, rev=rev, **values))
            require(result[0] == status, "solo status")
            return result[1].decode()

        with instance(*app, save.parent, NOW) as (port, _):
            for name in (A, B):
                require(request(port, "/play/create", dict(name=name))[0] == 200, "new character")
                act(port, TRAVEL, 1, name=name, destination=0)
                act(port, EXCHANGE, 2, name=name, turns=500)
            act(port, BET, 3, spin=1, place=RED, amount=100)
            act(port, BET, 4, spin=1, place=BLACK, amount=100)
            act(port, BET, 4, 409, spin=1, place=BLACK, amount=100)
            require('data-phase="0"' in request(port, f"/c/{B}/casino")[1].decode(), "separate tables")
            # Nobody else can start a round here, so there is no page for waiting.
            require("casino/wait" not in request(port, f"/c/{B}/casino")[1].decode() and request(port, home+"/casino/wait")[0] == 404, "alone")
        raw = path.read_bytes()
        r, _ = record(raw)
        require(r["results"] == [] and r["round"] == 1, "own table")
        n = lands(r["word"])
        with instance(*app, save.parent, NOW+59_999) as (port, _), writes(save):
            require("data-number" not in request(port, home+"/casino")[1].decode(), "silent")
            act(port, BET, 5, 400, spin=1, place=1, amount=1)
        with instance(*app, save.parent, NOW+65_000) as (port, _), writes(save):
            html = request(port, home+"/casino")[1].decode()
            require(html.count('name="spin" value="2"') == 3, "all idle forms offer the next spin")
            for extra in ({}, {"stake": 50}):
                refusal = act(port, BET, 5, 409, spin=1, place=RED, amount=1, **extra)
                require("STALE_FORM" in refusal and path.read_bytes() == raw, "an old bet cannot start another spin")
        paid = settled(raw)
        with instance(*app, save.parent, NOW+60_000) as (port, _):
            with writes(save):
                html = request(port, home+"/casino")[1].decode()
                require(f'data-number="{n}"' in html and f"<strong>{purse(paid):,} gold</strong>" in html, "shown before it is saved")
                act(port, BET, 5, 400, spin=1, place=1, amount=1)
            act(port, EXCHANGE, 5, turns=5)
        r, rest = record(path.read_bytes())
        before, _ = record(paid)
        gold = purse(paid)+5
        require(purse(path.read_bytes()) == gold and r["past"] == before["past"] and r["paid"] == before["paid"], "saved with the next action")
        with instance(*app, save.parent, NOW+65_000) as (port, _):
            act(port, BET, 6, spin=2, place=RED, amount=1)
        r, _ = record(path.read_bytes())
        require((r["round"], r["results"]) == (2, [n]), "own history")


def ambitions(app):
    """Achievements, points, titles and quests of solo characters. Every fact is read back from the save."""
    with fixture() as save:
        revs = {}

        def path(name):
            return save.with_name(f"character-{name}.save")

        def act(port, name, route, status=200, **values):
            before = path(name).read_bytes()
            result = request(port, f"/c/{name}{route}", dict(player=name, rev=revs[name], **values))
            require(result[0] == status and (status == 200) == (path(name).read_bytes() != before), "reply and write")
            revs[name] += status == 200
            return result[1].decode()

        def arrive(port, name, **extra):
            require(request(port, "/play/create", dict(name=name, **extra))[0] == 200, "new character")
            revs[name] = 1
            act(port, name, TRAVEL, destination=0)

        needs = {126: 10_000, 127: 100_000, 128: 1_000_000, 129: 100_000, 130: 1_000_000}
        at, exchanged, days = NOW, 0, 0
        while exchanged < 1_000_000:
            with instance(*app, save.parent, at) as (port, _):
                if not days:
                    arrive(port, A, tracking=1)
                turns = int(re.search(rb'name="turns" min="1" max="(\d+)"', request(port, f"/c/{A}/casino")[1])[1])
                act(port, A, EXCHANGE, turns=turns)
            exchanged, days = exchanged+turns, days+1
            require(goals(path(A).read_bytes()).keys() == {number for number, need in needs.items() if exchanged >= need}, "exchange goals")
            at += 95_040_000
        with instance(*app, save.parent, at) as (port, _):
            require("Achievement unlocked" in act(port, A, BET, spin=1, place=RED, amount=1_000), "the first bet")
            for i in range(9):
                require(goals(path(A).read_bytes()).keys() == {121, *needs}, "one below")
                act(port, A, BET, spin=1, place=i, amount=1_000)
            require(goals(path(A).read_bytes()).keys() == {121, 122, *needs}, "10,000 gold wagered")
            for number in (128, 130):
                act(port, A, "/play/achievement-claim", achievement=number)
                act(port, A, "/play/achievement-claim", 400, achievement=number)
                act(port, A, "/play/achievement-title", achievement=number)
            for route in ("/play/achievement-claim", "/play/achievement-title"):
                act(port, A, route, 400, achievement=125)
            require({number for number, row in goals(path(A).read_bytes()).items() if row[1]} == {128, 130}, "claimed once")
            for i in range(60):
                name = f"Hazel{i}"
                arrive(port, name)
                act(port, name, EXCHANGE, turns=500)
                act(port, name, "/play/quest-open")
                row = next((row for row in quests(path(name).read_bytes())[1] if row[1] == 10), None)
                if row:
                    break
            require(row and row[3:5] == [5, 0] and "Gambler" in request(port, f"/c/{name}/quests")[1].decode(), "a quest for five bets")
            for i in range(5):
                act(port, name, "/play/quest-claim", 400, quest=row[0])
                act(port, name, BET, 400, spin=1, place=129, amount=1)
                html = act(port, name, BET, spin=1, place=i, amount=1)
                require(next(r for r in quests(path(name).read_bytes())[1] if r[1] == 10)[4] == i+1, "each accepted bet counts")
                line = f'<a href="/c/{name}/quests">Gambler</a>'
                require((f"Quest complete · {line}" if i == 4 else f"Quest progress · {line} {i+1} / 5") in news(html), "named in the reply")
                require("Gambler" not in request(port, f"/c/{name}/casino")[1].decode(), "and only there")
            tokens = quests(path(name).read_bytes())[0]
            act(port, name, "/play/quest-claim", quest=row[0])
            act(port, name, "/play/quest-claim", 400, quest=row[0])
            require(quests(path(name).read_bytes())[0] == tokens+row[5], "paid once")
    return days


def honored(app):
    """A payment that nobody asked for unlocks a goal and moves the rankings."""
    with fixture() as save:
        with party.server(app, save) as live:
            begin(live)
        raw = save.with_name(ALDER).read_bytes()
        r, rest = record(raw)
        outer, base = player(rest)
        save.with_name(ALDER).write_bytes(recorded(r, outer + patch(base, {GOLD: 150_000})))
        with party.server(app, save, ("party",)) as live:
            a, b, c = (live.login(name, 3) for name in NAMES)
            for place in (RED, BLACK, 0):
                bet(a, place, 100)
            expect(a.request("/play/achievement-start", a.fields(a.rev)), 200)
            bet(b, 5, 10)
        require(goals(files(save)[ALDER]) == {}, "nothing yet")
        with clock(NOW+60_000), party.server(app, save, ("party",)) as live:
            state = files(save)
            require(goals(state[ALDER]) == {129: (NOW+60_000, 0)}, "unlocked when the wheel stopped")
            a, b, c = live.login(A, 7), live.login(B, 4), live.login(C, 3)
            html = see(a)
            require("Achievement unlocked" in html and '/achievements/casino">' in html and "Achievement unlocked" not in see(b), "named at the table")
        with clock(NOW+65_000), party.server(app, save, ("party",)) as live:
            a, b, c = live.login(A, 7), live.login(B, 4), live.login(C, 3)
            bet(c, RED, 10, spin=2)
            totals = [record(state[name])[0] for name in (ALDER, BRIAR)]
            for slug, scores in (("casino_profit", [r["paid"]-r["wagered"] for r in totals]), ("casino_wagered", [r["wagered"] for r in totals])):
                for client in (a, c):
                    html = expect(client.request(f"/leaderboard/{slug}/party/top"), 200).decode()
                    rows = [int(score) for score in re.findall(r'<article data-place="\d+" data-value="(-?\d+)"', html)]
                    require(rows == sorted(scores, reverse=True) and ("Unranked" in html) == (client is c), "only finished bets are ranked")


def unattended(app):
    """A real round on the real clock. Nobody asks for anything when it ends."""
    with fixture() as save, clock("live"), party.server(app, save) as live:
        a, b, _ = begin(live)
        bet(a, RED, 100)
        bet(b, BLACK, 100)
        state = files(save)
        begun = record(state[ALDER])[0]["begun"]
        after = {ALDER: settled(state[ALDER]), BRIAR: settled(state[BRIAR])}
        while time()*1000 < begun+59_000:
            require(files(save) == state, "no write before the end")
            sleep(1)
        deadline = monotonic()+5
        while files(save) != state | after:
            require(monotonic() < deadline, "payment without a request")
            sleep(.1)
        require(time()*1000 >= begun+60_000 and "data-number" in see(a), "after the wheel stopped")


def run(app):
    state = opening(app)
    compared = silence(app, state)
    second = payment(app, state)
    won = everywhere(app)
    views = shared(app)
    interrupted(app)
    retries(app)
    count = damaged(app, second)
    attempts = measured(app)
    steps = turned_back(app)
    emptied(app)
    crowded(app)
    alone(app)
    days = ambitions(app)
    honored(app)
    unattended(app)
    return dict(comparedReplies=compared, damaged=count, interruptedPayments=4, interruptedOpenings=1, lostReplies=1,
                races=1, liveRounds=1, players=len(PARTY)-1, places=129, wonBets=won, fullSaves=3,
                attemptsAtTheLimit=attempts, clockSteps=steps, exchangeDays=days, tableViews=views)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        print(canonical(run(tuple(Path(p).resolve() for p in sys.argv[1:]))))
    except Exception as exc:
        # Messages may contain private bytes.
        tb, lines = exc.__traceback__, []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit(f"casino_restart failed at lines {', '.join(lines)}")
