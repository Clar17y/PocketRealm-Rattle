"""Inspect recordings or regenerate the human-readable route matrix. No Docker needed."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from .lab import SERVICE_SUITE

HERE = Path(__file__).resolve().parent
ROOT = HERE / "recordings"


def read(name):
    with gzip.open(ROOT / (name + ".json.gz"), "rt", encoding="utf-8") as f:
        return json.load(f)


def names(services=False):
    """The recorded suites without stand-ins for the services outside, or only those with them."""
    return sorted(p.name.removesuffix(".json.gz") for p in ROOT.glob("*.json.gz")
                  if p.name not in {"world.json.gz", "players.json.gz", "migrated.json.gz"}
                  and bool(SERVICE_SUITE.match(p.name)) == services)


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
    if isinstance(obj, dict) and reply["status"] >= 400:
        error = obj.get("error")
        code = error.get("code") if isinstance(error, dict) else obj.get("code")
    return str(reply["status"]) + (" " + code if isinstance(code, str) else "")


def collect(services=False):
    manifest = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
    routes = [*manifest["included"], *(manifest["excluded"] if services else [])]
    match = matcher(routes)
    results = {route: defaultdict(list) for route in routes}
    stats = Counter()
    races = []
    for name in names(services):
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


def unobserved(checklist, results):
    """Candidates of the static scanner by route, and those among them without an observation."""
    if set(checklist) != set(results):
        raise SystemExit("the checklist covers other routes than recordings/routes.json, repeat the audit")
    candidates = {route: {f"{r['status']} {r['code']}" for r in rows if r.get("code")}
                  for route, rows in checklist.items()}
    return candidates, {route: sorted(codes - set(results[route])) for route, codes in candidates.items()}


def check_refusals(manifest, results):
    """The checklist has to cover the same routes, and REFUSALS.md has to state its counts."""
    checklist = json.loads((HERE / "refusal-candidates.json").read_text(encoding="utf-8-sig"))
    candidates, missing = unobserved(checklist, results)
    guards = Counter(guard for names in manifest["guards"].values() for guard in names)
    total = sum(map(len, candidates.values()))
    remaining = sum(map(len, missing.values()))
    page = (HERE / "REFUSALS.md").read_text(encoding="utf-8")
    for pattern, count in [
        (r"the (\d+) authenticated\s", guards["authenticate"]), (r"(\d+) admin routes", guards["requireAdmin"]),
        (r"All (\d+) routes with the season guard", guards["requireActiveSeason"]),
        (r"found (\d+)\s", total), (r"(\d+) have a matching\s", total - remaining),
        (r"remaining (\d+) candidates", remaining),
    ]:
        assert re.findall(pattern, page) == [str(count)], f"REFUSALS.md must state {count} for {pattern}"
    groups = re.findall(r"^\| .+? \| (\d+) \| .+ \|$", page, re.M)
    assert sum(map(int, groups)) == remaining, "the groups in REFUSALS.md don't add up"


def check_coverage(collected):
    manifest, results, stats, races = collected
    assert len(results) == len(set(manifest["included"])) == 246
    assert len(manifest["excluded"]) == 32
    assert not set(results).intersection(manifest["excluded"])
    assert set(names()) | set(names(services=True)) == {path.stem for path in (HERE / "cases").glob("*.mjs")}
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


def table(results):
    lines = ["| Route | 2xx | Observed refusals and failures |", "| --- | --- | --- |"]
    for route in sorted(results, key=lambda r: r.split()[::-1]):
        outcomes = sorted(results[route])
        ok = ", ".join(o for o in outcomes if o.startswith("2")) or "—"
        bad = ", ".join(o.replace("_", "\\_") for o in outcomes if not o.startswith("2")) or "—"
        lines.append(f"| `{route}` | {ok} | {bad} |")
    return lines


def matrix(collected, services):
    manifest, results, stats, races = collected
    _, answered, sent, _ = services
    asked = {route: outcomes for route, outcomes in answered.items() if outcomes}
    lines = [
        "# Recorded outcomes", "",
        f"PocketRealm `49b2bb4e` exposed {len(results) + len(manifest['excluded'])} Express routes. "
        f"The [inventory](recordings/routes.json) gives each exclusion and its reason.",
        "",
        f"The fixtures exercise **{stats['observed']} of {len(results)}** in-scope routes. "
        f"**{stats['success']}** returned at least one 2xx response. "
        f"The recordings hold {stats['http']:,} HTTP requests, {stats['handshakes']} refused Socket.IO connections "
        f"and {stats['emits']} client events. {stats['deliveries']:,} socket events and {stats['rows']:,} row changes "
        "followed them. A few of these rows the recorder changed itself, to compete with a request. "
        "Counts exclude fixture setup and opening presence messages.", "",
        "Each row lists observed status and error codes. A dash means there is no recording of that kind. "
        "Several validation messages can share one code. Use `python -m online.reference.report --route "
        "'POST /api/v1/zones/travel'` for the individual case names and `--show journey/fight` "
        "for the recorded request, response, events and row values.", "",
        "## Simultaneous requests", "",
        "Responses are in request order. The row count covers the whole group.", "",
        "| Case | Replies | Changed rows |", "| --- | --- | ---: |",
    ]
    lines += [f"| `{name}` | {', '.join(answers)} | {rows} |" for name, answers, rows in races]
    lines += ["", "## HTTP routes", "", *table(results), "",
              "## With stand-ins for the services outside", "",
              "These suites run with keys for payments, push messages and Discord, whose "
              "[stand-ins](README.md#payments-push-messages-and-discord) answer in the lab. "
              f"They hold {sent['http']:,} HTTP requests to {len(asked)} routes, "
              f"{len(set(asked) & set(manifest['excluded']))} of them among the {len(manifest['excluded'])} "
              "that the other suites leave out.", "", *table(asked)]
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
        if name not in {*names(), *names(services=True)}:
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
            _, others, _, _ = collect(services=True)
            if args.route not in others:
                parser.error("use a route template from recordings/routes.json")
            print(json.dumps({**results.get(args.route, {}), **{
                outcome + " with stand-ins": cases for outcome, cases in others[args.route].items()}}, indent=2))
        else:
            # Advisory only. Shared callees, caught exceptions and impossible states
            # can appear in the static inventory. Never infer reachability here.
            _, missing = unobserved(json.loads(args.gaps.read_text(encoding="utf-8-sig")), results)
            for route, codes in missing.items():
                if codes:
                    print(route, *codes, sep=" | ")
    else:
        collected = collect()
        page = matrix(collected, collect(services=True))
        dest = HERE / "COVERAGE.md"
        if args.write:
            dest.write_text(page, encoding="utf-8", newline="\n")
        elif args.check:
            if dest.read_text(encoding="utf-8") != page:
                raise SystemExit("matrix stale, regenerate COVERAGE.md")
            stats = check_coverage(collected)
            check_refusals(*collected[:2])
            print(f"{stats['observed']} routes, {stats['http']} HTTP requests, guard checks passed")
        else:
            print(page)


if __name__ == "__main__":
    main()
