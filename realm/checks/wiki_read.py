"""Read the rule wiki of a private game over loopback HTTP, alone and in a group.

Run with python3 -B wiki_read.py BINARY ASSETS. Every page must be the one that
wiki_replay.mjs compared with the original game. All names are synthetic, and the
report holds only counts.
"""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import sys

from arrival_restart import CREATE, FIRST, sibling
from compare import canonical, server as solo
from friend_restart import A, NAMES, expect, frame, guard, member, require, server
from lifecycle import CSP, NOW, fixture

RECORD = Path(__file__).resolve().parents[1] / "wiki/results/wiki_replay.json"
PAGES = {"/wiki" if name == "index" else "/wiki/" + name: page["sha256"]
         for name, page in json.loads(RECORD.read_text("utf-8"))["pages"].items()}
WRONG = ("/wiki/", "/wiki/combat", "/wiki/combat/", "/wiki/combat/damage/", "/wiki/combat/damage2",
         "/wiki/Combat/damage", "/wiki/pvp/damage")
# The transport may refuse these before the wiki sees them.
ODD = ("/wiki/combat//damage", "/wiki/combat/damage?page=2", "/wiki/%63ombat/damage",
       "/wiki/../wiki/combat/damage", "/wikipedia")
GAME = ("/", "/map", "/hunt", "/inventory", "/workshop", "/skills", "/settings")
FOOTER = '<a href="/wiki">Wiki</a></footer>'
ENTRANCE = '<a href="/wiki">Game Wiki</a>'


class Reader(HTMLParser):
    """All addresses of a page that has nothing to run, to load from elsewhere or to send."""

    def __init__(self, html):
        super().__init__()
        self.found = set()
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        require(tag not in ("script", "style", "form", "input", "button", "iframe", "object", "base"), "a page to read")
        for key, value in attrs:
            require(key != "style" and not key.startswith("on"), "plain markup")
            if key in ("href", "src"):
                require(value.startswith("/") and not value.startswith("//"), "address of this game")
                self.found.add(value)


def read(port, path, home, cookie):
    reply = frame(port, path, cookie=cookie)
    body, headers = expect(reply, 200), reply[1]
    require(headers["Content-Type"] == "text/html; charset=utf-8" and "Set-Cookie" not in headers
            and headers["Content-Security-Policy"] == CSP, "headers of a page")
    html = body.decode()
    _, start, rest = html.partition(f'<div class="row tools"><a href="{home}">Back to the game</a></div>')
    page, end, _ = rest.partition('</main><footer class="wrap">')
    require(start and end, "way back to the game")
    require(sha256(page.encode()).hexdigest() == PAGES[path], "the page that was compared")
    return Reader(html).found, body


def follow(port, home, cookie=None):
    """Open the index, then every address in every page. Return all pages."""
    waiting, pages, others = ["/wiki"], {}, set()
    while waiting:
        path = waiting.pop()
        if path not in pages:
            found, pages[path] = read(port, path, home, cookie)
            inside = {p for p in found if p == "/wiki" or p.startswith("/wiki/")}
            waiting.extend(inside)
            others |= found - inside
    require(set(pages) == set(PAGES), "a link to every page")
    require(others == {"/", home, "/style.css", "/sword.webp", "/manifest.json"}, "the other addresses")
    for path in others:
        require(frame(port, path)[0] in (200, 303), "an address that works")
    return pages


def refuse(port, cookie=None):
    for path in WRONG:
        html = expect(frame(port, path, cookie=cookie), 404, "NOT_FOUND").decode()
        require('href="/wiki">Back to the wiki</a>' in html, "way back to the wiki from " + path)
        Reader(html)
    for path in ODD:
        require(frame(port, path, cookie=cookie)[0] in (400, 403, 404), "odd address")
    for path in ("/wiki", "/wiki/combat/damage"):
        require(frame(port, path, dict(name="x"), cookie=cookie)[0] in (400, 403, 404, 405), "a form for the wiki")


def alone(app):
    with fixture() as save, solo(*app, save.parent, NOW) as port:
        require(ENTRANCE in expect(frame(port, "/characters"), 200).decode(), "wiki beside the characters")
        expect(frame(port, CREATE, dict(name=FIRST)), 200)
        for path in GAME:
            require(FOOTER in frame(port, f"/c/{FIRST}{path}")[2].decode(), "wiki below " + path)
        with guard(save):
            pages = follow(port, "/characters")
            refuse(port)
        # A page of the wiki needs no save.
        sibling(save, FIRST).write_bytes(b"invalid")
        with guard(save):
            require(frame(port, f"/c/{FIRST}/")[0] != 200, "damaged character")
            require(follow(port, "/characters") == pages, "the same pages")
    return pages


def together(app, pages):
    with fixture() as save, server(app, save) as live:
        for path in ("/login", "/register"):
            require(ENTRANCE in expect(frame(live.port, path), 200).decode(), "wiki at the door")
        with guard(save):
            seen = follow(live.port, "/")
            refuse(live.port)
        back = b'">Back to the game</a>'
        require({p: b.replace(b'"/' + back, b'"/characters' + back) for p, b in seen.items()} == pages, "one wiki for both kinds of games")
        client = live.login(A)
        for path in GAME:
            require(FOOTER in client.request(path)[2].decode(), "wiki below " + path)
        with guard(save):
            require(follow(live.port, "/", client.cookie) == seen, "the same pages for a member")
            refuse(live.port, client.cookie)
        member(save, A).write_bytes(b"invalid")
        with guard(save):
            require(client.request("/")[0] != 200, "damaged member")
            require(follow(live.port, "/", client.cookie) == seen, "the same pages")
        private = [*NAMES, *live.seen, live.scope, client.csrf, client.cookie.split("=")[1]]
        require(all(p and p.encode() not in body for p in private for body in seen.values()), "nothing about the group")


def run(binary, assets):
    app = binary.resolve(), assets.resolve()
    pages = alone(app)
    together(app, pages)
    return dict(pages=len(pages), wrongAddresses=len(WRONG) + len(ODD), bytes=sum(map(len, pages.values())),
                largestPage=max(map(len, pages.values())))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: wiki_read.py BINARY ASSETS")
    print(canonical(run(Path(sys.argv[1]), Path(sys.argv[2]))))
