"""Exercise workshop upgrades and retries across actual Linux process restarts."""
from pathlib import Path
import re
import sys

from compare import canonical, check, entries, request
from lifecycle import HERO, NOW, fixture, ok, preserved, refused_start, reject
from upgrade import play, resume
from work_bench import skill, town, verify_receipt
from work_compare import encode

CRAFT = "/play/craft"
USE = "/play/use"
SELL = "/play/sell-goods"


def one_save(save):
    check("only realm.save", [entry.name for entry in entries(save)], ["realm.save"])


def commit(port, save, state, path, message, **controls):
    form = dict(rev=state["rev"], **controls)
    state["rev"] += 1
    verify_receipt(request(port, path, form), state["rev"], message)
    check("committed PR3", save.read_bytes(), encode(state, "PR3"))
    one_save(save)
    return path, form


def journey(binary, assets):
    state = town(HERO, 7)
    state["bout"] = [NOW, 0, 6, 11, 14]
    with fixture(encode(state, "PR1")) as save:
        with preserved(save), resume(binary, assets, save, NOW) as port:
            ok(request(port, "/workshop"))
            reject(port, save, CRAFT, dict(rev=7, recipe=2, quantity=1), 400, "INSUFFICIENT_ITEMS")
            reject(port, save, USE, dict(rev=7, item=2), 404, "NOT_FOUND")
            reject(port, save, SELL, dict(rev=7, item=2, quantity=1), 404, "NOT_FOUND")
        one_save(save)

        # An ordinary PR1 action still publishes PR2, retaining the saved bout.
        with resume(binary, assets, save, NOW) as port:
            state.update(rev=8, turns=950, zone=1, discovered_at=NOW)
            for node in state["nodes"]:
                node["remaining"] = 80
            play(port, save, "travel", state, destination=1)
            state.update(rev=9, turns=830, seed=2_726_892_157, character_xp=6)
            state["stock"] = [0, 0, 4, 0, 0, 2]
            state["nodes"][2]["remaining"] = 76
            state["skills"][2] = skill(20)
            play(port, save, "gather", state, node=2, turns=120)
            state.update(rev=10, zone=0, previous=1)
            retry = play(port, save, "travel", state, destination=0)

        with preserved(save), resume(binary, assets, save, NOW + 1, retry) as port:
            check("can craft", 'action="/play/craft"' in ok(request(port, "/workshop")), True)
            reject(port, save, CRAFT, dict(rev=10, recipe=2, quantity=3), 400, "INSUFFICIENT_ITEMS")
            reject(port, save, USE, dict(rev=10, item=2), 404, "NOT_FOUND")
            reject(port, save, SELL, dict(rev=10, item=2, quantity=1), 404, "NOT_FOUND")
        one_save(save)

        # Only this successful craft starts both clocks, one second after gathering.
        at = NOW + 1000
        with resume(binary, assets, save, at) as port:
            state.update(turns=821, turn_at=at, character_xp=9, work=[skill(0, at), skill(12, at)])
            state["stock"][2] = 0
            state["goods"][2] = 2
            retry = commit(port, save, state, CRAFT, "Crafted 2 × Minor Health Potion · +12 Alchemy XP"
                           " · +3 character XP · Spent 10 turns · 821 remaining", recipe=2, quantity=2)
        with resume(binary, assets, save, at, retry) as port:
            state.update(hp=85, hp_at=at)
            state["goods"][2] -= 1
            retry = commit(port, save, state, USE, "Used Minor Health Potion · +50 HP · 85 / 125 HP", item=2)
        with resume(binary, assets, save, at, retry) as port:
            state["goods"][2] -= 1
            state["gold"] = 2
            retry = commit(port, save, state, SELL, "Sold 1 × Minor Health Potion · +2 gold", item=2, quantity=1)
        with preserved(save), resume(binary, assets, save, at, retry) as port:
            reject(port, save, USE, dict(rev=13, item=2), 404, "NOT_FOUND")
            check("liquidated", "Minor Health Potion" in ok(request(port, "/inventory")), False)
        one_save(save)


def stocked():
    # Distinct old dates expose a write of the bounded projection or a slot swap.
    ago = NOW - 3 * 31_536_000_000
    state = town(dict(HERO, turn_at=ago, hp_at=NOW - 500, stamina_at=ago, mana_at=ago), 30)
    state.update(stock=[2, 3, 4, 5, 6, 7], goods=[1, 2, 3, 4, 5, 6, 7],
                 skills=[skill(0, ago - i) for i in range(3)],
                 work=[dict(xp=10_000 + i, window=10_000, reset_at=ago + 111 + i, points=9)
                       for i in range(2)])
    return state


def recipes(port, expected):
    page = ok(request(port, "/workshop"))
    codes = re.findall(r'<input type="hidden" name="recipe" value="(\d+)">', page)
    check("visible recipes", sorted(map(int, codes)), list(expected))
    check("usable forms", page.count('action="/play/craft"'), len(expected))


def old_discovery(binary, assets):
    # Only the first visit is old. The selected recipe should be visible
    # before a PR2 save contains workshop records, then disappear at zero stock.
    state = town(HERO, 11)
    state.update(previous=1, discovered_at=NOW - 3 * 31_536_000_000, stock=[2] * 6)
    with fixture(encode(state, "PR2")) as save:
        with resume(binary, assets, save, NOW) as port:
            with preserved(save):
                recipes(port, range(7))
            state.update(turns=995, character_xp=2)
            state["stock"][0] = 0
            state["goods"][0] = 1
            state["work"][0] = skill(8)
            retry = commit(port, save, state, CRAFT,
                           "Crafted 1 × Copper Ingot · +8 Refining XP · +2 character XP · Spent 5 turns · 995 remaining",
                           recipe=0, quantity=1)
        with preserved(save), resume(binary, assets, save, NOW, retry) as port:
            recipes(port, range(1, 7))


def long_idle(binary, assets):
    for slot, recipe, name, trade, gain, share in (
        (0, 0, "Copper Ingot", "Refining", 8, 2),
        (1, 2, "Minor Health Potion", "Alchemy", 6, 1),
    ):
        state = stocked()
        with fixture(encode(state, "PR3")) as save:
            with resume(binary, assets, save, NOW) as port:
                with preserved(save):
                    recipes(port, range(7))
                    ok(request(port, "/skills"))
                    inventory = ok(request(port, "/inventory"))
                    check("raw stacks", inventory.count('action="/play/sell"'), 6)
                    check("crafted stacks", inventory.count('action="/play/sell-goods"'), 7)
                state["gold"] = 7
                state["goods"][6] = 0
                retry = commit(port, save, state, SELL, "Sold 7 × Cut Amber · +7 gold", item=6, quantity=7)
            with resume(binary, assets, save, NOW, retry) as port:
                state.update(hp=85, hp_at=NOW)
                state["goods"][2] -= 1
                retry = commit(port, save, state, USE, "Used Minor Health Potion · +50 HP · 85 / 125 HP", item=2)
            with resume(binary, assets, save, NOW, retry) as port:
                recipes(port, range(7))
                state.update(turns=64_795, turn_at=NOW, character_xp=share)
                state["stock"][recipe] -= 2
                state["goods"][recipe] += 1
                state["work"][slot].update(xp=10_000 + slot + gain, window=gain, reset_at=NOW)
                retry = commit(port, save, state, CRAFT, f"Crafted 1 × {name} · +{gain} {trade} XP"
                               f" · +{share} character XP · Spent 5 turns · 64,795 remaining",
                               recipe=recipe, quantity=1)
            with preserved(save), resume(binary, assets, save, NOW, retry) as port:
                recipes(port, range(1, 7) if recipe == 0 else range(7))
            one_save(save)

    # Half of the 10,000 XP leave three quarters of the rate, for twelve hours after the first of them.
    state = stocked()
    for trade in state["work"]:
        trade.update(window=5_000, reset_at=NOW)
    with fixture(encode(state, "PR3")) as save, preserved(save):
        for later, rates in ((43_199_999, ["75"]), (43_200_000, [])):
            with resume(binary, assets, save, NOW + later) as port:
                for path, count in (("/recipes/1", 1), ("/workshop", 2)):
                    check("reduced XP rate", re.findall(r"XP rate (\d+)%", ok(request(port, path))), rates*count)
                listed = re.findall(r"<h2>(?:Refining|Alchemy) · .*?XP rate (\d+)%", ok(request(port, "/skills")), re.S)
                check("listed XP rate", listed, (rates or ["100"])*2)


def malformed(binary, assets):
    with fixture(encode(stocked(), "PR3")) as save:
        with preserved(save), resume(binary, assets, save, NOW) as port:
            for path, form in [
                (CRAFT, dict(rev=30, recipe=0)),
                (CRAFT, dict(rev=30, recipe="00", quantity=1)),
                (CRAFT, dict(rev=30, recipe=0, quantity=2**32)),
                (USE, dict(rev=30, item=2, quantity=1)),
                (USE, [("rev", 30), ("item", 2), ("item", 2)]),
                (SELL, dict(rev=30, item=1, quantity=-1)),
                (SELL, dict(item=1, quantity=1)),
            ]:
                reject(port, save, path, form, 400, "INVALID_FORM")
            reject(port, save, USE, dict(rev=30, item=3), 400, "COMBAT_ONLY")
            reject(port, save, SELL, dict(rev=30, item=0, quantity=2), 400, "INVALID_QUANTITY")
        one_save(save)


def invalid_saves(binary, assets):
    def refuse(raw, reason):
        with fixture(raw) as save:
            refused_start(binary, assets, save, NOW, reason)
            one_save(save)

    raw = encode(stocked(), "PR3")
    for damaged in (raw[:-1], raw.rsplit(b" ", 1)[0] + b"\n", raw[:-1] + b" 0\n",
                    raw.replace(b"PR3", b"PR2"), raw[:-2] + b"\xff\n"):
        refuse(damaged, "INVALID_SAVE")
    for key, value, reason in (
        ("xp", 2**32, "INVALID_SAVE"), ("xp", 1_000_000_001, "INVALID_STATE"),
        ("window", 1_000_000_001, "INVALID_STATE"), ("points", 1_000_000_001, "INVALID_STATE"),
        ("reset_at", NOW + 1, "CLOCK_RANGE"), ("reset_at", 946_684_799_999, "CLOCK_RANGE"),
    ):
        for slot in range(2):
            state = stocked()
            state["work"][slot][key] = value
            refuse(encode(state, "PR3"), reason)
    state = stocked()
    state["goods"][-1] = 1_000_001
    refuse(encode(state, "PR3"), "INVALID_STATE")


CASES = (journey, old_discovery, long_idle, malformed, invalid_saves)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: work_restart.py BINARY ASSET_DIR")
    binary, assets = (Path(arg).resolve() for arg in sys.argv[1:])
    for case in CASES:
        case(binary, assets)
    print(canonical({"passed": [case.__name__ for case in CASES]}))
