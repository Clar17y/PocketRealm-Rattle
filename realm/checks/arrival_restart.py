"""Independent named campaigns in a private, fixed-clock Linux game."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from threading import Barrier
from time import monotonic, sleep

from build_compare import NAMES
from build_restart import journal, player
from compare import canonical, check, encode, request
from hunt_compare import compare_bytes
from hunt_restart import patch
from lifecycle import HERO, NOW, error, fixture, frame, ok, preserved, refused_start
from outfit_restart import base_fields, rack, tracked
from site_restart import TICK
from styles_restart import practice
from upgrade import resume


FIRST, SECOND = "Rowan_01", "rowan_01"
SHORT, LONG = "PR5", "9" * 32
CREATE = "/play/create"
BUCKLER = (tracked(1, 136), 4000, 40, 1)
SITE = [3, NOW, 0, 0, 1, 1, 0, 0, 1]
SPEND = dict(rev=1, attribute=1, points=5)
ROOT = encode(1, HERO, epoch=NOW)


def sibling(save, name):
    return save.with_name(f"character-{name}.save")


@contextmanager
def untouched(save, except_name=None):
    """Protect even equal-byte replacements, including on failed requests."""
    allowed = sibling(save, except_name) if except_name else None

    def files():
        return set(save.parent.glob("*.save")) - {allowed}

    before = files()
    with ExitStack() as stack:
        for path in before:
            stack.enter_context(preserved(path))
        yield
        check("save set", files(), before)
        check("temporary saves", list(save.parent.glob(".*.save.tmp.*")), [])


def unguided(html):
    """A page without the guide, which stands above every page of a new character."""
    return re.sub(r'<section class="guide-bar".*?</section>', "", html, flags=re.S)


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.html = html
        self.links = []
        self.forms = []
        self.controls = None
        self.named = {}
        self.feed(html)
        self.close()
        check("unclosed form", self.controls, None)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        # Every page leads to the wiki, which belongs to no player.
        if tag == "a" and a["href"] != "/wiki":
            self.links.append(a["href"])
        if tag in ("img", "link"):
            url = a["src" if tag == "img" else "href"]
            check("shared asset " + url, url.startswith("/") and not url.startswith("/c/"), True)
        if tag == "form":
            check("nested form", self.controls, None)
            check("method", a["method"].lower(), "post")
            self.controls = []
            # The part behind # names the place where the answer opens. A browser does not send it.
            self.forms.append((a["action"].partition("#")[0], self.controls))
            self.named[a.get("id")] = self.controls
        # A browser sends all fields in the order of the page. A form has to come before the
        # controls that only name it, because its hidden fields are checked first.
        controls = self.controls
        if "form" in a:
            check("form before its other controls", a["form"] in self.named, True)
            controls = self.named[a["form"]]
        if controls is not None and "name" in a:
            controls.append(a)

    def handle_endtag(self, tag):
        if tag == "form":
            self.controls = None

    def values(self, path, key):
        return [a["value"] for action, fields in self.forms if action == path
                for a in fields if a["name"] == key]


def directory(port, names):
    page = Page(ok(request(port, "/characters")))
    check("directory", [p for p in page.links if p.startswith("/c/")],
          [f"/c/{n}/" for n in sorted(names)])
    check("old home", "/" in page.links, True)
    check("create form", [(p, [a["name"] for a in fields]) for p, fields in page.forms],
          [(CREATE, ["name", "tracking"])])
    tracking = page.forms[0][1][1]
    check("achievement tracking", (tracking.get("type"), tracking.get("value"), "checked" in tracking),
          ("checkbox", "1", True))
    field = page.forms[0][1][0]
    check("name constraints", ("required" in field, field["pattern"], field["autocomplete"]),
          (True, "[A-Za-z0-9_]{3,32}", "off"))


def priced(form, *, explore=False):
    """Expected field order in a solo campaign with no bonuses or tax."""
    result = {}
    for name, value in form.items():
        if explore and name == "turns":
            result["focus"] = "0"
        result[name] = str(value)
        if name == "rev":
            result["terms"] = "0-0-0"
    return result


def scoped(response, name, rev):
    page = Page(ok(response))
    prefix = f"/c/{name}/"
    check("player home", prefix in page.links, True)
    check("visible player", f">{name}</a>" in page.html, True)
    check("directory link", "/characters" in page.links, True)
    for link in page.links:
        check(link, link == "/characters" or link.startswith(("#", prefix)), True)
    for path, fields in page.forms:
        check(path, path.startswith(prefix + "play/"), True)
        check(path, [(a["name"], a.get("value"), a.get("type")) for a in fields[:2]],
              [("player", name, "hidden"), ("rev", str(rev), "hidden")])
        check("terms after revision", (fields[2]["name"], fields[2]["type"]), ("terms", "hidden"))
        check("duplicate scope", any(a["name"] in ("player", "rev", "terms") for a in fields[3:]), False)
    return page


def view(port, name, rev, path="/", **form):
    body = dict(player=name, rev=rev, **form) if form else None
    return scoped(request(port, f"/c/{name}{path}", body), name, rev + int(bool(form)))


def api(port, name, resource):
    return json.loads(ok(request(port, f"/c/{name}/api/v1/{resource}")))


def attributes(port, name, strength):
    state = api(port, name, "player/attributes")
    check(name + " stats", state["attributes"], dict.fromkeys(NAMES, 0) | {"strength": strength})
    check(name + " points", state["attributePoints"], 5 - strength)


def initial(raw, name):
    # Check the local envelope and fixed PR5 landmarks against the actual
    # creation. Subsequent mutations use that same file as their baseline.
    head, base = player(raw)
    compare_bytes(head, f"PR14 {name} {NOW} 0 ".encode() + practice() + rack(2, [BUCKLER]))
    x = base_fields(raw)
    compare_bytes(base, ("PR5 " + " ".join(map(str, x)) + "\n").encode())
    check("clocks and resources", x[:17], [1, 86400, 0, NOW, 0, 100, NOW, 100, NOW, 50, NOW] + [0]*6)
    check("discovery", x[17:30], [1, 0, NOW, 12345, 0, 0, 5, 6, 0, 6, 0, 0, 0])
    skill = [0, 0, NOW, 0]
    check("skills and stock", x[30:67], skill*3 + [0]*13 + skill*3)
    check("no hunt or loot", x[67:249], [0]*182)
    check("single mouse, no journey", x[249:], [0, 0, 4] + [0]*21 + [1, *SITE, 0])


def welcome(port, name, page):
    for label in ("Forest Edge", "Copper Ore", "Oak Log", "Start guide", "Skip"):
        check(label, label in page.html, True)
    check("starter nodes", sorted(page.values(f"/c/{name}/play/gather", "node")), ["0", "1"])
    check("capacity", (page.html.count("6 remaining"), "Forest Sage" in page.html), (2, False))
    check("guide", sorted(page.values(f"/c/{name}/play/tutorial", "step")), ["1", "14"])
    attributes(port, name, 0)
    hp = api(port, name, "hp")
    check("active off hand", (hp["currentHp"], hp["maxHp"]), (100, 104))
    pools = api(port, name, "resources")
    check("initial pools", [(pools[k]["current"], pools[k]["max"]) for k in ("stamina", "mana")],
          [(100, 103), (50, 53)])
    check("free cap", api(port, name, "turns")["currentTurns"], 64800)
    for path, label in [("journey", "No journeys yet"), ("encounter", "No encounters yet"),
                        ("room-log", "No room battles yet"), ("equipment", "Wayfinder Buckler")]:
        check(path, label in view(port, name, 1, "/" + path).html, True)
    sites = view(port, name, 1, "/sites")
    check("room form", sites.values(f"/c/{name}/play/room", "site"), ["3"])
    check("single mouse", sites.html.count("Field Mouse"), 1)
    for label in ("Small Vermin Nest · Site #3", "1 opponent", "50 turns"):
        check(label, label in sites.html, True)


def race(port, name):
    gate = Barrier(2, timeout=5)

    def create(_):
        gate.wait()
        return request(port, CREATE, dict(name=name))

    with ThreadPoolExecutor(2) as clients:
        winner, loser = sorted(clients.map(create, range(2)))
    error(loser, 409, "NAME_TAKEN")
    return scoped(winner, name, 1)


def unread(port, path, form, target):
    before = target.read_bytes() if target.exists() else None
    frame(port, path, form, abandon=True)
    deadline = monotonic() + 4
    while not target.exists() or target.read_bytes() == before:
        if monotonic() >= deadline:
            raise TimeoutError(f"no durable change after {path}")
        sleep(.01)
    ok(request(port, "/characters"))


def create_all(port, save):
    with untouched(save):
        directory(port, [])
        for path, form in (("/", None), ("/api/v1/player/attributes", None),
                           ("/play/allocate", dict(player="Missing", rev=1, attribute=1, points=1))):
            reply = request(port, "/c/Missing"+path, form)
            error(reply, 404, "PLAYER_NOT_FOUND")
            check("missing player", b"Player not found" in reply[1], True)
        for path in ("/c/ab/", "/c/A-B/", f"/c/{LONG}a/"):
            check(path, request(port, path)[0], 404)
        # Enter in the address bar after an action asks for its page.
        for path, back in ((CREATE, "/characters"), ("/play/fight", "/hunt"), ("/c/Missing/play/fight", "/c/Missing/hunt")):
            error(request(port, path), 404, "NOT_A_PAGE")
            check("way back from " + path, f'href="{back}">Back to ' in request(port, path)[1].decode(), True)
        for name in ("", "ab", LONG+"a", "A-B", "A B", "éxy", "a/b", "a.b", "a\\b"):
            error(request(port, CREATE, dict(name=name)), 400, "INVALID_NAME")
        for form in (dict(name=FIRST, rev=1), [("name", FIRST), ("name", SECOND)], dict(player=FIRST)):
            error(request(port, CREATE, form), 400, "INVALID_FORM")
    for name in (FIRST, SECOND, SHORT, LONG):
        target = sibling(save, name)
        with untouched(save, name):
            if name == LONG:
                unread(port, CREATE, dict(name=name), target)
            else:
                page = race(port, name)
                welcome(port, name, page)
            initial(target.read_bytes(), name)
    with untouched(save):
        directory(port, [FIRST, SECOND, SHORT, LONG])
        for name in (FIRST, SECOND):
            for path in ("catalog", "skills", "map", "weapons", "inventory", "storage", "rest",
                         "workshop", "training", "log", "travel-log", "explore", "hunt"):
                view(port, name, 1, "/" + path)


def crossed(port, save):
    path = f"/c/{FIRST}/play/allocate"
    with untouched(save):
        for name in (LONG, FIRST):
            error(request(port, CREATE, dict(name=name)), 409, "NAME_TAKEN")
        sheet = view(port, FIRST, 1, "/character")
        check("allocation forms", sorted(sheet.values(path, "attribute")), list("012345"))
        view(port, SECOND, 1, "/character")
        # Copy the first tab's real hidden controls into a submission to the second.
        copied = next({a["name"]: a["value"] for a in fields if a.get("type") == "hidden"}
                      for action, fields in sheet.forms if action == path)
        error(request(port, f"/c/{SECOND}/play/allocate", dict(copied, points=5)), 400, "WRONG_CHARACTER")
        for form in (SPEND, dict(SPEND, player=FIRST)):
            error(request(port, path, form), 400, "WRONG_CHARACTER")
        duplicate = [("player", FIRST), *SPEND.items(), ("player", SECOND)]
        error(request(port, path, duplicate), 400, "WRONG_CHARACTER")
        error(request(port, "/play/allocate", dict(player=FIRST, **SPEND)), 400, "INVALID_FORM")
        error(request(port, f"/c/{SECOND}/play/room", dict(player=FIRST, rev=1, site=3)),
              400, "WRONG_CHARACTER")
    target = sibling(save, FIRST)
    head, base = player(target.read_bytes())
    with untouched(save, FIRST):
        unread(port, path, dict(player=FIRST, **SPEND), target)
        compare_bytes(target.read_bytes(), head + b"PR11 0 5 0 0 0 0 0 " + patch(base, {0:2, 23:0}))
        attributes(port, FIRST, 5)
        attributes(port, SECOND, 0)
        return target.read_bytes()


def absent(port, name, rev):
    page = view(port, name, rev, "/sites")
    check("site gone", "No sites to visit" in page.html, True)
    for action in ("room", "abandon"):
        error(request(port, f"/c/{name}/play/{action}", dict(player=name, rev=rev, site=3)),
              404, "NOT_FOUND")


def clear(port, save, spent):
    name = FIRST
    target = sibling(save, name)
    prefix = f"/c/{name}/play/"
    with untouched(save):
        compare_bytes(target.read_bytes(), spent)
        attributes(port, name, 5)
        error(request(port, CREATE, dict(name=name)), 409, "NAME_TAKEN")
        error(request(port, prefix+"allocate", dict(player=name, **SPEND)), 409, "STALE_FORM")
        error(request(port, prefix+"allocate", dict(player=name, rev=2, attribute=0, points=1)),
              400, "INSUFFICIENT_ATTRIBUTE_POINTS")
        error(request(port, prefix+"tutorial", dict(player=name, rev=2, step=2)), 400, "INVALID_STEP")
    with untouched(save, name):
        page = view(port, name, 2, "/play/tutorial", step=14)
        check("skip", page.values(prefix+"tutorial", "step"), [])
        check("saved skip", target.read_bytes().split()[3], b"14")
    with untouched(save):
        error(request(port, prefix+"tutorial", dict(player=name, rev=3, step=14)), 400, "TUTORIAL_COMPLETE")
        error(request(port, prefix+"room", dict(player=name, rev=3, site="")), 400, "INVALID_FORM")
    with untouched(save, name):
        room = view(port, name, 3, "/play/room", site=3)
        for label in ("Site cleared", "Site #3", "Field Mouse", "Spent 50 turns"):
            check(label, label in room.html, True)
        check("first charge", base_fields(target.read_bytes())[:2], [4, 64750])
    with untouched(save):
        absent(port, name, 4)
        check("room replay", journal(view(port, name, 4, "/room-log").html), journal(room.html))
    return journal(room.html)


def abandon(port, save):
    name = SECOND
    target = sibling(save, name)
    with untouched(save, name):
        view(port, name, 1, "/play/tutorial", step=1)
        check("guide saved", target.read_bytes().split()[3], b"1")
        view(port, name, 2, "/play/abandon", site=3)
        check("no charge", base_fields(target.read_bytes())[1], 86400)
        for node in (0, 1):
            view(port, name, 3+node, "/play/gather", node=node, turns=300)
        fields = base_fields(target.read_bytes())
        check("exhausted", fields[24:30], [0]*6)
        check("only six each", fields[42:45], [6, 6, 0])
        view(port, name, 5, "/play/unequip", slot=102)
        check("no bonus", api(port, name, "hp")["maxHp"], 100)
        view(port, name, 6, "/play/discard", item=BUCKLER[0]+18, quantity=1, stash=0)
        view(port, name, 7, "/play/travel", destination=0)
        check("town", base_fields(target.read_bytes())[17:19], [0, 1])


def revisit(port, save, log):
    with untouched(save):
        check("saved battle", journal(view(port, FIRST, 4, "/room-log").html), log)
        error(request(port, f"/c/{FIRST}/play/room", dict(player=FIRST, rev=3, site=3)),
              409, "STALE_FORM")
        check("paid once", api(port, FIRST, "turns")["currentTurns"], 64750)
        absent(port, FIRST, 4)
        check("still in town", "Millbrook" in view(port, SECOND, 8).html, True)
    with untouched(save, SECOND):
        view(port, SECOND, 8, "/play/travel", destination=1)
    with untouched(save):
        absent(port, SECOND, 9)
        raw = sibling(save, SECOND).read_bytes()
        check("return", base_fields(raw)[17:20], [1, 0, NOW])
        check("empty rack", rack(2) in raw, True)
        check("empty nodes", base_fields(raw)[24:30], [0]*6)
        for node in range(3):
            error(request(port, f"/c/{SECOND}/play/gather", dict(player=SECOND, rev=9, node=node, turns=30)),
                  404, "NOT_FOUND")
        check("still discarded", "Wayfinder Buckler" in view(port, SECOND, 9, "/equipment").html, False)
        check("no battle", "No room battles yet" in view(port, SECOND, 9, "/room-log").html, True)


def corruptions(raw, spent, cleared):
    # A revision-one file can be compared to creation wholesale. Use a real
    # second revision to exercise the ordinary decoder beyond that check.
    head, base = player(spent)
    second = (tracked(2, 136), 4000, 40, 1)
    cases = {
        "wrong_file": raw,
        "old_root": ROOT,
        "empty_file": b"",
        "missing_grant": raw.replace(rack(2, [BUCKLER]), rack(2)),
        "not_equipped": raw.replace(rack(2, [BUCKLER]), rack(2, [(*BUCKLER[:3], 0)])),
        "truncated": raw[:-1],
        "extra_line": raw + raw,
        "bad_name": patch(raw, {0:"A-B"}),
        "future": patch(spent, {1:NOW+1}),
        "invalid_step": patch(spent, {2:4}),
        "leading_zero": patch(spent, {2:"00"}),
        "duplicate_header": head + spent,
        "duplicate_serial": head.replace(rack(2, [BUCKLER]), rack(3, [BUCKLER, BUCKLER])) + base,
        "occupied_offhand": head.replace(rack(2, [BUCKLER]), rack(3, [BUCKLER, second])) + base,
        "rare_grant": head.replace(rack(2, [BUCKLER]), rack(2, [(BUCKLER[0]+1, 4000, 40, 1)])) + base,
        "bad_durability": head.replace(b"4000 40", b"4001 40") + base,
        "empty_site": head + b" ".join(base.split()[:-6] + [b"0", b"0"]) + b"\n",
    }
    for key, fields in [
        ("zero_revision", {0:0}), ("excess_points", {23:1}), ("extra_ore", {24:7}),
        ("sage", {28:1}), ("reused_id", {251:3}), ("wrong_site", {251:5, 274:4}),
        ("wrong_mouse", {279:2}), ("elite", {280:1}), ("prefix", {281:1}), ("room", {282:2}),
    ]:
        cases[key] = head + patch(base, fields)
    # A PR6 completed room may retain its report, never its live site.
    check("cleared suffix", cleared.split()[-3:], [b"0"]*3)
    cases["resurrected"] = cleared.rsplit(b" ", 3)[0] + (
        " 1 " + " ".join(map(str, SITE)) + " 0 0\n").encode()
    for name, data in cases.items():
        if name not in ("wrong_file", "old_root", "empty_file", "bad_name"):
            cases[name] = b"PR14 " + name.encode() + b" " + data.split(b" ", 2)[2]
    return cases


def damaged(binary, assets, save, spent):
    cases = corruptions(sibling(save, SHORT).read_bytes(), spent, sibling(save, FIRST).read_bytes())
    for name, data in cases.items():
        sibling(save, name).write_bytes(data)
    with untouched(save), resume(binary, assets, save, NOW) as port:
        for name in cases:
            try:
                error(request(port, f"/c/{name}/"), 503, "CHARACTER_UNAVAILABLE")
                error(request(port, f"/c/{name}/play/allocate", dict(player=name, **SPEND)),
                      503, "CHARACTER_UNAVAILABLE")
            except AssertionError as exc:
                raise AssertionError(f"{name}: {exc}") from exc
            attributes(port, SHORT, 0)
        ok(request(port, "/"))
        view(port, SECOND, 9, "/")
    return len(cases)


def failed_writes(port, save):
    # Use the same unprivileged Linux environment as the storage tests.
    # This exercises the warning before replacement. A later directory
    # sync failure can also reach it, even if the new bytes are visible.
    if os.geteuid() == 0:
        return
    with untouched(save):
        mode = save.parent.stat().st_mode & 0o777
        save.parent.chmod(0o500)
        try:
            for path, form in [(CREATE, dict(name="Birch")),
                               (f"/c/{FIRST}/play/allocate", dict(player=FIRST, **SPEND))]:
                response = request(port, path, form)
                error(response, 503, "SAVE_UNCONFIRMED")
                check("reopen after uncertain save",
                      b'The change may have been saved. <a href="/characters">Reopen your character</a>' in response[1], True)
        finally:
            save.parent.chmod(mode)
        view(port, FIRST, 1, "/character")
        check("no new name", sibling(save, "Birch").exists(), False)


def run(binary, assets):
    with fixture(ROOT) as save, preserved(save):
        with resume(binary, assets, save, NOW) as port:
            home = ok(request(port, "/"))
            check("directory link", "/characters" in Page(home).links, True)
            create_all(port, save)
            failed_writes(port, save)
            old = Page(ok(request(port, "/rest")))
            check("original form", old.values("/play/rest", "rev"), ["1"])
            check("original scope", old.values("/play/rest", "player"), [])
            stats = json.loads(ok(request(port, "/api/v1/player/attributes")))
            check("old vitality", stats["attributes"]["vitality"], 5)
        with resume(binary, assets, save, NOW) as port:
            spent = crossed(port, save)
        with resume(binary, assets, save, NOW) as port:
            log = clear(port, save, spent)
            abandon(port, save)
        with resume(binary, assets, save, NOW) as port:
            revisit(port, save, log)
            check("old game", ok(request(port, "/")), home)
        with untouched(save), resume(binary, assets, save, NOW + TICK) as port:
            page = view(port, SHORT, 1, "/sites")
            check("expired", page.values(f"/c/{SHORT}/play/room", "site"), [])
            error(request(port, f"/c/{SHORT}/play/room", dict(player=SHORT, rev=1, site=3)),
                  410, "SITE_DECAYED")
            absent(port, SECOND, 9)
        rejected = damaged(binary, assets, save, spent)
    for invalid in (ROOT[:-1], spent):
        with fixture(invalid) as save:
            refused_start(binary, assets, save, NOW, "INVALID_SAVE")
    return dict(characters=4, corruptions=rejected, passed=[
        "duplicate", "lost_create", "crossed_forms", "lost_allocation", "tutorial", "room",
        "abandon", "discard", "return", "expiry", "isolation", "legacy"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: arrival_restart.py BINARY ASSETS")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
