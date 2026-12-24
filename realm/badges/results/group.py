"""Track achievements for one member of a private group with the packaged game.

Run on Linux with python3 -B group.py BINARY ASSETS. The solo gathering plan
supplies every expected record, one revision later. Only its fixed-clock saves
are reported. Invitations, cookies and form tokens stay in memory.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "realm/checks"))
import badge_restart as solo
import friend_restart as party
from lifecycle import fixture

A, B = party.A, party.B
require = party.require


def journey(data):
    first, _ = solo.starters(data)

    def body(state):
        raw = state.raw[state.raw.index(b" PR") + 1:]
        return raw.replace(solo.named.FIRST.encode(), A.encode(), 1)

    birth = body(first.steps[0].before)
    require(birth == party.campaign(A), "the same birth record")
    g = solo.Campaign(data, birth, name=A)
    g.activate("empty")
    for step, view in zip(first.steps, ("mined", "threshold", "later")):
        g.play(step.path, view, page=step.page, body=body(step.after), **step.fields)
    return g


def tracked(client, state, data):
    page = client.page(client.request(solo.PAGE))
    solo.cards(page.html, state.view, data["catalogue"])
    for category in {d["category"] for d in data["catalogue"]}:
        path = f"{solo.PAGE}/{category}"
        require(client.base+path in page.links, "scoped category")
        solo.cards(client.page(client.request(path)).html, state.view, data["catalogue"], category)


def offers(client):
    page = client.page(client.request(solo.PAGE))
    return [path for path, _ in page.forms].count(client.base+solo.START)


def notices(client, html):
    found = re.findall(r'<div [^>]*role="status"[^>]*>(.*?)</div>', html, re.S)
    return re.findall(rf'<a href="{re.escape(client.base+solo.PAGE)}">([^<]+)</a>', "".join(found))


def run(binary, assets):
    app = binary, assets
    data = solo.reference(ROOT / "game")
    g = journey(data)
    with fixture() as save:
        own = party.member(save, A)
        with party.server(app, save) as server:
            a, b = server.login(A), server.login(B)
            party.records(save, party.world())
            with party.guard(save):
                require(offers(a) == offers(b) == 1, "tracking starts off")
            for step in g.steps:
                fields = a.fields(step.before.rev, **step.fields)
                with party.guard(save):
                    if step.before.view:
                        tracked(a, step.before, data)
                    # B's session posts A's form to A's address, then to B's own, then with B's token and A's name.
                    party.expect(party.frame(server.port, a.base+step.path, fields, cookie=b.cookie), 403)
                    party.expect(b.request(step.path, fields), 403)
                    party.expect(b.request(step.path, dict(fields, csrf=b.csrf)), 400, "WRONG_CHARACTER")
                with party.guard(save, own, step.after.raw):
                    reply = a.request(step.path, fields)
                a.rev = step.after.rev
                old = step.before.view["owned"] if step.before.view else ()
                fresh = [data["catalogue"][i]["title"] for i in step.after.view["owned"] if i not in old]
                require(notices(a, a.page(reply).html) == fresh, "unlock notice")
                with party.guard(save):
                    party.expect(a.request(step.path, fields), 409, "STALE_FORM")
            with party.guard(save):
                tracked(a, g.state, data)
                require(offers(b) == 1, "the other member is untracked")
        with party.guard(save), party.server(app, save, ("party",)) as server:
            tracked(server.login(A, g.state.rev), g.state, data)
    return dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), members=len(party.NAMES),
                unlocked=[data["catalogue"][i]["title"] for i in g.state.view["owned"]],
                save_sha256=[sha256(step.after.raw).hexdigest() for step in g.steps])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: group.py BINARY ASSETS")
    print(json.dumps(run(*(Path(x).resolve() for x in sys.argv[1:])), indent=2))
