"""Check the whole first page independently of the actions that precede it."""
import gzip
import json

from check import server, token
from rows import RECORDINGS, load, query, tables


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


def main():
    if query("SELECT current_database();") != [b"pocketrealm_parity"]:
        raise ValueError("expected the disposable database")
    changes = []
    for step in recording("player")["steps"]:
        changes.extend(step.get("setup", []))
        if step["name"] == "game-bootstrap":
            break
        changes.extend(step["rows"])
    else:
        raise ValueError("no bootstrap step")
    load(tables(), changes)
    request, = step["requests"]
    expected, = step["responses"]
    who = recording("players")["users"][request["who"]]
    with server("./standstill") as one:
        one.tokens[who["id"]] = token(who["id"], accountId=who["accountId"], username=who["username"], role=who["role"])
        status, actual, _ = one.ask(request["method"], request["url"], who["id"])
        if status != expected["status"]:
            raise AssertionError(f"unexpected status {status}")
        errors = list(differences(expected["json"], actual))
        if errors:
            raise AssertionError(f"{len(errors)} differences, first paths " + ", ".join(errors[:20]))
        print("Bootstrap status and all 15 projections match the recorded player")


if __name__ == "__main__":
    main()
