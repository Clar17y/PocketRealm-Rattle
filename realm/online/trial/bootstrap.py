"""Compare the first page and premium status with their recorded replies and public rows."""
import gzip
import json

from check import server, token
from rows import RECORDINGS, load, query, snapshot, tables


def recording(name):
    with gzip.open(RECORDINGS / (name + ".json.gz")) as file:
        return json.load(file)


def differences(expected, actual, path=""):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for k in expected:
            if k in actual:
                yield from differences(expected[k], actual[k], path + "." + k)
            else:
                yield path + "." + k + " missing"
        if actual.keys() - expected.keys():
            yield path + " extra fields"
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            yield path + " length"
        for i, (a, b) in enumerate(zip(expected, actual)):
            yield from differences(a, b, f"{path}[{i}]")
    elif expected != actual or isinstance(expected, bool) != isinstance(actual, bool):
        yield path


def ask(who, url):
    with server("./standstill") as one:
        one.tokens[who["id"]] = token(who["id"], accountId=who["accountId"], username=who["username"], role=who["role"])
        status, actual, _ = one.ask("GET", url, who["id"])
    if status != 200:
        raise AssertionError(f"{url} unexpected status {status}")
    return actual


def check(names, suite, name):
    changes = []
    for step in recording(suite)["steps"]:
        changes.extend(step.get("setup", []))
        if step["name"] == name:
            break
        changes.extend(step["rows"])
    else:
        raise ValueError(f"missing {suite}/{name}")
    if step["rows"]:
        raise ValueError(f"{suite}/{name} is no longer a read-only fixture")
    load(names, changes)
    before = snapshot(names)
    request, = step["requests"]
    expected, = step["responses"]
    who = recording("players")["users"][request["who"]]
    if request["method"] != "GET" or expected["status"] != 200:
        raise ValueError(f"{name} expected a successful GET")
    actual = ask(who, request["url"])
    errors = list(differences(expected["json"], actual))
    if errors:
        raise AssertionError(f"{name} {len(errors)} differences, first paths " + ", ".join(errors[:20]))
    after = snapshot(names)
    changed = [table for table in names if after[table] != before[table]]
    if changed:
        raise AssertionError(f"{name} changed tables " + ", ".join(changed))
    print(f"{name} status, {len(actual)} projections and {len(names)} public tables match")


def check_events(names):
    # The recorded first page has no active events. Place its reader outside and then inside
    # the zone of a recorded event to check both filtering and the full event view.
    step = next(s for s in recording("overview")["steps"] if s["name"] == "events")
    event, = (row for row in step["rows"] if row["table"] == "world_events")
    players = recording("players")
    who = players["users"][step["requests"][0]["who"]]
    player, = (c["after"] for c in players["setup"] if c["table"] == "players" and c["after"]["id"] == who["id"])
    zone = event["after"]["zone_id"]
    assert zone and zone != player["current_zone_id"]
    move = {"table": "players", "before": player, "after": {**player, "current_zone_id": zone}}
    for changes, expected in [([event], []), ([event, move], step["responses"][0]["json"]["events"])]:
        load(names, changes)
        actual = ask(who, "/api/v1/game/bootstrap")["zoneEvents"]
        assert not list(differences({"events": expected}, actual)), "zone event mismatch"
    print("Bootstrap filters by zone and returns the complete recorded event")


def main():
    if query("SELECT current_database();") != [b"pocketrealm_parity"]:
        raise ValueError("expected the disposable database")
    names = tables()
    check(names, "player", "game-bootstrap")
    check(names, "admin", "premium-status-before")
    check(names, "admin", "premium-status-after")
    check_events(names)


if __name__ == "__main__":
    main()
