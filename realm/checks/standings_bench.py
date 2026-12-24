"""Time authenticated Party rankings on Linux with python3 -B standings_bench.py BINARY ASSETS.

Only complete GETs in cycles 5–20 are sampled. The two clients compare the
same committed roster again after a copper gather and after a cold restart.
No private page, form, credential or operator output goes into the report.
"""
from collections import Counter
from dataclasses import astuple, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

import friend_restart as party
from artisan_restart import starter_path
from friend_restart import require
from friends_bench import FIRST, METRICS, credentials, record, sensitive
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary, level


MODES = {"level": "Party level Top 25", "xp": "Party XP Top 25", "me": "Party XP My Rank",
         "friends": "Friends XP Top 25", "peer": "Friend's XP My Rank", "kills": "Party kills (empty)"}
ROOT = "/leaderboard"
MINER, PEER = 27, 28
SLOTS = range(1, 65)
# Permute display names independently of the immutable slot tie-break.
NAMES = tuple(f"Runner_{i*17 % 64:02}" for i in SLOTS)
WORLD = party.world(11, (1, MINER, PEER, 2), (3, 40, MINER, 2), (5, MINER, 4, 2),
                    (7, PEER, 64, 2), (9, 62, MINER, 1), (10, MINER, 64, 3),
                    (11, 63, MINER, 3), names=NAMES)


def profile(slot):
    raw = party.campaign(NAMES[slot-1])
    if slot <= MINER:
        return raw
    # Five low scores to overtake, then eight tied groups above them.
    xp = 1 if slot <= 30 else 2
    if slot > 32:
        xp = 80 + 200*((slot-1) % 8)
    head, base = party.player(raw)
    return head + party.patch(base, {0: 2, 22: xp, 23: 4 + level(xp)})


@dataclass(frozen=True)
class Visit:
    mode: str
    actor: int
    path: str
    summary: tuple
    rows: tuple


def visits(members):
    # Read only the forecast bytes. Project the known graph independently
    # of its encoding, including both block directions and a pending request.
    xp = {i: int(party.player(members[i-1])[1].split()[23]) for i in SLOTS}
    levels = {i: level(n) for i, n in xp.items()}
    visible = [i for i in SLOTS if i not in (63, 64)]

    def board(mode, actor, path, audience, scores):
        order = sorted(audience, key=lambda i: (scores[i], i), reverse=True)
        rank = order.index(actor)+1 if actor in order else 0
        first = max(0, min(rank-13, len(order)-25)) if path.endswith("/me") else 0
        rows = tuple((place, NAMES[i-1], levels[i], scores[i])
                     for place, i in enumerate(order[first:first+25], first+1))
        return Visit(mode, actor, ROOT+path, (len(order), rank, scores[actor] if rank else 0), rows)

    return (board("level", MINER, "", visible, levels),
            board("xp", MINER, "/character_xp/party/top", visible, xp),
            board("me", MINER, "/character_xp/party/me", visible, xp),
            board("friends", MINER, "/character_xp/friends/top", [MINER, PEER, 40, 4], xp),
            board("peer", PEER, "/character_xp/friends/me", [PEER, MINER, 64], xp),
            board("kills", MINER, "/total_kills/party/me", [], {}))


def schedule():
    initial = tuple(profile(i) for i in SLOTS)
    mined, _, _ = starter_path(initial[MINER-1])
    final = (*initial[:MINER-1], mined, *initial[MINER:])
    before, after = visits(initial), visits(final)
    require((GROUPS, WARMUPS, CYCLES) == (8, 4, 20), "sampling plan")
    for steps, rank, score, friend, peer in ((before, 36, 0, 3, 2), (after, 31, 3, 2, 3)):
        require(tuple(s.mode for s in steps) == tuple(MODES), "mode order")
        default, top, me, friends, other, empty = steps
        require(default.summary == (62, 36, 1) and top.summary == me.summary == (62, rank, score),
                "off-window placement")
        require(len(top.rows) == len(me.rows) == 25 and me.rows[12] == (rank, NAMES[MINER-1], 1, score)
                and top.rows[-1] == (25, NAMES[41], 3, 280) and (26, NAMES[33], 3, 280) in me.rows,
                "center and tie across cutoff")
        require(friends.summary == (4, friend, score) and other.summary == (3, peer, 1)
                and empty.summary == (0, 0, 0) and not empty.rows, "personalized ranks")
    plan = json.dumps([[astuple(s) for s in steps] for steps in (before, after)], separators=(",", ":"))
    counts = dict(players=len(NAMES), clients=2, cycle_reads=CYCLES*len(MODES),
                  recovery_reads=2*len(after), gathers=1, stale=1, restarts=1, corruptions=1)
    result = dict(counts=counts, world_sha256=sha256(WORLD).hexdigest(),
                  initial_sha256=sha256(b"".join(initial)).hexdigest(),
                  members_sha256=sha256(b"".join(final)).hexdigest(),
                  schedule_sha256=sha256(plan.encode()).hexdigest())
    return (initial, mined, after), (before,)*CYCLES, result


class Rankings(party.named.Page):
    """Collect the public projection and visible text of each card in DOM order."""
    def __init__(self, html):
        self.summaries = []
        self.cards = []
        self.card = None
        super().__init__(html)
        require(self.card is None, "unclosed ranking")

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        fields = dict(attrs)
        if tag == "section" and "data-total" in fields:
            require(len(attrs) == len(fields), "duplicate summary attribute")
            self.summaries.append(tuple(fields["data-"+k] for k in ("total", "rank", "score")))
        if tag == "article":
            require(self.card is None and len(attrs) == len(fields), "nested or ambiguous ranking")
            self.card = []
            self.cards.append((fields["data-place"], fields["data-value"], self.card))

    def handle_data(self, data):
        if self.card is not None:
            self.card.append(data)

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == "article":
            require(self.card is not None, "extra ranking close")
            self.card = None


def verify(step, client, reply, responses):
    require(client.name == NAMES[step.actor-1], "actor")
    page = Rankings(party.expect(reply, 200).decode())
    require(page.summaries == [tuple(map(str, step.summary))] and len(page.cards) == len(step.rows),
            "viewer rank or count")
    require(len(page.forms) == 1 and page.forms[0][0] == client.base+"/logout" and
            [(c["type"], c["name"], c["value"]) for c in page.forms[0][1]] ==
            [("hidden", k, v) for k, v in client.fields().items()], "owner form")
    require(client.base+ROOT in page.links and all(s in page.html for s in
            ("Rankings", "Party", "Friends", "Top 25", "View my rank")), "ranking controls")
    for (place, value, chunks), (position, name, lvl, score) in zip(page.cards, step.rows):
        text = " ".join(chunks)
        require((place, value) == (str(position), str(score)) and re.findall(r"Runner_\d\d", text) == [name],
                "ordered ranking")
        numbers = Counter(re.findall(r"\d+(?:,\d{3})*", text.replace(name, "")))
        require(not (Counter([str(position), str(lvl), f"{score:,}"]) - numbers), "visible rank, level and score")
    allowed = {client.name, *(row[1] for row in step.rows)}
    require(all(name not in page.html for name in NAMES if name not in allowed), "hidden member")
    record(responses, reply[1], page, client)


def login(live, miner_rev, responses):
    clients = {}
    for actor, rev in ((MINER, miner_rev), (PEER, 2)):
        name = NAMES[actor-1]
        reply = party.frame(live.port, "/join", dict(code=live.codes[name]))
        party.expect(reply, 200)
        live.rotate(name)
        scope, cookie = party.session(reply[1])
        require(live.scope in (None, scope), "one world")
        live.scope = scope
        client = party.Client(live.port, name, scope, cookie, rev)
        page = client.page(reply)
        require(client.base+ROOT in page.links, "rankings navigation")
        record(responses, reply[1], page, client, joining=True)
        clients[actor] = client
    secrets = credentials(clients)
    require(len(secrets) == 4 and secrets.isdisjoint(live.seen), "separate credentials")
    return clients


def refused(reply, status, responses, client=None, code=None):
    body = party.expect(reply, status, code).decode()
    require("data-total" not in body and "data-place" not in body and
            all(n not in body for n in NAMES if client is None or n != client.name), "private refusal")
    if reply[1].get_content_type() == "text/html":
        record(responses, reply[1], party.named.Page(body), client)
    else:
        require(not sensitive(body) and all(not sensitive(k+" "+v) for k, v in reply[1].items()), "private error")
        data = body.encode()
        responses.update(len(data).to_bytes(8, "big") + data)


def play(save, snapshot, clients, steps, responses):
    times = {}
    for step in steps:
        client = clients[step.actor]
        start = perf_counter_ns()
        reply = client.request(step.path)
        times[step.mode] = perf_counter_ns() - start
        require(times[step.mode] > 0, "request time")
        verify(step, client, reply, responses)
        require(party.snapshot(save) == snapshot, "read changed saves")
    return times


def group(binary, assets, number, recovery, cycles, result):
    initial, mined, after = recovery
    app = binary, assets
    responses = sha256()
    samples = []
    with party.fixture() as save:
        require(save.parent.stat().st_mode & 0o777 == 0o700 and not any(save.parent.iterdir()), "private directory")
        files = {save: WORLD}
        files.update((party.member(save, name, NAMES), data) for name, data in zip(NAMES, initial))
        for path, data in files.items():
            with path.open("xb") as target:
                target.write(data)
            path.chmod(0o600)
        original = party.snapshot(save)
        require({p: f[2] for p, f in original.items()} == files, "initial saves")
        before = perf_counter_ns()
        with party.server(app, save, ("party",), NAMES) as live:
            ready = perf_counter_ns() - before
            first = party.frame(live.port, "/")
            opened = perf_counter_ns() - before
            require(0 < ready < opened, "startup order")
            public = party.named.Page(party.expect(first, 200).decode())
            require([(p, [c["name"] for c in fields]) for p, fields in public.forms] == [("/join", ["code"])]
                    and not any(n in public.html for n in NAMES), "public login")
            record(responses, first[1], public)
            with party.guard(save):
                clients = login(live, 1, responses)
                miner = clients[MINER]
                path = miner.base+ROOT
                refused(party.frame(live.port, path), 403, responses)
                refused(party.frame(live.port, path, cookie=clients[PEER].cookie), 403, responses)
                refused(miner.request(ROOT+"/character_xp/party/bad"), 404, responses, miner, "NOT_FOUND")
            total = opened
            for i, steps in enumerate(cycles, 1):
                times = play(save, original, clients, steps, responses)
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            require(elapsed > total, "elapsed time")
            status = Path(f"/proc/{live.proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            require(peak, "server peak memory")

            target = party.member(save, miner.name, NAMES)
            fields = miner.fields(1, node=0, turns=60)
            with party.guard(save, target, mined):
                reply = miner.request("/play/gather", fields)
                miner.rev += 1
                record(responses, reply[1], miner.page(reply), miner)
            files[target] = mined
            committed = party.snapshot(save)
            require({p: f[2] for p, f in committed.items()} == files, "committed saves")
            refused(miner.request("/play/gather", fields), 409, responses, miner, "STALE_FORM")
            require(party.snapshot(save) == committed, "stale write")
            play(save, committed, clients, after, responses)

        with party.server(app, save, ("party",), NAMES) as resumed:
            with party.guard(save):
                fresh = login(resumed, 2, responses)
                previous = live.seen | credentials(clients)
                require(resumed.scope != live.scope and previous.isdisjoint(resumed.seen | credentials(fresh)),
                        "fresh restart")
                refused(party.frame(resumed.port, fresh[MINER].base+ROOT, cookie=miner.cookie), 403, responses)
            play(save, committed, fresh, after, responses)
            # Last use of this disposable directory. A broken offline peer
            # cannot silently disappear from the leaderboard.
            party.member(save, NAMES[39], NAMES).write_bytes(b"invalid")
            with party.guard(save):
                refused(fresh[MINER].request(ROOT), 503, responses, fresh[MINER])
    return dict(process=number, ready_ns=ready, first_login_ns=opened, elapsed_ns=elapsed,
                peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS+1)]
    require(len({g["responses_sha256"] for g in groups}) == 1, "response histories")
    require(checked_binary(binary) == digest, "changed executable")
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: standings_bench.py BINARY ASSETS")
    try:
        print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
    except Exception as exc:
        # HTTP and parser exceptions may include untrusted response bytes.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        raise SystemExit("standings_bench failed at lines " + ", ".join(lines)) from None
