"""Time paid private letters on Linux. Run with python3 -B mail_bench.py BINARY ASSETS.

Each cycle alternates the payer, reads the incoming copy, deletes it and
opens the surviving Sent copy. Startup, replay and restart are not samples.
Only deterministic digests, counts and process measurements leave the lab.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from functools import cached_property
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from struct import pack
import sys
from time import perf_counter_ns

import friend_restart as party
from friend_restart import NAMES, NOW, require
from friends_bench import FIRST, METRICS, credentials, login, record
from journey_bench import CYCLES, GROUPS, WARMUPS, checked_binary


MODES = {"compose": "Compose", "send": "Send letter", "inbox": "Inbox",
         "read": "First read", "delete": "Delete received copy", "sent": "Open sent copy"}
PRICE = 25
FUNDS = (250, 274)
SOCIAL = 2
WORLD = party.world(SOCIAL, (1, 1, 2, 2))
MAIL = "/play/mail-"
STAMP = datetime.fromtimestamp(NOW // 1000, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
READ, SENT, INBOX = 1, 2, 4


def encoded(text):
    data = text.encode()
    return pack("<H", len(data)) + data


@dataclass(frozen=True)
class Letter:
    key: int
    sender: int
    subject: str
    body: str
    flags: int = SENT | INBOX

    @property
    def recipient(self):
        return 3 - self.sender

    def seen(self, actor):
        return int(actor == self.recipient and bool(self.flags & READ))

    def encode(self):
        return (pack("<IBBQB", self.key, self.sender, self.recipient, NOW, self.flags)
                + encoded(self.subject) + encoded(self.body))


@dataclass(frozen=True)
class State:
    rev: int = 0
    # Include retired IDs in the projection of charges and PR27, never in the stored rows.
    history: tuple = ()

    def issued(self, actor):
        return [row.key for row in self.history if row.sender == actor]

    def balance(self, actor):
        return FUNDS[actor-1] - PRICE * len(self.issued(actor))

    def version(self, actor):
        return 2 + len(self.issued(actor))

    def change_last(self, flags):
        return State(self.rev+1, (*self.history[:-1], replace(self.history[-1], flags=flags)))

    @cached_property
    def members(self):
        # Version-one births are canonical. Start with two different version-two
        # attribute allocations and fund only the authoritative campaign field.
        records = []
        for actor, name in enumerate(NAMES[:2], 1):
            outer, base = party.player(party.campaign(name, party.STRENGTH[name]))
            issued = self.issued(actor)
            prefix = f"PR27 {issued[-1]} ".encode() if issued else b""
            require(self.balance(actor) >= 0, "campaign budget")
            records.append(prefix + outer + party.patch(base, {0: self.version(actor), 21: self.balance(actor)}))
        records.append(party.campaign(NAMES[2]))
        require(all(len(raw) <= 65536 for raw in records), "campaign bounds")
        return tuple(records)

    @cached_property
    def mailbox(self):
        if not self.rev:
            return None
        raw = pack("<4sBQB", b"PRM1", 0, NOW, len(NAMES))
        for actor, name in enumerate(NAMES, 1):
            issued = self.issued(actor)
            raw += pack("<B", len(name)) + name.encode("ascii") + pack("<I", issued[-1] if issued else 0)
        rows = [row.encode() for row in self.history if row.flags & (SENT | INBOX)]
        return raw + pack("<IQH", self.rev, NOW, len(rows)) + b"".join(rows)

    def files(self, save):
        files = {save: WORLD}
        files.update((party.member(save, name), raw) for name, raw in zip(NAMES, self.members))
        if self.mailbox is not None:
            files[save.with_name("mail.save")] = self.mailbox
        return files


@dataclass(frozen=True)
class Step:
    mode: str
    actor: int
    after: State

    def request(self, client, before):
        if self.mode == "compose":
            return f"/mail/write/{3-self.actor}", None
        if self.mode == "inbox":
            return "/mail/inbox/1", None
        if self.mode == "list":
            return "/mail/sent/1", None
        row = self.after.history[-1]
        if self.mode == "send":
            # Browsers submit a line break as CR LF.
            return MAIL+"send", client.fields(game=before.version(self.actor), to=row.recipient,
                                               subject=row.subject, body=row.body.replace("\n", "\r\n"))
        op = {"read": "open", "sent": "open", "delete": "delete", "retire": "delete"}[self.mode]
        return MAIL+op, client.fields(before.history[-1].seen(self.actor), id=row.key)


def schedule():
    """Project every committed byte without consulting the server or its output."""
    state = State()
    cycles = []
    for n in range(1, CYCLES+1):
        sender = 1 if n % 2 else 2
        row = Letter(state.rev+1, sender, f"Dispatch {n:02} & <map>",
                     f"Route {n:02} · 北 🌲\nMeet at <bridge> & bring supplies.")
        sent = State(row.key, (*state.history, row))
        read = sent.change_last(READ | SENT | INBOX)
        deleted = read.change_last(READ | SENT)
        cycles.append((Step("compose", sender, state), Step("send", sender, sent),
                       Step("inbox", row.recipient, sent), Step("read", row.recipient, read),
                       Step("delete", row.recipient, deleted), Step("sent", sender, deleted)))
        state = deleted
    final = state.change_last(READ)
    recovery = (Step("list", 1, state), Step("list", 2, state),
                Step("sent", sender, state), Step("retire", sender, final))
    history = sha256()
    for steps in [*cycles, recovery]:
        for step in steps:
            if step.mode in ("send", "read", "delete", "retire"):
                for raw in (*step.after.members, step.after.mailbox):
                    history.update(pack("<I", len(raw)) + raw)
    require([final.balance(i) for i in (1, 2)] == [0, 24], "exact debits")
    counts = dict(players=len(NAMES), clients=2, sent=CYCLES, gold_spent=CYCLES*PRICE,
                  first_reads=CYCLES, inbox_deletes=CYCLES, sent_deletes=1, stale=1, restarts=1)
    return recovery, cycles, dict(counts=counts, final_rev=final.rev, social_rev=SOCIAL,
                                 world_sha256=sha256(WORLD).hexdigest(), saves_sha256=history.hexdigest(),
                                 members_sha256=sha256(b"".join(final.members)).hexdigest(),
                                 mail_sha256=sha256(final.mailbox).hexdigest())


def controls(page, client, expected):
    require(len(page.forms) == len(expected), "form count")
    for (action, fields), (path, values) in zip(page.forms, expected):
        require(action == client.base+path and all("disabled" not in c and "form" not in c for c in fields),
                "enabled owner action")
        prefix = [(c["name"], c.get("value")) for c in fields[:len(values)] if c.get("type") == "hidden"]
        require(prefix == [(k, str(v)) for k, v in values.items()], "ordered hidden controls")
        extra = [c["name"] for c in fields[len(values):]]
        require(extra == (["to", "subject", "body"] if path == MAIL+"send" else []), "action fields")


def verify(step, client, reply, responses):
    state, actor, mode = step.after, step.actor, step.mode
    page = party.named.Page(party.expect(reply, 200).decode())
    html = page.html
    require(client.name == NAMES[actor-1], "acting player")
    peer = NAMES[2-actor]
    outgoing = [r for r in reversed(state.history) if r.sender == actor and r.flags & SENT]
    incoming = [r for r in reversed(state.history) if r.recipient == actor and r.flags & INBOX]
    unread = sum(not (r.flags & READ) for r in incoming)
    for label in (f"Inbox ({len(incoming)})", f"Sent ({len(outgoing)})", f"{unread} unread"):
        require(html.count(">"+label+"<") == 1, "mail totals")
    notices = re.findall(r'<p class="notice" role="status">([^<]*)</p>', html)
    if mode == "send":
        require(len(notices) == 1 and "Mail sent" in notices[0] and "25 gold" in notices[0], "paid receipt")
    else:
        require("Mail sent" not in html, "unexpected receipt")
    offers = [("/logout", client.fields())]
    visible = []
    opened = mode in ("read", "sent")
    if mode == "compose":
        require(f"You have {state.balance(actor)} gold." in html and "<button>Send (25 gold)</button>" in html,
                "available balance")
        require(f'<option value="{3-actor}" selected>{peer}</option>' in html, "selected friend")
        offers.append((MAIL+"send", client.fields(game=state.version(actor))))
    elif opened:
        row = state.history[-1]
        visible = [row]
        title = "Inbox" if mode == "read" else "Sent"
        address = f"From <strong>{NAMES[row.sender-1]}</strong> · To <strong>{NAMES[row.recipient-1]}</strong>"
        require(f">Back to {title}</a>" in html and f"{address}<br>Just now · {STAMP}</p>" in html,
                "letter participants and date")
        require(f'<h2 dir="auto">{escape(row.subject)}</h2>' in html and
                f'<p class="message" dir="auto">{escape(row.body)}</p>' in html, "letter text")
        require((client.base+f"/mail/reply/{row.key}" in page.links) == (mode == "read"), "reply audience")
        offers.append((MAIL+"delete", client.fields(row.seen(actor), id=row.key)))
    else:
        sent = mode in ("send", "list", "retire")
        visible = outgoing if sent else incoming
        title, label = ("Sent", "To") if sent else ("Inbox", "From")
        require(f"<h2>{title}</h2>" in html, "mail folder")
        rows = re.findall(r'<article class="mail-row"><div><p>(.*?)</p><h3 dir="auto">(.*?)</h3>', html, re.S)
        suffix = "" if sent else ' · <strong class="unread">Unread</strong>'
        caption = f"{label} <strong>{peer}</strong> · Just now{suffix}"
        require(rows == [(caption, escape(row.subject)) for row in visible], "ordered visible letters")
        for row in visible:
            for op in ("open", "delete"):
                offers.append((MAIL+op, client.fields(row.seen(actor), id=row.key)))
    require(html.count("Dispatch ") == len(visible) and html.count("Route ") == int(opened), "private copies")
    controls(page, client, offers)
    record(responses, reply[1], page, client, peer=peer if visible or mode == "compose" else None)


def persisted(save, state, previous=None):
    files = party.snapshot(save)
    require({path: data[2] for path, data in files.items()} == state.files(save), "complete save set")
    if previous is not None:
        # A send replaces the mailbox twice (pending, stable), so the final
        # inode can reuse the old number. Compare metadata for untouched files.
        for path, old in previous.items():
            new = files[path]
            if new[2] == old[2]:
                require(new == old, "unexpected rewrite")
    return files


def play(save, clients, before, steps, responses, *, replay=False):
    files = persisted(save, before)
    times = {}
    for step in steps:
        client = clients[NAMES[step.actor-1]]
        path, fields = step.request(client, before)
        start = perf_counter_ns()
        reply = client.request(path, fields)
        elapsed = perf_counter_ns() - start
        require(elapsed > 0, "positive request time")
        times[step.mode] = elapsed
        verify(step, client, reply, responses)
        before = step.after
        files = persisted(save, before, files)
        if replay and step.mode == "send":
            with party.guard(save):
                stale = client.request(path, fields)
                page = party.named.Page(party.expect(stale, 409, "STALE_FORM").decode())
                require("Dispatch " not in page.html and "Route " not in page.html, "private refusal")
                record(responses, stale[1], page, client)
    return times


def group(binary, assets, number, recovery, cycles, result):
    app = binary, assets
    responses = sha256()
    samples = []
    state = cycles[0][0].after
    with party.fixture() as save:
        require(save.parent.stat().st_mode & 0o777 == 0o700 and not any(save.parent.iterdir()), "private directory")
        for path, data in state.files(save).items():
            with path.open("xb") as target:
                target.write(data)
            path.chmod(0o600)
        initial = persisted(save, state)
        before = perf_counter_ns()
        with party.server(app, save, ("party",)) as live:
            ready = perf_counter_ns() - before
            first = party.frame(live.port, "/")
            opened = perf_counter_ns() - before
            require(0 < ready < opened, "startup order")
            public = party.named.Page(party.expect(first, 200).decode())
            require([(p, [c["name"] for c in fields]) for p, fields in public.forms] == [("/join", ["code"])],
                    "public login")
            record(responses, first[1], public)
            clients = login(live, state.version(1), responses)
            persisted(save, state, initial)
            total = opened
            for i, steps in enumerate(cycles, 1):
                times = play(save, clients, state, steps, responses, replay=i == 1)
                state = steps[-1].after
                require(tuple(times) == tuple(MODES), "request order")
                total += sum(times.values())
                if i > WARMUPS:
                    samples.append(dict(cycle=i, **times))
            elapsed = perf_counter_ns() - before
            require(elapsed > total, "elapsed time")
            status = Path(f"/proc/{live.proc.pid}/status").read_text()
            peak = re.search(r"^VmHWM:\s+([1-9]\d*) kB$", status, re.M)
            require(peak, "server peak memory")

        files = persisted(save, state)
        with party.server(app, save, ("party",)) as resumed:
            require(state.version(1) == state.version(2), "paired sends")
            fresh = login(resumed, state.version(1), responses)
            previous = live.seen | credentials(clients)
            require(resumed.scope != live.scope and previous.isdisjoint(resumed.seen | credentials(fresh)),
                    "fresh restart")
            persisted(save, state, files)
            play(save, fresh, state, recovery, responses)
        persisted(save, recovery[-1].after)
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
        sys.exit("usage: mail_bench.py BINARY ASSETS")
    try:
        print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), separators=(",", ":")))
    except Exception as exc:
        # Neither parser exceptions nor subprocess errors are safe to print.
        tb = exc.__traceback__
        lines = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        raise SystemExit("mail_bench failed at lines " + ", ".join(lines)) from None


if __name__ == "__main__":
    main()
