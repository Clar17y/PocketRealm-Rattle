"""Private fixed-clock campaigns. Run python3 -B realm/checks/rotations_restart.py BINARY ASSETS."""
from html import escape
from pathlib import Path
import re
import sys
from urllib.parse import urlencode

from arrival_restart import FIRST, ROOT, SECOND, Page, scoped, sibling, unread, untouched, view
from compare import canonical, check, encode, request
from hunt_compare import compare_bytes
from hunt_restart import patch
from lifecycle import HERO, MAX_REV, NOW, error, fixture, frame, ok, preserved, refused_start, reject
from talents_restart import BUY, GUIDE, RESET, book, prepare, race, revised
from upgrade import resume


LIST = "/templates"
POST = "/play/template-"
NAME = """雪 <b>"&'+% = 🐉"""
EFFECT = """火 <i>"&'+% = 冰"""


def slot(normal=0, condition=0, resource=0, threshold=0, effect="", then=50):
    return dict(normal=normal, condition=condition, resource=resource, threshold=threshold,
                effect=effect, then=then)


def record(number, name, *slots, created=NOW, updated=None):
    fields = [number, created, created if updated is None else updated, name.encode().hex(), len(slots)]
    for s in slots:
        fields.extend([s["normal"], s["condition"], s["resource"], s["threshold"],
                       s["effect"].encode().hex() or "-", s["then"]])
    return " ".join(map(str, fields))


def library(next_id, active, *rows):
    return (f"PR16 {next_id} {active} {len(rows)} " + " ".join(rows) + " ").encode("ascii")


class Editor(Page):
    """Keep the controls in document order, including selected option values."""
    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if self.controls is None:
            return
        if tag == "select":
            self.controls[-1]["options"] = []
        if tag == "option":
            option = dict(attrs)
            field = self.controls[-1]
            if "disabled" not in option:
                field["options"].append(option["value"])
            if "selected" in option:
                check("multiple selections", "value" in field, False)
                field["value"] = option["value"]


def screen(response, rev, player="", unlocked=()):
    html = scoped(response, player, rev).html if player else ok(response)
    page = Editor(html)
    prefix = f"/c/{player}" if player else ""
    actions = [*range(12), *unlocked]
    choices = dict(normal=actions, condition=range(9), resource=range(3), then=[50, *actions])
    for path, fields in page.forms:
        if not path.startswith(prefix + POST):
            continue
        check("editable revision", rev < MAX_REV, True)
        header = ([("player", player)] if player else []) + [("rev", str(rev))]
        check(path, [(f["name"], f["value"], f["type"]) for f in fields[:len(header)]],
              [(key, value, "hidden") for key, value in header])
        for field in fields:
            key = field["name"]
            if key in choices:
                check(path + " " + key, sorted(map(int, field["options"])), sorted(choices[key]))
            if key == "name":
                check("editor name limit", field["maxlength"], "40")
    return page


def form(page, op, rev, player="", **defaults):
    """Find exactly one matching form. Do not silently collapse duplicate fields."""
    path = (f"/c/{player}" if player else "") + POST + op
    expected = ([("player", player)] if player else []) + [("rev", str(rev))]
    expected.append(("terms", "0-0-0"))
    expected.extend((key, str(value)) for key, value in defaults.items())
    rows = [[(f["name"], f["value"]) for f in fields] for p, fields in page.forms if p == path]
    check(f"{path} expected {expected} in {rows}", rows.count(expected), 1)
    return path, dict(expected)


def submit(port, pair, unlocked=(), **changes):
    path, body = pair
    response = request(port, path, body | changes)
    page = screen(response, int(body["rev"]) + 1, body.get("player", ""), unlocked)
    check(path + " receipt", 'role="status"' in page.html, True)
    return page


def link(page, path):
    check(path, path in page.links, True)
    return path


def escaped(page, text):
    check("raw markup", text in page.html, False)
    check("escaped data", escape(text).replace("&#x27;", "&#39;") in page.html, True)


def picks(page, *names):
    labels = re.findall(r'<strong class="rotation-pick">([^<]+)</strong>', page.html)
    check("preview order", [label.split(" · ")[0] for label in labels], list(names))


def journey(binary, assets):
    # A rejected PR1 edit and all previews leave even the file identity alone.
    with fixture(encode(1, HERO)) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                page = screen(request(port, LIST), 1)
                picks(page, "Light Attack")
                path, body = form(page, "new", 1, name="", **slot())
                error(request(port, path, body | dict(name="Bad", normal=12)), 400, "ACTION_UNAVAILABLE")
            page = submit(port, (path, body), name="  Dawn  ")
            first = record(1, "Dawn", slot())
            compare_bytes(save.read_bytes(), library(2, 1, first) + revised(ROOT, 2))
            form(page, "rename", 2, id=1, name="Dawn")
            reject(port, save, POST+"delete", dict(rev=2, id=1), 400, "ACTIVE_TEMPLATE")
            page = screen(request(port, link(page, LIST)), 2)
            link(page, LIST+"/1")
            page = submit(port, form(page, "new", 2, name="", **slot()), name="Dusk", normal=2)
            form(page, "activate", 3, id=2)
            second = record(2, "Dusk", slot(2))
            compare_bytes(save.read_bytes(), library(3, 1, first, second) + revised(ROOT, 3))

        later = NOW + 1
        with resume(binary, assets, save, later) as port:
            page = screen(request(port, LIST+"/1"), 3)
            page = submit(port, form(page, "rename", 3, id=1, name="Dawn"), name=" "+NAME+" ")
            escaped(page, NAME)
            form(page, "rename", 4, id=1, name=NAME)
            steps = [slot()]

            def verify(rev):
                edited = record(1, NAME, *steps, updated=later)
                compare_bytes(save.read_bytes(), library(3, 1, edited, second) + revised(ROOT, rev))

            verify(4)
            # Every rule goes through actual controls. Unused numeric values
            # from a previously selected resource rule must disappear on disk.
            rules = [slot(2, 1, 0, 100, then=7), slot(3, 2, 2, 0, then=8),
                     *(slot(6, kind, effect=EFFECT, then=9) for kind in range(3, 7)),
                     slot(10, 7, then=3), slot(11, 8, then=0)]
            rev = 4
            for index, rule in enumerate(rules, 1):
                values = rule if index <= 2 else rule | dict(resource=2, threshold=95)
                page = submit(port, form(page, "add", rev, id=1, **slot()), **values)
                steps.append(rule)
                rev += 1
                verify(rev)
                with preserved(save):
                    path = link(page, f"{LIST}/1/{index}")
                    edit = screen(request(port, path), rev)
                    form(edit, "replace", rev, id=1, at=index, **rule)
                    if rule["effect"]:
                        escaped(page, EFFECT)
                        escaped(edit, EFFECT)
            picks(page, "Light Attack", "Use Stamina Potion", "Use Mana Potion",
                  "Use Health Potion", "Use Health Potion", "Use Cleanse Potion",
                  "Use Cleanse Potion", "Use Resist Potion", "Use Elixir of Power")
            edit = screen(request(port, link(page, LIST+"/1/0")), rev)
            steps[0] = slot(1, 1, 1, 50, then=3)
            page = submit(port, form(edit, "replace", rev, id=1, at=0, **slot()), **steps[0])
            verify(rev+1)
            page = submit(port, form(page, "move", rev+1, id=1, at=1, to=2))
            steps[1], steps[2] = steps[2], steps[1]
            verify(rev+2)
            page = submit(port, form(page, "move", rev+2, id=1, at=0, to=1), to=8)
            steps[0], steps[8] = steps[8], steps[0]
            verify(rev+3)
            page = submit(port, form(page, "remove", rev+3, id=1, at=4))
            steps.pop(4)
            verify(rev+4)
            rev += 4

        switch = later + 1
        with resume(binary, assets, save, switch) as port:
            with preserved(save):
                page = screen(request(port, LIST), rev)
                escaped(page, NAME)
                picks(page, "Use Elixir of Power", "Use Mana Potion", "Use Stamina Potion",
                      "Use Health Potion", "Use Cleanse Potion", "Use Cleanse Potion",
                      "Use Resist Potion", "Defend")
                page = screen(request(port, link(page, LIST+"/2")), rev)
            page = submit(port, form(page, "activate", rev, id=2))
            first = record(1, NAME, *steps, updated=switch)
            second = record(2, "Dusk", slot(2), updated=switch)
            compare_bytes(save.read_bytes(), library(3, 2, first, second) + revised(ROOT, rev+1))
            picks(page, "Defend")  # Heavy Attack needs 35 stamina, the fixture has 18.
            reject(port, save, POST+"delete", dict(rev=rev+1, id=2), 400, "ACTIVE_TEMPLATE")
            page = screen(request(port, LIST+"/1"), rev+1)
            page = submit(port, form(page, "delete", rev+1, id=1))
            check("removed link", LIST+"/1" in page.links, False)
            compare_bytes(save.read_bytes(), library(3, 2, second) + revised(ROOT, rev+2))
            page = submit(port, form(page, "new", rev+2, name="", **slot()), name="Next")
            form(page, "activate", rev+3, id=3)
            third = record(3, "Next", slot(), created=switch)
            compare_bytes(save.read_bytes(), library(4, 2, second, third) + revised(ROOT, rev+3))
        with resume(binary, assets, save, switch+1) as port:
            error(request(port, LIST+"/1"), 404, "NOT_FOUND")
            page = screen(request(port, LIST+"/3"), rev+3)
            submit(port, form(page, "rename", rev+3, id=3, name="Next"))
            compare_bytes(save.read_bytes(), library(4, 2, second, third) + revised(ROOT, rev+4))


def refusals(binary, assets):
    raw = library(2, 1, record(1, "One", slot())) + ROOT
    new = dict(rev=1, name="Two", **slot())
    replace = dict(rev=1, id=1, at=0, **slot())
    with fixture(raw) as save, preserved(save), resume(binary, assets, save, NOW) as port:
        for suffix in ("/0", "/2", "/2/0", "/2/set", "/1/1", "/1/00"):
            error(request(port, LIST+suffix), 404, "NOT_FOUND")
        for op, fields in [("activate", {}), ("rename", dict(name="X")), ("delete", {}),
                           ("add", slot()), ("set", slot()), ("replace", dict(at=0, **slot())),
                           ("remove", dict(at=0)), ("move", dict(at=0, to=1))]:
            error(request(port, POST+op, dict(rev=1, id=2, **fields)), 404, "NOT_FOUND")
        for op, data in (("new", new), ("replace", replace)):
            for key, value in data.items():
                missing = [(k, v) for k, v in data.items() if k != key]
                duplicate = [*data.items(), (key, value)]
                for bad in (missing, duplicate):
                    error(request(port, POST+op, bad), 400, "INVALID_FORM")
            for bad in [dict(normal="-1"), dict(rev="01"), dict(then=2**32),
                        dict(threshold=""), dict(resource="1.0"), dict(extra=1)]:
                error(request(port, POST+op, data | bad), 400, "INVALID_FORM")
            for bad in [slot(50), slot(0, 1, then=51)]:
                error(request(port, POST+op, data | bad), 400, "UNKNOWN_ACTION")
            for bad in [slot(12), slot(0, 1, then=12), slot(12, 1, then=51)]:
                error(request(port, POST+op, data | bad), 400, "ACTION_UNAVAILABLE")
            for bad in [slot(then=3), slot(condition=1), slot(0, 1, 3, then=7),
                        slot(0, 2, 0, 101, then=7), slot(0, 3, then=3), slot(0, 9, then=3)]:
                error(request(port, POST+op, data | bad), 400, "INVALID_SLOT")
        for op, fields in [("replace", dict(at=1, **slot())), ("remove", dict(at=MAX_REV)),
                           ("move", dict(at=1, to=0)), ("move", dict(at=0, to=1))]:
            error(request(port, POST+op, dict(rev=1, id=1, **fields)), 400, "INVALID_SLOT")
        error(request(port, POST+"remove", dict(rev=1, id=1, at=0)), 400, "EMPTY_TEMPLATE")
        for bad in ("A\nB", "A\x00B"):
            error(request(port, POST+"new", new | slot(0, 4, effect=bad, then=3)), 400, "INVALID_SLOT")
        for name in ("   ", "🐉"*32+"x", "A\nB"):
            error(request(port, POST+"new", new | dict(name=name)), 400, "INVALID_TEMPLATE_NAME")
            error(request(port, POST+"rename", dict(rev=1, id=1, name=name)), 400, "INVALID_TEMPLATE_NAME")


def boundaries(binary, assets):
    # The longest texts of a form at the last revision. The encoded name
    # takes 64 UTF-16 units, beyond the browser's shorter input limit.
    data = dict(rev=MAX_REV-1, name="🐉"*32, **slot(3, 4, effect="火"*21+"x", then=0))
    whole = data | dict(effect="")
    whole["effect"] = "x" * (4096 - len(urlencode(whole)))
    check("request size", len(urlencode(whole)), 4096)
    with fixture(revised(ROOT, MAX_REV-1)) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                check("body limit", frame(port, POST+"new", whole | dict(effect=whole["effect"]+"x"))[0], 413)
                for bad in (whole, data | dict(effect=data["effect"]+"x")):
                    error(request(port, POST+"new", bad), 400, "INVALID_SLOT")
            screen(request(port, POST+"new", data), MAX_REV)
            row = record(1, data["name"], slot(3, 4, effect=data["effect"], then=0))
            compare_bytes(save.read_bytes(), library(2, 1, row) + revised(ROOT, MAX_REV))
        with preserved(save), resume(binary, assets, save, NOW) as port:
            for suffix in ("", "/1", "/1/0", "/1/set"):
                screen(request(port, LIST+suffix), MAX_REV)
            error(request(port, POST+"activate", dict(rev=MAX_REV, id=1)), 409, "REVISION_LIMIT")


def limits(binary, assets):
    expiry = NOW + 1
    for cap, raw in [(5, ROOT), (20, patch(ROOT, {4: expiry}))]:
        rows = []
        with fixture(raw) as save:
            with resume(binary, assets, save, NOW) as port:
                for number in range(1, cap+1):
                    name = f"Plan {number}"
                    ok(request(port, POST+"new", dict(rev=number, name=name, **slot())))
                    rows.append(record(number, name, slot()))
                rev = cap+1
                compare_bytes(save.read_bytes(), library(rev, 1, *rows) + revised(raw, rev))
                with preserved(save):
                    page = screen(request(port, LIST), rev)
                    check("capacity", page.values(POST+"new", "rev"), [])
                    error(request(port, POST+"new", dict(rev=rev, name="Extra", **slot())),
                          400, "TEMPLATE_LIMIT")
            with resume(binary, assets, save, expiry) as port:
                page = screen(request(port, LIST), rev)
                for number in range(1, cap+1):
                    link(page, f"{LIST}/{number}")
                ok(request(port, POST+"activate", dict(rev=rev, id=cap)))
                ok(request(port, POST+"set", dict(rev=rev+1, id=cap, **slot(3))))
                ok(request(port, POST+"delete", dict(rev=rev+2, id=1)))
                rows.pop(0)
                rows[-1] = record(cap, f"Plan {cap}", slot(3), updated=expiry)
                rev += 3
                next_id = cap+1
                extra = dict(rev=rev, name="Extra", **slot())
                if cap == 20:
                    # Nineteen remaining distinguishes expiry from a still-full Champion.
                    reject(port, save, POST+"new", extra, 400, "TEMPLATE_LIMIT")
                else:
                    ok(request(port, POST+"new", extra))
                    rows.append(record(next_id, "Extra", slot(), created=expiry))
                    next_id += 1
                    rev += 1
                compare_bytes(save.read_bytes(), library(next_id, cap, *rows) + revised(raw, rev))


def races(binary, assets):
    with fixture(ROOT) as save:
        attempts = [(POST+"new", dict(rev=1, name=name, **slot(i))) for i, name in enumerate(("A", "B"))]
        with resume(binary, assets, save, NOW) as port:
            winner, page = race(port, attempts)
            name = attempts[winner][1]["name"]
            first = record(1, name, slot(winner))
            compare_bytes(save.read_bytes(), library(2, 1, first) + revised(ROOT, 2))
            lost = form(Editor(page.html), "add", 2, id=1, **slot())
            unread(port, *lost, save)
            amended = record(1, name, slot(winner), slot())
            compare_bytes(save.read_bytes(), library(2, 1, amended) + revised(ROOT, 3))
        with preserved(save), resume(binary, assets, save, NOW, lost) as port:
            reject(port, save, *attempts[winner], 409, "STALE_FORM")
            page = screen(request(port, LIST+"/1"), 3)
            form(page, "remove", 3, id=1, at=1)


def named(binary, assets):
    first, second = f"/c/{FIRST}", f"/c/{SECOND}"
    power = (12,)  # Power Strike, unlocked by node 0.
    branch = slot(0, 2, 0, 0, then=12)
    starter = record(1, "Starter", slot())
    saved = library(3, 1, starter, record(2, NAME, branch, slot(12)))
    with fixture(ROOT) as save, preserved(save):
        a, b = sibling(save, FIRST), sibling(save, SECOND)
        with resume(binary, assets, save, NOW) as port:
            left = prepare(port, save, FIRST)
            right = prepare(port, save, SECOND)
            with untouched(save):
                page = screen(request(port, first+LIST), 7, FIRST)
                path, body = form(page, "new", 7, FIRST, name="", **slot())
                body["name"] = "Starter"
                error(request(port, second+POST+"new", body), 400, "WRONG_CHARACTER")
                error(request(port, path, {k: v for k, v in body.items() if k != "player"}),
                      400, "WRONG_CHARACTER")
                error(request(port, POST+"new", body), 400, "INVALID_FORM")
            with untouched(save, SECOND):
                page = screen(request(port, second+LIST), 7, SECOND)
                submit(port, form(page, "new", 7, SECOND, name="", **slot()), name="Other", normal=3)
                other = library(2, 1, record(1, "Other", slot(3)))
                compare_bytes(b.read_bytes(), other + revised(right, 8))
                view(port, SECOND, 8, GUIDE, step=14)
                compare_bytes(b.read_bytes(), other + revised(patch(right, {2: 14}), 9))
            with untouched(save, FIRST):
                view(port, FIRST, 7, BUY, node=0)
                home = view(port, FIRST, 8, GUIDE, step=4)
                link(home, first+LIST)
                at_four = patch(left, {2: 4})
                compare_bytes(a.read_bytes(), book(0) + revised(at_four, 9))
                reject(port, a, first+GUIDE, dict(player=FIRST, rev=9, step=5), 400, "INVALID_STEP")
                page = screen(request(port, first+LIST), 9, FIRST, power)
                page = submit(port, form(page, "new", 9, FIRST, name="", **slot()), power, name="Starter")
                compare_bytes(a.read_bytes(), library(2, 1, starter) + book(0) + revised(at_four, 10))
                page = screen(request(port, link(page, first+LIST)), 10, FIRST, power)
                page = submit(port, form(page, "new", 10, FIRST, name="", **slot()), power,
                              name=NAME, **branch)
                page = submit(port, form(page, "add", 11, FIRST, id=2, **slot()), power, normal=12)
                escaped(page, NAME)
                picks(page, "Power Strike", "Power Strike", "Light Attack")
                compare_bytes(a.read_bytes(), saved + book(0) + revised(at_four, 12))
                scoped(request(port, first+RESET, dict(player=FIRST, rev=12)), FIRST, 13)
                compare_bytes(a.read_bytes(), saved + book() + revised(at_four, 13, 14800))

        # Locked choices are still readable after restart. Metadata edits
        # are legal, but every proposed rotation must be fully unlocked.
        with resume(binary, assets, save, NOW) as port:
            with untouched(save):
                page = screen(request(port, first+LIST+"/2"), 13, FIRST)
                picks(page, "Defend", "Defend", "Light Attack")
                escaped(page, NAME)
                check("no partial add", page.values(first+POST+"add", "rev"), [])
                for op, fields in [("replace", dict(at=0, **slot())), ("remove", dict(at=1)),
                                   ("move", dict(at=0, to=1)), ("add", slot()), ("set", branch)]:
                    error(request(port, first+POST+op, dict(player=FIRST, rev=13, id=2, **fields)),
                          400, "ACTION_UNAVAILABLE")
            with untouched(save, FIRST):
                page = submit(port, form(page, "rename", 13, FIRST, id=2, name=NAME), name="Repair")
                page = submit(port, form(page, "activate", 14, FIRST, id=2))
                locked = library(3, 2, starter, record(2, "Repair", branch, slot(12)))
                compare_bytes(a.read_bytes(), locked + book() + revised(at_four, 15, 14800))
                page = screen(request(port, link(page, first+LIST+"/2/set")), 15, FIRST)
                page = submit(port, form(page, "set", 15, FIRST, id=2, **slot()), normal=7)
                picks(page, "Use Stamina Potion")
                repaired = library(3, 2, starter, record(2, "Repair", slot(7)))
                compare_bytes(a.read_bytes(), repaired + book() + revised(at_four, 16, 14800))
                home = view(port, FIRST, 16)
                check("manual guide", home.values(first+GUIDE, "step"), ["5", "14"])
                view(port, FIRST, 16, GUIDE, step=5)
                compare_bytes(a.read_bytes(), repaired + revised(patch(left, {2: 5}), 17, 14800))

        with untouched(save), resume(binary, assets, save, NOW) as port:
            picks(screen(request(port, first+LIST), 17, FIRST), "Use Stamina Potion")
            picks(screen(request(port, second+LIST), 9, SECOND), "Defend")
            error(request(port, second+LIST+"/2"), 404, "NOT_FOUND")
            picks(screen(request(port, LIST), 1), "Light Attack")
        return left


def corruptions():
    # Keep the suffix valid. Change individual tokens in a good one-slot prefix.
    row = record(1, "A", slot())
    header = library(2, 1, row)
    yield "pristine prefix", b"PR16 1 0 0 "
    yield "duplicate prefix", header + header
    yield "truncated", header.rsplit(b" ", 2)[0] + b" "
    yield "double space", header.replace(b" ", b"  ", 1)
    yield "too many", library(22, 1, *(record(i, "A", slot()) for i in range(1, 22)))
    yield "duplicate id", library(3, 1, row, row)
    yield "out of order", library(3, 1, record(2, "B", slot()), row)
    yield "creation order", library(3, 1, row, record(2, "B", slot(), created=NOW-1))
    yield "empty rotation", library(2, 1, record(1, "A"))
    yield "control in effect", library(2, 1, record(1, "A", slot(0, 4, effect="A\nB", then=3)))
    yield "long name", library(2, 1, record(1, "🐉"*33, slot()))
    for label, index, value in [
        ("next", 1, 1), ("overflow", 1, 2**32), ("inactive", 2, 0), ("missing active", 2, 2),
        ("count", 3, 2), ("id", 4, 0), ("leading zero", 4, "01"), ("signed", 4, "+1"),
        ("too early", 5, 946684799999), ("backwards", 6, NOW-1), ("future", 6, NOW+1),
        ("empty name", 7, "-"), ("control", 7, "0a"), ("uppercase", 7, "4A"),
        ("invalid utf8", 7, "ff"), ("odd", 7, "4"), ("slot count", 8, MAX_REV),
        ("unknown normal", 9, 50), ("missing then", 10, 1), ("unused resource", 11, 1),
        ("unused threshold", 12, 1), ("unused effect", 13, "41"), ("extra then", 14, 3),
    ]:
        fields = header.split()
        fields[index] = str(value).encode()
        yield label, b" ".join(fields) + b" "
    for label, bad in [("unknown then", slot(0, 1, then=51)), ("pool", slot(0, 1, 3, then=3)),
                       ("threshold", slot(0, 2, 1, 101, then=3)), ("effect", slot(0, 4, then=3)),
                       ("condition", slot(0, 9, then=3))]:
        yield label, library(2, 1, record(1, "A", bad))


def integrity(binary, assets, named_base):
    variants = list(corruptions())
    with fixture(ROOT) as save:
        for i, (label, prefix) in enumerate(variants):
            with fixture(prefix + ROOT) as bad:
                try:
                    refused_start(binary, assets, bad, NOW, "CLOCK_RANGE" if label == "future" else "INVALID_SAVE")
                except AssertionError as exc:
                    raise AssertionError(f"PR16 {label}: {exc}") from exc
            name = f"Broken{i}"
            sibling(save, name).write_bytes(prefix + named_base.replace(FIRST.encode(), name.encode(), 1))
        with untouched(save), resume(binary, assets, save, NOW) as port:
            for i in range(len(variants)):
                name = f"Broken{i}"
                path = f"/c/{name}"
                error(request(port, path+LIST), 503, "CHARACTER_UNAVAILABLE")
                data = dict(player=name, rev=7, name="New", **slot())
                error(request(port, path+POST+"new", data), 503, "CHARACTER_UNAVAILABLE")
            picks(screen(request(port, LIST), 1), "Light Attack")
    return len(variants)


def run(binary, assets):
    checks = (journey, refusals, boundaries, limits, races)
    for case in checks:
        case(binary, assets)
    named_base = named(binary, assets)
    count = integrity(binary, assets, named_base)
    return dict(passed=[case.__name__ for case in checks] + ["named", "tutorial", "integrity"],
                root_corruptions=count, named_corruptions=count)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: rotations_restart.py BINARY ASSETS")
    print(canonical(run(*(Path(arg).resolve() for arg in sys.argv[1:]))))
