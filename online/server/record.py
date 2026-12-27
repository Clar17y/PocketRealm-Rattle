"""Turn complete step outputs into public records. Never learn exceptions from a replay."""
import ast
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import controls
from steps import (ARCHIVES, COMPARE, CUTS, HERE, REALM, RECOVERY, RESULTS, ROOT, STEPS, catalogue, digest, expected,
                   inputs, named, read, sources, trial_cases, trials)


def encode(data):
    return json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"


def save(path, data):
    path.write_text(encode(data), encoding="utf8", newline="\n")


def test_labels():
    targets = []
    for tree in ("online", "storage", "foreign"):
        for rule in (REALM / tree).rglob("BUILD.bazel"):
            body = rule.read_text(encoding="utf8")
            if re.search(r"(?m)^\s*proved\s*=\s*False", body) or (
                    tree != "foreign" and re.search(r"(?m)^\s*proves_on_build\s*=\s*False", body)):
                raise ValueError(f"disabled proof in {rule}")
            for name in re.findall(r'rattle_test\(\s*name\s*=\s*"(\w+)"', body):
                targets.append(f"//{rule.parent.relative_to(ROOT).as_posix()}:{name}")
    return sorted(targets)


def proof(events, bin_dir):
    if list(bin_dir.rglob("*.verdict.axioms")):
        raise ValueError("unexpected verdict axioms")
    programs = {}
    for program in ("online", "standstill"):
        path = bin_dir / "realm/online/app" / program
        programs[program] = digest(path)
        if programs[program] != digest(path.with_suffix(".verdict")):
            raise ValueError(f"verdict mismatch for {program}")
    passed = []
    with events.open(encoding="utf8") as stream:
        for row in map(json.loads, stream):
            if "testSummary" in row:
                if row["testSummary"]["overallStatus"] != "PASSED":
                    raise ValueError("test did not pass")
                passed.append(row["id"]["testSummary"]["label"])
    if not passed or sorted(passed) != test_labels():
        raise ValueError("missing or repeated test result")
    return {"tests": sorted(passed), "programs": programs, "axioms": []}


# These two unpaired item deltas follow PostgreSQL snapshot key order. The lab
# attaches them after all paired rows. Both full item images must still match.
ITEM_PAIRS = ("crafting-forge-reroll-no-turns-retry-3", "crafting-forge-upgrade-no-turns-retry-3")
OPPOSITE = {"/rows/1": "/rows/2", "/rows/2": "/rows/1"}


def item_order(groups, steps):
    for group in groups:
        if group["suite"] != "versions" or group["step"] not in steps:
            yield group
            continue
        pair = [field for field in group["fields"] if field["path"] in OPPOSITE]
        if (len(pair) != 2 or {f["path"] for f in pair} != OPPOSITE.keys()
                or any(f.get("delete", f.get("update")) != "items" for f in pair)):
            raise ValueError("expected exactly two named item mutations")
        yield dict(group, fields=[dict(f, path=OPPOSITE.get(f["path"], f["path"])) for f in group["fields"]])


def season_tie(groups):
    # Equal scores sort by descending freshly generated player UUID. The account
    # view and the two archives must all reflect the same order in every category.
    paths = {("admin-seasons-merge-1", "/rows/71/after/leaderboard_ranks"): 2,
             ("admin-seasons-merge-1", "/rows/72/after/leaderboard_ranks"): 1,
             ("auth-season-archives-a", "/responses/0/json/archives/0/leaderboardRanks"): 2}
    categories = {key: set() for key in paths}
    result = []
    for group in groups:
        if group["suite"] != "seasons":
            result.append(group)
            continue
        fields = []
        for field in group["fields"]:
            prefix, _, category = field["path"].rpartition("/")
            key = group["step"], prefix
            if key not in paths or field["actual"] != paths[key] or field["expected"] != {"$absent": True}:
                raise ValueError("review the named season tie")
            categories[key].add(category)
            fields.append(dict(field, actual=3 - paths[key]))
        result.append(dict(group, fields=fields))
    first, second, account = categories.values()
    if not (len(first) == 17 and first == second == account):
        raise ValueError("incomplete season tie")
    return result


def replay(lines, groups, suites):
    errors = named.check(lines, groups)
    swapped = [step for step in ITEM_PAIRS if any(s == "versions" and c == step and path in OPPOSITE
                                                  for _, s, c, path in errors)]
    reversed_tie = any(s == "seasons" and c == "admin-seasons-merge-1" for _, s, c, _ in errors)
    if swapped:
        groups = list(item_order(groups, swapped))
    if reversed_tie:
        groups = season_tie(groups)
    if swapped or reversed_tie:
        errors = named.check(lines, groups)
    if errors:
        raise ValueError(f"replay exceptions changed: {errors[:8]}")
    totals = {}
    for line in lines:
        if match := named.SUMMARY.fullmatch(line.strip()):
            name, steps, fields, changed = match.groups()
            totals[name] = dict(steps=int(steps), fields=int(fields), changed=int(changed))
    if {k: v["steps"] for k, v in totals.items()} != {k: v["steps"] for k, v in suites.items()}:
        raise ValueError("missing suite or wrong step count")
    if swapped:
        totals["versions"]["reversed_items"] = swapped
    if reversed_tie:
        totals["seasons"]["reversed_tie"] = True
    return totals


def one(pattern, text):
    matches = re.findall(pattern, text, re.M)
    if len(matches) != 1:
        raise ValueError(f"expected one result matching {pattern}")
    return matches[0]


def rule_records():
    return {area: read(REALM / area / "results" / (file + ".json"))
            for file, (area, *_) in COMPARE.items() if area in {"mail", "pvp", "friends"}}


def comparison(text):
    api, *rules = [named.decode(line) for line in text.splitlines() if line.startswith("{")]
    expected_rules = rule_records()
    if (api["different"] != 0 or api["compared"] != sum(api["codes"].values())
            or api["requests"] != api["compared"] + api["rules"] + api["needsState"] + api["unreadable"]
            or any(r["compared"] is not True for r in rules)
            or encode(rules) != encode(list(expected_rules.values()))):
        raise ValueError("comparison did not match")
    return {"api": api["compared"], "routes": api["routes"], "generated": api["generated"],
            "routed": api["rules"], "state": api["needsState"], "unreadable": api["unreadable"],
            "live": int(one(r"^(\d+) native comparisons passed$", text)),
            "letters": int(one(r"^(\d+) letters equal to emailService.ts$", text)),
            **{name: result["rows"] for name, result in zip(expected_rules, rules)}}


def storm_result(text):
    seed, players, requests, maximum, kills, lost = one(
        r"^seed (\d+) players (\d+) requests (\d+) max ([\d.]+) events .* SIGKILL (\d+) abandoned (\d+) faults 0$", text)
    probes = int(one(r"^lost COMMIT probes ([1-9]\d*)$", text))
    audits = re.findall(r"^audit (\d+) kills \d+ waves (\d+) requests 0 faults$", text, re.M)
    if ([k for k, _ in audits] != ["0", "0", "1", "2", "2"] or audits[-1][1] != requests or
            re.search(r"^(?:FAULT |audit .* [1-9]\d* faults$)", text, re.M)):
        raise ValueError("incomplete or failed storm audit")
    return dict(seed=int(seed), players=int(players), requests=int(requests), maximum=float(maximum),
                kills=int(kills), abandoned=int(lost), probes=probes, audits=len(audits))


def scale_result(cmd, text):
    _, _, size, mode = cmd.split()
    n = int(size)
    if mode == "end":
        portions = re.findall(r"^end (\d+) remaining (\d+) seconds ([\d.]+)$", text, re.M)
        if len(portions) < 2 or portions[-1][1] != "0":
            raise ValueError("missing season-end restart")
        before = 25
        for index, (part, left, _) in enumerate(portions):
            if int(part) != index or int(left) >= before:
                raise ValueError("missing or stalled season-end portion")
            before = int(left)
        return dict(characters=n, mode=mode, remaining=[int(left) for _, left, _ in portions],
                    seconds=[float(t) for _, _, t in portions])
    if int(one(r"^(\d+) characters$", text)) != n:
        raise ValueError("wrong ranking population")
    summaries = re.findall(r"^public-summary ([\d.]+) ms$", text, re.M)
    jobs = re.findall(r"^weekly job \d+ ([\d.]+) s$", text, re.M)
    if len(summaries) != (2 if n == 1000 else 1) or len(jobs) != (2 if mode == "weekly" else 0):
        raise ValueError("missing or repeated ranking measurement")
    result = dict(characters=n, mode=mode, summary_ms=list(map(float, summaries)), weekly_seconds=list(map(float, jobs)))
    if n == 1000:
        alone, busy = one(r"^8 ranking reads, one worker waiting, ordinary action alone / busy ms ([\d.]+) ([\d.]+)$", text)
        result.update(alone_ms=float(alone), busy_ms=float(busy))
    return result


def portions(label, text):
    rows = re.findall(rf"^{label} (\d+) remaining (\d+) seconds ([\d.]+)$", text, re.M)
    return [dict(merged=int(n), left=int(left), seconds=float(t)) for n, left, t in rows]


def backlog(text):
    blocked, free, expeditions, logs, sites, seconds = one(
        r"^(\d+) blocked before (\d+) free, (\d+) expeditions, (\d+) logs beside (\d+) sites, seconds ([\d.]+)$", text)
    transfers = portions("free characters merged", text)
    if not transfers or not math.isclose(sum(p["seconds"] for p in transfers), float(seconds)):
        raise ValueError("missing backlog measurement")
    statements = int(one(r"^all blocked, expedition lock observed, statements (\d+)$", text))
    return dict(blocked=int(blocked), free=int(free), expeditions=int(expeditions), logs=int(logs), sites=int(sites),
                portions=transfers, blocked_statements=statements)


def delayed_merge(text):
    reply, seconds = one(r"^startup objects \[\['t', 't', 't'\]\] delayed merge 200 (.+) seconds ([\d.]+)$", text)
    body = ast.literal_eval(reply)
    if not isinstance(body, dict) or body.get("merged") != 0 or body.get("errors") != ["1 characters remaining"]:
        raise ValueError("unexpected delayed merge result")
    return dict(merged=body["merged"], errors=body["errors"], seconds=float(seconds))


CASE_OK = re.compile(r"^ok (\w+) \([\d.]+ s\)$", re.M)


def core_results(text):
    # check.py prints its observations before the corresponding success line.
    # Keep only timings, never raw server logs or account identifiers.
    patterns = {
        "strangers": r"while one player waited, (\d+) actions of another took at most (\d+) ms, a read (\d+) ms",
        "lost": r"cut (\w+) the COMMIT: one action, one receipt, (\d+) ms",
        "killed": r"killed inside the COMMIT: undone, done again, (\d+) ms",
        "gone": r"away for 1\.5 s: found the receipt after (\d+) ms\n  "
                r"away for good: the answer after (\d+) s is that the result is unknown\n  "
                r"ready again (\d+) ms after it came back",
        "circle": r"server retried a deadlock after (\d+) ms",
    }
    observations = {}
    start = 0
    for case in CASE_OK.finditer(text):
        name = case[1]
        if name in patterns:
            pattern = "^  " + patterns[name] + "$"
            all_matches = re.findall(pattern, text, re.M)
            if (name in observations or len(all_matches) != (len(CUTS) if name == "lost" else 1)
                    or re.findall(pattern, text[start:case.start()], re.M) != all_matches):
                raise ValueError(f"missing, repeated or misplaced core result for {name}")
            observations[name] = all_matches
        start = case.end()
    if observations.keys() != patterns.keys() or tuple(cut for cut, _ in observations["lost"]) != CUTS:
        raise ValueError("incomplete core results")
    actions, slowest, read = observations["strangers"][0]
    receipt, unknown, ready = observations["gone"][0]
    return dict(other_actions=int(actions), slowest_ms=int(slowest), read_ms=int(read),
                cut_ms={cut: int(ms) for cut, ms in observations["lost"]}, killed_ms=int(observations["killed"][0]),
                receipt_ms=int(receipt), unknown_seconds=int(unknown), ready_ms=int(ready), deadlock_ms=int(observations["circle"][0]))


def bootstrap_results(text):
    matches = re.findall(r"^([\w-]+) status, (\d+) projections and (\d+) public tables match$", text, re.M)
    visible, zones = one(r"^Bootstrap keeps equipped stash and overflow, (\d+) visible items and (\d+) wild zones in order$", text)
    one(r"^Bootstrap filters by zone and returns the complete recorded event$", text)
    one(r"^Bootstrap clears a stale encounter site and writes nothing else$", text)
    if ([name for name, _, _ in matches] != ["game-bootstrap", "premium-status-before", "premium-status-after"]
            or any(tables != "87" for _, _, tables in matches)):
        raise ValueError("incomplete first page comparison")
    return dict(projections={name: int(count) for name, count, _ in matches}, tables=87, visible=int(visible), zones=int(zones))


def bootstrap_expected():
    def archive(name):
        with gzip.open(ARCHIVES / (name + ".json.gz")) as stream:
            return json.load(stream)

    projections = {}
    for suite, names in (("player", ["game-bootstrap"]), ("admin", ["premium-status-before", "premium-status-after"])):
        steps = archive(suite)["steps"]
        for name in names:
            step, = [s for s in steps if s["name"] == name]
            projections[name] = len(step["responses"][0]["json"])
    zones = sum(zone["zone_type"] == "wild" for zone in archive("world")["zones"].values())
    return dict(projections=projections, tables=87, visible=200, zones=zones)


def trial_results(text):
    runs = trials()
    markers = list(re.finditer(r"^(BEGIN|PASS) (.*)$", text, re.M))
    if [m.groups() for m in markers] != [(kind, cmd) for cmd in runs for kind in ("BEGIN", "PASS")]:
        raise ValueError("incomplete trials")
    cases = {}
    result = dict(runs=runs, cases=cases, storm=[], load=[], scale=[], merge=[], recovery={})
    for begin, end in zip(markers[::2], markers[1::2]):
        cmd = begin[2]
        script = cmd.split()[0]
        part = text[begin.end():end.start()]
        if cmd in RECOVERY:
            observed = [line for line in part.splitlines() if line in RECOVERY[cmd]]
            if observed != RECOVERY[cmd]:
                raise ValueError(f"missing or repeated recovery result in {cmd}")
            result["recovery"][cmd] = observed
        if script in ("check.py", "people.py", "rounds.py"):
            cases[script] = CASE_OK.findall(part)
            if script == "check.py":
                result["core"] = core_results(part)
            elif script == "rounds.py":
                events = re.findall(r"^(trial|ok) (\w+)(?: \([\d.]+ s\))?$", part, re.M)
                if events != [(event, name) for name in cases[script] for event in ("trial", "ok")]:
                    raise ValueError("incomplete rounds trial")
        elif script == "bootstrap.py":
            result["bootstrap"] = bootstrap_results(part)
        elif script == "statements.py":
            rows = re.findall(r"^\| (.+?) \| (\d+) \| (\d+) \| (\d+) \|$", part, re.M)
            cases[script] = [label for label, *_ in rows]
            result["statements"] = {label: list(map(int, values)) for label, *values in rows}
        elif script == "measure.py":
            result["load"].append(named.decode(one(r'^\{"workers":.*\}$', part)))
        elif script == "storm.py":
            result["storm"].append(storm_result(part))
        elif script == "awards_scale.py":
            result["scale"].append(scale_result(cmd, part))
        elif cmd == "office.py ./online integration":
            result["delayed_merge"] = delayed_merge(part)
        elif cmd == "office.py ./online winners":
            count, statements, seconds = one(
                r"^(\d+) winners, only new peaks unlock, statements (\d+) seconds ([\d.]+)$", part)
            result["roulette"] = dict(winners=int(count), statements=int(statements), seconds=float(seconds))
        elif cmd == "office.py ./online":
            result["merge"] = portions("large portion", part)
        elif cmd == "office.py ./online repairs":
            result["backlog"] = backlog(part)
    if cases != trial_cases() or result["recovery"] != RECOVERY:
        raise ValueError("missing or repeated trial case")
    return result


def faults(text):
    plan = controls.plan()
    storm = storm_result(text)
    if (storm["players"], storm["seed"], storm["kills"]) != (40, 51, 2):
        raise ValueError("wrong storm control run")
    if (sorted(re.findall(r"^caught (\w+) [1-9]\d*$", text, re.M)) != plan["storm.py"]
            or sorted(re.findall(r"^(\w+) detected by (\w+)$", text, re.M)) != sorted(plan["check.py"].items())
            or text.splitlines().count("letter detected by deferred refusal") != 1
            or re.findall(r"^settlement (.+)$", text, re.M) != ["clean", *(f"{key} detected" for key in plan["settle.py"])]
            or sorted(f"{c}/{k}" for c, k in re.findall(r"^refused ([\w/]+) ([\w.]+)$", text, re.M)) != sorted(plan["proof"])
            or re.findall(r"^harmless ([\w/.]+)$", text, re.M) != plan["harmless"]):
        raise ValueError("incomplete fault run")
    return plan


def checksum(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def capture(step, path, before):
    if before != inputs():
        raise ValueError("source changed during run")
    text = path.read_text(encoding="utf8")
    if step in ("sources", "prove"):
        result = named.decode(text)
    elif step == "replay":
        groups = expected()
        result = replay(text.splitlines(), groups, catalogue(groups))
    else:
        result = {"trials": trial_results, "compare": comparison, "faults": faults}[step](text)
    return {"input": before, "log": digest(path), "result": result, "checksum": checksum(result)}


def observe(paths):
    """Retain earlier, separately run suites as historical evidence only."""
    groups = expected()
    suites = catalogue(groups)
    # The original series predated the additional outside-service guards.
    suites["guards"]["steps"] = 799
    logs = [line for path in paths for line in named.records(path)]
    totals = replay(logs, groups, suites)
    return {"suites": totals, "differences": digest(HERE / "differences.json"),
            "series": "14eb5756", "outside": "eccc3c82"}


def storm_sample(path):
    """Keep the failed run alongside its repeat. Omit generated player and expedition IDs."""
    text = path.read_text(encoding="utf8")
    seed, players, requests, maximum, faults = one(
        r"^seed (\d+) players (\d+) requests (\d+) max ([\d.]+) events .* SIGKILL 2 abandoned 20 faults (\d+)$", text)
    busy = re.findall(r"^FAULT \d+ wave=\d+ GET /expedition/[^ ]+ status=503 code=BUSY elapsed=([\d.]+)$", text, re.M)
    caught = sorted(re.findall(r"^caught (\w+) [1-9]\d*$", text, re.M))
    if len(busy) != int(faults) or caught != controls.plan()["storm.py"]:
        raise ValueError("unaccounted storm failure or missed mutation")
    return {"seed": int(seed), "players": int(players), "requests": int(requests), "maximum": float(maximum),
            "expedition_busy_seconds": list(map(float, busy)), "caught": caught, "log": digest(path)}


def scale_sample(paths):
    """Read earlier measurements, excluding fixture setup and the forced season pause."""
    world = []
    for path in paths:
        text = path.read_text(encoding="utf8")
        jobs = list(map(float, re.findall(r"^weekly job \d+ ([\d.]+) s$", text, re.M)))
        if len(jobs) != 2:
            raise ValueError("missing weekly measurement")
        world.append({"characters": int(one(r"^(\d+) characters$", text)), "weekly_seconds": jobs,
                      "summary_ms": float(one(r"^public-summary ([\d.]+) ms$", text)), "log": digest(path)})
    return world


CHAPTERS = ("guild", "raid", "boss", "arena", "people", "casino", "admin", "season")


def browser_checks(path):
    views = read(path / "journey.json")
    checks = [row for row in read(path / "checks.json") if "ok" in row]
    if not views or not checks or any(row["ok"] is not True for row in views + checks):
        raise ValueError(f"failed website check in {path.name}")
    return [(v["number"], v["name"]) for v in views], [c["what"] for c in checks]


def website_sample(folder):
    """Count each browser step once across players. Keep no screen text or account data."""
    chapters = {}
    for chapter in CHAPTERS:
        paths = {server: folder / "results" / server / "groups" / chapter for server in ("original", "rattle")}
        left, right = map(browser_checks, paths.values())
        if left != right:
            raise ValueError(f"different browser steps or checks in {chapter}")
        views, checks = left
        logs = {server: {file: digest(p / file) for file in ("journey.json", "checks.json")} for server, p in paths.items()}
        chapters[chapter] = dict(steps=len({n for n, _ in views}), checks=len(checks), logs=logs)
    report = folder / "REPORT.md"
    text = report.read_text(encoding="utf8")
    binary = one(r"^\| ours, all eight chapters \| .*SHA-256 .([a-f0-9]{64})", text)
    purchase = one(r"purchases/:playerId. is missing.*Ours answers (\d+), the original (\d+)", text)
    unknown = one(r"doesn't exist: (\d+) for a player without the role, the original refuses with (\d+)", text)
    return dict(chapters=chapters, program=binary, report=digest(report),
                purchase=list(map(int, purchase)), unknown=list(map(int, unknown)),
                close=int(one(r"closes a WebSocket with code (\d+), the original without a code", text)))


def baseline():
    groups = expected()
    suites = catalogue(groups)
    storm = (REALM / "online/trial/STORM.md").read_text(encoding="utf8")
    prior = re.findall(r"^\| (40|200) \| (51|201|202) \| ([0-9,]+) \| ([0-9.]+) \|$", storm, re.M)
    if len(prior) != 3:
        raise ValueError("check the historical storm table")
    folder = REALM / "online/trial"
    scores = (folder / "awards_scale.py").read_text(encoding="utf8")
    world = one(r"^    n = int\(sys.argv\[2\]\) if len\(sys.argv\) > 2 else (\d+)$", scores)
    season = one(r"'large','Large'.*?FROM generate_series\(1,(\d+)\)", (folder / "office.py").read_text(encoding="utf8"))
    capacity = one(r"The (\d+)-player capacity", (REALM / "online/parts/rounds/CONTRACT.md").read_text(encoding="utf8"))
    sample = read(RESULTS / "storm-sample.json")
    if [len(run["expedition_busy_seconds"]) for run in sample] != [2, 0] or any(
            run["players"] != 40 or run["seed"] != 51 for run in sample):
        raise ValueError("expected the busy expedition sample and its repeat")
    website = read(RESULTS / "website-sample.json")
    if set(website["chapters"]) != set(CHAPTERS):
        raise ValueError("missing website chapter")
    return {"scale": read(RESULTS / "scale-sample.json"), "sample": sample, "world": int(world), "season": int(season), "capacity": int(capacity),
            "website": digest(RESULTS / "website-sample.json"), "bootstrap": bootstrap_expected(),
            "observations": digest(RESULTS / "observations.json"), "storm_history": list(map(list, prior)),
            "client": sources(), "suites": suites, "routes": len(read(ARCHIVES / "routes.json")["included"]),
            "differences": digest(HERE / "differences.json"), "fields": len(named.names(groups)), "changed": len(groups),
            "item_pairs": list(ITEM_PAIRS), "plan": controls.plan(), "template": digest(HERE / "REPORT.in.md")}


def publish(out):
    from check import render, validate
    base = baseline()
    records = {}
    if out:
        if base != read(RESULTS / "baseline.json"):
            raise ValueError("review the changed baseline before publishing")
        for step in STEPS:
            record = read(out / f"{step}.json")
            if record != capture(step, out / f"{step}.log", record["input"]):
                raise ValueError(f"{step} log changed")
            records[step] = record
        validate(records, base, inputs())
    RESULTS.mkdir(exist_ok=True)
    if not records and any((RESULTS / f"{step}.json").exists() for step in STEPS):
        raise ValueError("draft cannot replace a release")
    save(RESULTS / "baseline.json", base)
    if records:
        for step, record in records.items():
            save(RESULTS / f"{step}.json", record)
    (HERE / "REPORT.md").write_text(render(base, records), encoding="utf8", newline="\n")


def main(command, *args):
    if command == "sources":
        print(encode(sources()))
    elif command == "inputs":
        sources()
        print(inputs())
    elif command == "prove":
        print(encode(proof(*map(Path, args))))
    elif command == "trials":
        print(*trials(), sep="\n")
    elif command == "comparisons":
        for file, words in COMPARE.items():
            print(file, *words)
    elif command == "suites":
        suites = catalogue(expected())
        # A fresh process also prevents private rows and live admission counters leaking between suites.
        print(*suites, sep="\n")
    elif command == "capture":
        step, log, before = args
        print(encode(capture(step, Path(log), before)))
    elif command == "scale-sample":
        save(RESULTS / "scale-sample.json", scale_sample(map(Path, args)))
    elif command == "website-sample":
        save(RESULTS / "website-sample.json", website_sample(Path(args[0])))
    elif command == "storm-sample":
        save(RESULTS / "storm-sample.json", [storm_sample(Path(path)) for path in args])
    elif command == "observations":
        save(RESULTS / "observations.json", observe(map(Path, args)))
    elif command == "draft":
        publish(None)
    elif command == "publish":
        publish(Path(args[0]))
    else:
        raise SystemExit("expected sources, inputs, prove, trials, comparisons, suites, capture, draft or publish")


if __name__ == "__main__":
    main(*sys.argv[1:])
