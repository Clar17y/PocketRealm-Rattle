from hashlib import sha256
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "realm/checks"))
from token_restart import (check, envelope, error, fixture, forge, ok, packed, preserved,
                           project, reference, request, resume, town)


def quiet(html):
    """The smith greets visitors with another sentence after each start."""
    return re.sub("<bdi>“[^<]*”</bdi>", "", html)


def run(binary, assets):
    # Supply the board state after buying Protection in the existing stock
    # case, then try two pristine pairs of gloves with another sacrifice.
    plan = reference(ROOT / "game")["stock"]
    step = next(iter(project("stock", plan)))
    now, board = step.event["at"], step.event["after"]
    rev = step.rev + 1
    rows = []
    for target, sacrifice in [(21, 6), (1, 6), (21, 1), (1, 21)]:
        game = town(gear=2)
        game.update(rev=rev, character_xp=1_000_000, attributes=99, turn_at=now, carry=0, seed=1234)
        game["journey"]["gear"][5] = 1
        with fixture(envelope(board, packed(game))) as save:
            form = forge.proposal(rev, target, sacrifice)
            with resume(binary, assets, save, now) as port:
                quote = ok(request(port, f"/forge/{target}"))
                check("protection quoted", "target is protected" in quote, True)
                receipt = ok(request(port, forge.UP, form))
                check("protected miss", "Upgrade failed · Target protected" in receipt, True)
                check("debited once", receipt.count("Used Forge Protection"), 1)
                result = re.search(r'Result · <a href="([^"]+)">', receipt)
                check("result link", bool(result), True)
                url = result[1]
                equipment = ok(request(port, "/equipment"))
                ids = list(map(int, re.findall(r'id="gear-(\d+)"', equipment)))
                target_page = ok(request(port, f"/forge/{target}"))
                check("specific item", f"Common Rat Hide Gloves #{target}" in target_page, True)
                check("sacrifice gone", request(port, f"/forge/{sacrifice}")[0], 404)
                error(request(port, forge.UP, form), 409, "STALE_FORM")
                saved = save.read_bytes()
            with preserved(save), resume(binary, assets, save, now) as port:
                check("restart", quiet(ok(request(port, f"/forge/{target}"))), quiet(target_page))
            rows.append(dict(target=target, sacrifice=sacrifice, link=url, equipment=ids,
                             save_sha256=sha256(saved).hexdigest()))
    return dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), cases=rows)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: protected.py BINARY ASSETS")
    result = run(*(Path(x).resolve() for x in sys.argv[1:]))
    for row in result["cases"]:
        check("exact target link", row["link"], f'/forge/{row["target"]}')
    print(json.dumps(result, indent=2))
