"""Compare JSON member order in two website captures. Values belong to replay."""
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


GET = """combat/logs combat/logs/:id combat/sites player player/skills resources hp/rest/estimate
         skillpoints game/bootstrap zones boss/active boss/:id chat/history admin/analytics/latency"""
POST = """combat/sites/:id/round skillpoints/allocate admin/player/attributes admin/player/level admin/player/xp
          admin/set-skill-levels exploration/start gathering/mine admin/encounter/spawn equipment/equip crafting/craft
          expedition/:id/auto-resolve pvp/challenge friends/:id/spar admin/premium/grant"""
ROUTES = {(method, path): re.compile("/api/v1/" + path.replace(":id", "[^/]+"))
          for method, names in [("GET", GET), ("POST", POST)] for path in names.split()}


def answers(root):
    for capture in root.rglob("record.jsonl"):
        with capture.open(encoding="utf-8") as lines:
            for line in lines:
                row = json.loads(line)
                if row.get("status") == 200 and "answer" in row:
                    yield row["method"], row["url"], row["answer"]
    if (root / "knock.json").exists():
        for row in json.loads((root / "knock.json").read_text(encoding="utf-8")):
            if row["status"] == 200:
                yield row["method"], row["address"], row["answer"]


def shapes(root):
    orders = defaultdict(set)

    def visit(route, path, value):
        if isinstance(value, dict):
            # Material totals are an unordered map keyed by item ID.
            if not path.endswith(".materialTotals"):
                orders[route, path].update(combinations(value, 2))
            for key, item in value.items():
                visit(route, path + "." + key, item)
        elif isinstance(value, list):
            for item in value:
                visit(route, path + "[]", item)

    for method, url, body in answers(root):
        for route, pattern in ROUTES.items():
            if route[0] == method and pattern.fullmatch(urlsplit(url).path):
                try:
                    value = json.loads(body) if isinstance(body, str) else body
                except json.JSONDecodeError:
                    if len(body.encode()) < 400_000:
                        raise
                    break  # Website captures have a response size limit.
                visit(route, "", value)
                break
    return orders


def reversed_paths(expected, actual):
    """Where the candidate has ever turned two names round that the original always sends in one order."""
    # Optional fields and random drops vary. Compare the relative order of co-occurring names.
    return {key for key in expected.keys() & actual.keys()
            if any((b, a) in actual[key] and (b, a) not in expected[key] for a, b in expected[key])}


def main(original, candidate):
    expected, actual = shapes(original), shapes(candidate)
    common = expected.keys() & actual.keys()
    missing = ROUTES.keys() - {route for route, path in common if not path}
    for route in sorted(missing):
        print("no matching response", *route)
    failures = reversed_paths(expected, actual)
    for route, path in sorted(failures):
        print("order", *route, path or ".")
    print(len(common), "matched shapes,", len(failures), "different paths,", len(missing), "missing routes")
    return int(bool(failures or missing))


if __name__ == "__main__":
    raise SystemExit(main(*map(Path, sys.argv[1:])))
