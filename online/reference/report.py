"""Inspect recordings or regenerate the human-readable route matrix. No Docker needed."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE / "recordings"


def read(name):
    with gzip.open(ROOT / (name + ".json.gz"), "rt", encoding="utf-8") as f:
        return json.load(f)


def names():
    return sorted(p.name.removesuffix(".json.gz") for p in ROOT.glob("*.json.gz")
                  if p.name not in {"world.json.gz", "players.json.gz", "migrated.json.gz"})


def matcher(included):
    # Literal mounts such as /guild/search win over /guild/:id.
    by_method = defaultdict(list)
    for route in sorted(included, key=lambda r: r.count(":")):
        method, path = route.split()
        pattern = "/".join("[^/]+" if part.startswith(":") else re.escape(part)
                           for part in path.split("/"))
        by_method[method].append((re.compile(pattern), route))

    def resolve(request):
        path = urlsplit(request["url"]).path
        for pattern, route in by_method[request["method"]]:
            if pattern.fullmatch(path):
                return route
        raise ValueError(f"Request absent from the permitted route inventory: {request['method']} {path}")
    return resolve


def outcome(reply):
    obj = reply.get("json")
    code = None
    if isinstance(obj, dict):
        error = obj.get("error")
        code = error.get("code") if isinstance(error, dict) else obj.get("code")
    return str(reply["status"]) + (" " + code if isinstance(code, str) else "")


def collect():
    manifest = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
    match = matcher(manifest["included"])
    results = {route: defaultdict(list) for route in manifest["included"]}
    stats = Counter()
    races = []
    for name in names():
        suite = read(name)
        assert suite["suite"] == name and suite["steps"]
        seen = set()
        for step in suite["steps"]:
            label = name + "/" + step["name"]
            assert label not in seen, label
            seen.add(label)
            stats["steps"] += 1
            stats["deliveries"] += sum(map(len, step["messages"].values()))
            stats["rows"] += len(step["rows"])
            for row in step["rows"]:
                assert row["before"] != row["after"], label
            if len(step["requests"]) > 1:
                races.append((label, [outcome(r) for r in step["responses"]], len(step["rows"])))
            assert step["requests"], label
            for req, reply in zip(step["requests"], step["responses"], strict=True):
                if "event" in req or req.get("handshake"):
                    assert reply is None
                    stats["handshakes" if req.get("handshake") else "emits"] += 1
                    continue
                assert ("json" in reply) != ("text" in reply), label
                assert req["url"].startswith("/") and not req["url"].startswith("//"), label
                assert re.fullmatch(r"49b2bb4e-0000-4000-8000-[a-f0-9]{12}",
                                    req["headers"]["x-request-id"]), label
                route = match(req)
                results[route][outcome(reply)].append(label)
                stats["http"] += 1
                stats[reply["status"] // 100] += 1
    stats["success"] = sum(any(x.startswith("2") for x in outcomes) for outcomes in results.values())
    stats["observed"] = sum(bool(x) for x in results.values())
    return manifest, results, stats, races


def check_coverage(collected):
    manifest, results, stats, races = collected
    assert len(results) == len(set(manifest["included"])) == 246
    assert len(manifest["excluded"]) == 32
    assert not set(results).intersection(manifest["excluded"])
    assert set(names()) == {path.stem for path in (HERE / "cases").glob("*.mjs")}
    assert stats["handshakes"] >= 3
    # Check actual outcomes on each protected route. A generic 400 cannot
    # substitute for an authentication, role or season refusal.
    for route, guards in manifest["guards"].items():
        required = set()
        if "authenticate" in guards:
            required.update(["401 UNAUTHORIZED", "401 INVALID_TOKEN"])
        if "requireAdmin" in guards:
            required.add("403 FORBIDDEN")
        if "requireActiveSeason" in guards:
            required.update(["403 SEASON_ENDED", "503 SEASON_STATE_UNAVAILABLE"])
        assert required.issubset(results[route]), (route, required - set(results[route]))
    assert {"gifts", "guild", "pvp", "boss", "expedition", "casino"}.issubset(
        name.split("/")[0] for name, _, _ in races)
    assert {"503", "200"}.issubset(results["GET /health/ready"])
    missing = {k for k, v in results.items() if not any(s.startswith("2") for s in v)}
    # The original returns a post-commit BigInt serialization error for both.
    broken = {"POST /api/v1/guild/:id/specialization/" + op for op in ("select", "respec")}
    # These need a payment service or a code from the Discord bot. The recording has neither.
    outside = {"POST /api/v1/premium/checkout", "POST /api/v1/premium/confirm", "POST /api/v1/discord/link"}
    assert missing == broken | outside, missing
    for route in broken:
        assert results[route].get("500 INTERNAL_ERROR"), route
    return stats


def matrix(collected):
    manifest, results, stats, races = collected
    lines = [
        "# Recorded outcomes", "",
        f"PocketRealm `49b2bb4e` exposed {len(results) + len(manifest['excluded'])} Express routes. "
        f"The [inventory](recordings/routes.json) gives each exclusion and its reason.",
        "",
        f"The fixtures exercise **{stats['observed']} of {len(results)}** in-scope routes. "
        f"**{stats['success']}** returned at least one 2xx response. "
        f"{stats['http']:,} HTTP requests, {stats['handshakes']} refused Socket.IO connections "
        f"and {stats['emits']} client events produced "
        f"{stats['deliveries']:,} observed deliveries and {stats['rows']:,} row changes. "
        "Counts exclude fixture setup and opening presence messages.", "",
        "Each row lists observed status and error codes. A dash means there is no recording of that kind. "
        "Several validation messages can share one code. Use `python -m online.reference.report --route "
        "'POST /api/v1/zones/travel'` for the individual case names and `--show journey/fight` "
        "for the full request, response, events and row values.", "",
        "## Simultaneous requests", "",
        "Responses are in request order. The row count covers the whole group.", "",
        "| Case | Replies | Changed rows |", "| --- | --- | ---: |",
    ]
    lines += [f"| `{name}` | {', '.join(answers)} | {rows} |" for name, answers, rows in races]
    lines += ["", "## HTTP routes", "",
              "| Route | 2xx | Observed refusals and failures |", "| --- | --- | --- |"]
    for route in sorted(results, key=lambda r: r.split()[::-1]):
        outcomes = sorted(results[route])
        ok = ", ".join(o for o in outcomes if o.startswith("2")) or "—"
        bad = ", ".join(o.replace("_", "\\_") for o in outcomes if not o.startswith("2")) or "—"
        lines.append(f"| `{route}` | {ok} | {bad} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    one = parser.add_mutually_exclusive_group()
    one.add_argument("--show", metavar="SUITE[/CASE]")
    one.add_argument("--route", metavar="METHOD_AND_PATH")
    one.add_argument("--write", action="store_true")
    one.add_argument("--check", action="store_true")
    one.add_argument("--gaps", type=Path, metavar="STATIC_INVENTORY")
    args = parser.parse_args()
    if args.show:
        name, _, case = args.show.partition("/")
        if name not in names():
            parser.error("unknown suite")
        data = read(name)
        if case:
            data = next((s for s in data["steps"] if s["name"] == case), None)
            if data is None:
                parser.error("unknown case")
        print(json.dumps(data, indent=2))
    elif args.route or args.gaps:
        _, results, _, _ = collect()
        if args.route:
            if args.route not in results:
                parser.error("use a route template from recordings/routes.json")
            print(json.dumps(results[args.route], indent=2))
        else:
            # Advisory only. Shared callees, caught exceptions and impossible states
            # can appear in the static inventory. Never infer reachability here.
            source = json.loads(args.gaps.read_text(encoding="utf-8-sig"))
            for route, outcomes in results.items():
                missing = sorted({str(r["status"]) + " " + r["code"] for r in source[route] if r.get("code")}
                                 - set(outcomes))
                if missing:
                    print(route, *missing, sep=" | ")
    else:
        collected = collect()
        page = matrix(collected)
        dest = HERE / "COVERAGE.md"
        if args.write:
            dest.write_text(page, encoding="utf-8", newline="\n")
        elif args.check:
            if dest.read_text(encoding="utf-8") != page:
                raise SystemExit("matrix stale, regenerate COVERAGE.md")
            stats = check_coverage(collected)
            print(f"{stats['observed']} routes, {stats['http']} HTTP requests, guard checks passed")
        else:
            print(page)


if __name__ == "__main__":
    main()
