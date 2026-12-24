"""Time two private party clients on Linux. Run with BINARY ASSETS.

Only the six requests in each cycle are sampled. The first response is the
public login page. A final, untimed request and acceptance leave a nonempty
world for a separate recovery process. All pages contribute to one digest.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns

import friend_restart as party
from friend_restart import FRIEND, NAMES, STRENGTH, campaign, guard, require, world
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary


MODES = {"search": "Search", "send": "Send request", "incoming": "Incoming requests",
         "accept": "Accept request", "list": "Friends list", "remove": "Remove friend"}
FIRST = "first_login_ns"
METRICS = {"ready_ns": "Ready", FIRST: "First login page", "elapsed_ns": "Process elapsed",
           "peak_kib": "Server peak"}
NOTICES = {"send": "Friend request sent", "accept": "Friend request accepted", "remove": "Friend removed"}
LISTS = ("Friends", "Incoming", "Outgoing", "Blocked")


@dataclass(frozen=True)
class Step:
    mode: str
    actor: int
    rev: int
    relation: int
    write: bytes | None = None

    @property
    def peer(self):
        return 3 - self.actor

    def request(self, client):
        if self.mode in ("incoming", "list"):
            return "/friends", None
        if self.mode == "search":
            fields = client.fields(self.rev, query=("ldE", "rIa")[self.peer-1])
        else:
            fields = client.fields(self.rev, target=self.peer if self.mode == "send" else self.relation)
        return FRIEND + self.mode, fields


def cycle(i):
    sender, receiver = (1, 2) if i % 2 == 0 else (2, 1)
    rev = 3*i
    key = rev + 1
    pending = world(key, (key, sender, receiver, 1))
    accepted = world(rev+2, (key, sender, receiver, 2))
    return (Step("search", sender, rev, key), Step("send", sender, rev, key, pending),
            Step("incoming", receiver, rev+1, key), Step("accept", receiver, rev+1, key, accepted),
            Step("list", sender, rev+2, key), Step("remove", sender, rev+2, key, world(rev+3)))


def schedule():
    """Project every committed graph and both independent attribute spends before launch."""
    cycles = [cycle(i) for i in range(CYCLES)]
    recovery = cycle(CYCLES)[:4]
    history = sha256(world())
    for steps in [*cycles, recovery]:
        for step in steps:
            if step.write is not None:
                history.update(step.write)
    final = recovery[-1]
    members = b"".join(campaign(n, STRENGTH.get(n, 0)) for n in NAMES)
    counts = dict(players=len(NAMES), campaigns=2, searches=CYCLES+1, sent=CYCLES+1,
                  accepted=CYCLES+1, removed=CYCLES, stale=1, restarts=1)
    return recovery, cycles, dict(counts=counts, final_rev=final.rev+1, final_relation=final.relation,
                                 save_sha256=sha256(final.write).hexdigest(), saves_sha256=history.hexdigest(),
                                 members_sha256=sha256(members).hexdigest())


def record(responses, headers, page, client=None, *, joining=False, peer=None):
    """Mask only the current owner's path attributes and hidden form controls."""
    html = page.html
    require(headers.get_content_type() == "text/html", "HTML response")
    require(joining or "Set-Cookie" not in headers, "unexpected session change")
    owner = client.name if client else None
    require(all(n not in html for n in NAMES if n not in (owner, peer)), "unexpected player")
    if client:
        base = client.base + "/"
        require(html.count(f"<button>Sign out · {client.name}</button>") == 1 and
                base+"friends" in page.links, "visible owner")
        field = f'<input type="hidden" name="csrf" value="{client.csrf}">'
        html, count = re.subn(r'(<form [^>]*>)' + re.escape(field),
                              r'\1<input type="hidden" name="csrf" value="">', html)
        require(count == len(page.forms) > 0, "form token placement")
        require(html.count("/c/") == html.count(base), "unexpected character path")
        for tag, attr, count in (("a", "href", sum(not p.startswith("#") for p in page.links)),
                                 ("form", "action", len(page.forms))):
            prefix = f'(<{tag} [^>]*?{attr}=")' + re.escape(base)
            html, found = re.subn(prefix, rf'\1/c/{client.name}/', html)
            require(found == count, "owner paths")
    # Also catch an unknown token, old namespace or a leak outside a form.
    for name, value in headers.items():
        if name.lower() != "set-cookie":
            require(not sensitive(name + " " + value), "private response header")
    require(not sensitive(html), "private response body")
    data = html.encode()
    responses.update(len(data).to_bytes(8, "big"))
    responses.update(data)


def sensitive(text):
    return re.search(r"[0-9a-f]{32,}|/w/|pr_session_|Invite ", text, re.I)


def credentials(clients):
    return {v for c in clients.values() for v in (c.csrf, c.cookie.split("=")[1])}


def login(live, rev, responses):
    # Keep the join response for the same scoped digest and leak checks as
    # subsequent pages. Server.login normally discards it after validation.
    clients = {}
    for name in NAMES[:2]:
        reply = party.frame(live.port, "/join", dict(code=live.codes[name]))
        party.expect(reply, 200)
        live.rotate(name)
        scope, cookie = party.session(reply[1])
        require(live.scope in (None, scope), "one namespace")
        live.scope = scope
        client = party.Client(live.port, name, scope, cookie, rev)
        page = client.page(reply)
        record(responses, reply[1], page, client, joining=True)
        clients[name] = client
    secrets = credentials(clients)
    require(len(secrets) == 4 and live.seen.isdisjoint(secrets), "separate sessions")
    return clients


def verify(client, reply, step, responses):
    mode, key = step.mode, step.relation
    peer = NAMES[step.peer-1]
    require(client.name == NAMES[step.actor-1], "acting player")
    page = client.page(reply, step.rev + int(step.write is not None))
    html = page.html
    notices = re.findall(r'<p class="notice" role="status">([^<]*)</p>', html)
    require(notices == ([NOTICES[mode]] if mode in NOTICES else []) and
            html.count('role="status"') == len(notices), "action notice")
    section = {"send": "Outgoing", "incoming": "Incoming", "accept": "Friends", "list": "Friends"}.get(mode)
    links = re.findall(r'<a href="#(\w+)">\1 \((\d+)\)</a>', html)
    require(links == [(title, str(int(title == section))) for title in LISTS], "list counts")
    online = ' <span class="online">Online</span>' if section == "Friends" else ""
    heading = f"<h3>{peer} <span>Level 1</span>{online}</h3>"
    rows = re.findall(r'<(?:article|div) class="friend-row"([^>]*)>(<h3>.*?</h3>)', html)
    expected = [(f' id="relation-{key}"' if section else "", heading)] if mode != "remove" else []
    require(rows == expected, "public identity")
    if section:
        panel = re.search(f'<section class="panel" id="{section}">(.*?)</section>', html, re.S)
        require(panel and heading in panel[1], "relationship role")
    actions = {"search": [("send", step.peer)], "send": [("decline", key)],
               "incoming": [("accept", key), ("decline", key)], "accept": [("remove", key)],
               "list": [("remove", key)], "remove": []}[mode]
    if expected:
        actions.append(("block", step.peer))
    offers = [(client.base+"/logout", None), (client.base+FRIEND+"search", None)]
    offers.extend((client.base+FRIEND+op, str(target)) for op, target in actions)
    actual = []
    for path, fields in page.forms:
        require(all("disabled" not in c and "form" not in c for c in fields), "enabled controls")
        last = fields[-1]
        target = last.get("value") if last["name"] == "target" else None
        require(target is None or last.get("type") == "hidden", "hidden target")
        actual.append((path, target))
    require(actual == offers, "relationship controls")
    record(responses, reply[1], page, client, peer=peer if expected else None)


def play(save, clients, steps, responses):
    times = {}
    for step in steps:
        client = clients[NAMES[step.actor-1]]
        path, fields = step.request(client)
        with guard(save, save if step.write is not None else None, step.write):
            before = perf_counter_ns()
            reply = client.request(path, fields)
            elapsed = perf_counter_ns() - before
            require(elapsed > 0, "positive request time")
            times[step.mode] = elapsed
            verify(client, reply, step, responses)
    return times


def prepare(save, live, responses):
    with guard(save):
        clients = login(live, 1, responses)
    for name, client in clients.items():
        points = STRENGTH[name]
        with guard(save, party.member(save, name), campaign(name, points)):
            reply = client.request("/play/allocate", client.fields(1, attribute=1, points=points))
            client.rev += 1
            record(responses, reply[1], client.page(reply), client)
    party.records(save, world(), STRENGTH)
    return clients


def group(binary, assets, number, recovery, cycles, result):
    app = binary, assets
    responses = sha256()
    samples = []
    with party.fixture() as save:
        require(save.parent.stat().st_mode & 0o777 == 0o700 and not any(save.parent.iterdir()), "private directory")
        before = perf_counter_ns()
        with party.server(app, save) as live:
            ready = perf_counter_ns() - before
            first = party.frame(live.port, "/")
            opened = perf_counter_ns() - before
            require(0 < ready < opened, "startup order")
            public = party.named.Page(party.expect(first, 200).decode())
            require([(p, [c["name"] for c in f]) for p, f in public.forms] == [("/join", ["code"])],
                    "public login")
            record(responses, first[1], public)
            party.records(save, world())
            clients = prepare(save, live, responses)
            total = opened
            for i, steps in enumerate(cycles, 1):
                times = play(save, clients, steps, responses)
                require(tuple(times) == tuple(MODES), "request order")
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            require(elapsed > total, "elapsed time")
            status = Path(f"/proc/{live.proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            require(peak, "server peak memory")

            play(save, clients, recovery, responses)
            accepted = recovery[-1]
            with guard(save):
                receiver = clients[NAMES[accepted.actor-1]]
                stale = receiver.request(*accepted.request(receiver))
                error = party.named.Page(party.expect(stale, 409, "STALE_FORM").decode())
                record(responses, stale[1], error, receiver)
                party.records(save, accepted.write, STRENGTH)

        with guard(save), party.server(app, save, ("party",)) as resumed:
            fresh = login(resumed, 2, responses)
            previous = live.seen | credentials(clients)
            require(resumed.scope != live.scope and previous.isdisjoint(resumed.seen | credentials(fresh)),
                    "fresh restart")
            for actor, name in enumerate(NAMES[:2], 1):
                client = fresh[name]
                view = Step("list", actor, accepted.rev+1, accepted.relation)
                verify(client, client.request("/friends"), view, responses)
            party.records(save, accepted.write, STRENGTH)
    return dict(process=number, ready_ns=ready, first_login_ns=opened, elapsed_ns=elapsed,
                peak_kib=int(peak[1]), **result, responses_sha256=responses.hexdigest(), samples_ns=samples)


def measure(binary, assets):
    digest = checked_binary(binary)
    plan = schedule()
    groups = [group(binary, assets, i, *plan) for i in range(1, GROUPS+1)]
    require(len({g["responses_sha256"] for g in groups}) == 1, "response histories")
    require(checked_binary(binary) == digest, "changed executable")
    return dict(binary_sha256=digest, warmups=WARMUPS, processes=groups)


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: friends_bench.py BINARY ASSETS")
    try:
        print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
    except Exception as exc:
        # Parser and subprocess exceptions can include arbitrary input.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        raise SystemExit("friends_bench failed at lines " + ", ".join(lines)) from None


if __name__ == "__main__":
    main()
