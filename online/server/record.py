"""Turn complete step outputs into public records. Never learn exceptions from a replay."""
import ast
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import bot_replay
import controls
from steps import (ARCHIVES, COMPARE, CUTS, HERE, PROGRAMS, REALM, RECOVERY, RESULTS, ROOT, SERVER_TREES, STEPS, WITH_POSTGRES,
                   bot_catalogue, catalogue, digest, expected, inputs, later_catalogue, named, read, sources, stated, statement_counts,
                   ticket_steps, trial_cases, trials)


def encode(data):
    return json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"


def save(path, data):
    path.write_text(encode(data), encoding="utf8", newline="\n")


def test_labels():
    targets = []
    for tree in SERVER_TREES:
        for rule in (REALM / tree).rglob("BUILD.bazel"):
            body = rule.read_text(encoding="utf8")
            if re.search(r"(?m)^\s*proved\s*=\s*False", body) or (
                    tree != "foreign" and re.search(r"(?m)^\s*proves_on_build\s*=\s*False", body)):
                raise ValueError(f"disabled proof in {rule}")
            for name in re.findall(r'rattle_test\(\s*name\s*=\s*"(\w+)"', body):
                targets.append(f"//{rule.parent.relative_to(ROOT).as_posix()}:{name}")
    return sorted(targets)


def proof(events, bin_dir, seconds, earlier):
    if list(bin_dir.rglob("*.verdict.axioms")):
        raise ValueError("unexpected verdict axioms")
    programs, sizes = {}, {}
    for program, package in PROGRAMS.items():
        path = bin_dir / "realm/online" / package / program
        programs[program], sizes[program] = digest(path), path.stat().st_size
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
    return {"tests": sorted(passed), "programs": programs, "bytes": sizes, "axioms": [],
            "seconds": seconds, "earlier_results": earlier}


def replay(lines, groups, suites):
    errors, turned = named.compare(lines, groups)
    if errors:
        raise ValueError(f"replay exceptions changed: {errors[:8]}")
    totals = {}
    for line in lines:
        if match := named.SUMMARY.fullmatch(line.strip()):
            name, steps, fields, changed = match.groups()
            totals[name] = dict(steps=int(steps), fields=int(fields), changed=int(changed))
    if {k: v["steps"] for k, v in totals.items()} != {k: v["steps"] for k, v in suites.items()}:
        raise ValueError("missing suite or wrong step count")
    for suite, found in turned.items():
        totals[suite]["other_order"] = found
    return totals


def bot_results(text):
    """Require the reviewed expectations and one exact summary per suite."""
    suites = bot_catalogue()
    wanted = [bot_replay.marker(bot_replay.expected(ROOT / "online/bot"))]
    if "pair-trouble" in suites:
        wanted.append("paired " + bot_replay.marker(bot_replay.paired(ROOT / "online/bot")))
    for name, counts in suites.items():
        if "calls" in counts:
            wanted.append(f"{name} {counts['calls']} calls 0 different")
        else:
            status = "differences" if name.startswith("pair-") else "exceptions"
            wanted.append(f"{name} {counts['steps']} steps 0 {status}")
    wanted.append(f"tickets {ticket_steps()} steps 0 different")
    found = Counter(text.splitlines())
    if found != Counter(wanted):
        missing = [line for line in wanted if found[line] != 1]
        raise ValueError(f"unexpected bot output or missing summaries: {missing[:8]}")
    return suites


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
    if (type(api.get("deferred")) is not int or not 0 <= api["deferred"] <= api["needsState"]
            or api["different"] != 0 or api["compared"] != sum(api["codes"].values())
            or api["requests"] != api["compared"] + api["rules"] + api["needsState"] + api["unreadable"]
            or any(r["compared"] is not True for r in rules)
            or encode(rules) != encode(list(expected_rules.values()))):
        raise ValueError("comparison did not match")
    return {"api": api["compared"], "routes": api["routes"], "generated": api["generated"],
            "routed": api["rules"], "state": api["needsState"], "deferred": api["deferred"], "unreadable": api["unreadable"],
            "live": int(one(r"^(\d+) native comparisons passed$", text)),
            "letters": int(one(r"^(\d+) letters equal to those of the later original$", text)),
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
        "outage": r"(\d+) connections ended, (\d+) of (\d+) actions saved and all counted right",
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
    ended, saved, asked = map(int, observations["outage"][0])
    return dict(other_actions=int(actions), slowest_ms=int(slowest), read_ms=int(read),
                cut_ms={cut: int(ms) for cut, ms in observations["lost"]}, killed_ms=int(observations["killed"][0]),
                receipt_ms=int(receipt), unknown_seconds=int(unknown), ready_ms=int(ready),
                ended=ended, saved=saved, asked=asked, deadlock_ms=int(observations["circle"][0]))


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


def discord_refusals():
    count = 0
    for path in ARCHIVES.glob("discord-*.json.gz"):
        with gzip.open(path) as stream:
            for step in json.load(stream)["steps"]:
                for reply in step["responses"]:
                    if reply and reply["status"] == 400 and reply.get("json", {}).get("error", {}).get("code") == "VALIDATION_ERROR":
                        count += 1
    if not count:
        raise ValueError("no recorded Discord field refusals")
    return count


def trial_results(text):
    runs = trials()
    markers = list(re.finditer(r"^(BEGIN|PASS) (.*)$", text, re.M))
    if [m.groups() for m in markers] != [(kind, cmd) for cmd in runs for kind in ("BEGIN", "PASS")]:
        raise ValueError("incomplete trials")
    required = trial_cases()
    cases = {}
    result = dict(runs=runs, cases=cases, storm=[], load=[], scale=[], merge=[], recovery={}, statements={})
    for begin, end in zip(markers[::2], markers[1::2]):
        cmd = begin[2]
        script = cmd.split()[0]
        part = text[begin.end():end.start()]
        if cmd in RECOVERY:
            observed = [line for line in part.splitlines() if line in RECOVERY[cmd]]
            if observed != RECOVERY[cmd]:
                raise ValueError(f"missing or repeated recovery result in {cmd}")
            result["recovery"][cmd] = observed
        if script == "jobs.py":
            marker = "ok expired and live fight sessions, loot, attempts, cooldowns and latency retention"
            if part.splitlines().count(marker) != 1:
                raise ValueError("missing or repeated retention result")
            cases[script] = ["retention"]
        elif script in required and script != "statements.py":
            cases[script] = CASE_OK.findall(part)
            if script == "check.py":
                result["core"] = core_results(part)
            elif script == "rounds.py":
                events = re.findall(r"^(trial|ok) (\w+)(?: \([\d.]+ s\))?$", part, re.M)
                if events != [(event, name) for name in cases[script] for event in ("trial", "ok")]:
                    raise ValueError("incomplete rounds trial")
        elif script == "outside_fields.py":
            count, different = one(r"^(\d+) recorded field refusals, (\d+) different$", part)
            if int(count) != discord_refusals() or int(different):
                raise ValueError("incomplete or different Discord field refusals")
            result["discord_refusals"] = int(count)
        elif script == "bootstrap.py":
            result["bootstrap"] = bootstrap_results(part)
        elif script in ("statements.py", "near.py"):
            counts = statement_counts(part)
            if script == "statements.py":
                cases[script] = list(counts)
            # Both measure the boss round with 40 fighters.
            for label, values in counts.items():
                if result["statements"].setdefault(label, values) != values:
                    raise ValueError(f"two different counts for {label}")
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
    if cases != required or result["recovery"] != RECOVERY:
        raise ValueError("missing or repeated trial case")
    if (counts := result["statements"]) != (known := stated()):
        changed = {label: counts.get(label) for label in counts.keys() | known.keys() if counts.get(label) != known.get(label)}
        raise ValueError(f"other counts than in STATEMENTS.md and the hosting guide: {changed}")
    return result


def faults(text):
    plan = controls.plan()
    storm = storm_result(text)
    if (storm["players"], storm["seed"], storm["kills"]) != (40, 51, 2):
        raise ValueError("wrong storm control run")
    if (sorted(re.findall(r"^caught (\w+) [1-9]\d*$", text, re.M)) != plan["storm.py"]
            or sorted(re.findall(r"^(\w+) detected by (\w+)$", text, re.M))
            != sorted(pair for script in controls.trial_faults().CASES for pair in plan[script].items())
            or re.findall(r"^(\w+) detected by (?:a used reward|deferred refusal)$", text, re.M) != plan["mail.py"]
            or re.findall(r"^settlement (.+)$", text, re.M) != ["clean", *(f"{key} detected" for key in plan["settle.py"])]
            or sorted(f"{c}/{k}" for c, k in re.findall(r"^refused ([\w/]+) ([\w.]+)$", text, re.M)) != sorted(plan["proof"])
            or re.findall(r"^harmless ([\w/.]+)$", text, re.M) != plan["harmless"]):
        raise ValueError("incomplete fault run")
    return plan


def seal(entry, **more):
    """The record with a checksum of everything that it says."""
    entry = {key: value for key, value in {**entry, **more}.items() if key != "checksum"}
    return dict(entry, checksum=hashlib.sha256(encode(entry).encode()).hexdigest())


IMAGE = r"sha256:[0-9a-f]{64}"


def used(text):
    """What the step ran, from the start of its log, and the rest."""
    header = rf"image ({IMAGE})\n" + "".join(r"([0-9a-f]{64})  " + name + "\n" for name in PROGRAMS)
    match = re.match(header, text)
    if not match:
        raise ValueError("the log does not begin with the image of PostgreSQL and all programs")
    image, *digests = match.groups()
    return dict(image=image, programs=dict(zip(PROGRAMS, digests))), text[match.end():]


def capture(step, path, before):
    if before != inputs():
        raise ValueError("source changed during run")
    text = path.read_text(encoding="utf8")
    ran = {}
    if step in WITH_POSTGRES:
        ran, text = used(text)
    if step in ("sources", "prove"):
        result = named.decode(text)
    elif step == "replay":
        groups = expected()
        result = replay(text.splitlines(), groups, catalogue(groups) | later_catalogue(groups))
    else:
        result = {"trials": trial_results, "compare": comparison, "bot": bot_results, "faults": faults}[step](text)
    return seal({"input": before, "log": digest(path), **ran, "result": result})


def dated(args):
    """COMMIT=LOG for each log. A log does not name its build, so the author of the record does."""
    return [(commit, Path(path)) for commit, path in (arg.split("=", 1) for arg in args)]


def observe(runs):
    """Keep an earlier run of all suites of the original, which can take several logs, as historical evidence only."""
    groups = expected()
    totals = replay([line for _, path in runs for line in named.records(path)], groups, catalogue(groups))
    commits = {commit for commit, _ in runs}
    if len(commits) != 1:
        raise ValueError("the logs are of several commits")
    logs = {}
    for _, path in runs:
        for part in named.files(path):
            if part.name in logs:
                raise ValueError(f"two logs are named {part.name}")
            logs[part.name] = digest(part)
    return {"suites": totals, "differences": digest(named.DEFAULT), "commit": commits.pop(), "logs": logs}


def storm_sample(commit, path):
    """Keep the failed run alongside its repeat. Omit generated player and expedition IDs."""
    text = path.read_text(encoding="utf8")
    seed, players, requests, maximum, faults = one(
        r"^seed (\d+) players (\d+) requests (\d+) max ([\d.]+) events .* SIGKILL 2 abandoned 20 faults (\d+)$", text)
    busy = re.findall(r"^FAULT \d+ wave=\d+ GET /expedition/[^ ]+ status=503 code=BUSY elapsed=([\d.]+)$", text, re.M)
    caught = sorted(re.findall(r"^caught (\w+) [1-9]\d*$", text, re.M))
    if len(busy) != int(faults) or caught != controls.plan()["storm.py"]:
        raise ValueError("unaccounted storm failure or missed mutation")
    return {"seed": int(seed), "players": int(players), "requests": int(requests), "maximum": float(maximum),
            "expedition_busy_seconds": list(map(float, busy)), "caught": caught, "commit": commit, "log": digest(path)}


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


def route_count(routes):
    # The original inventory separates the routes that need service settings.
    return len(set(routes["included"]) | routes["excluded"].keys())


def baseline():
    groups = expected()
    suites = catalogue(groups)
    # The report counts the differences with the original, apart from those with a later version.
    listed = [g for g in groups if g["suite"] in suites]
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
            (run["players"], run["seed"], run["commit"]) != (40, 51, sample[0]["commit"]) for run in sample):
        raise ValueError("expected the busy expedition sample and its repeat")
    website = read(RESULTS / "website-sample.json")
    if set(website["chapters"]) != set(CHAPTERS):
        raise ValueError("missing website chapter")
    routes = read(ARCHIVES / "routes.json")
    return {"scale": read(RESULTS / "scale-sample.json"), "sample": sample, "world": int(world), "season": int(season), "capacity": int(capacity),
            "website": digest(RESULTS / "website-sample.json"), "bootstrap": bootstrap_expected(),
            "observations": digest(RESULTS / "observations.json"), "storm_history": list(map(list, prior)),
            "client": sources(), "suites": suites, "later": later_catalogue(groups), "bot": bot_catalogue(), "tickets": ticket_steps(), "routes": route_count(routes),
            "differences": digest(named.DEFAULT), "fields": len(named.names(listed)), "changed": sum(bool(g["fields"]) for g in listed),
            "plan": controls.plan(), "template": digest(HERE / "REPORT.in.md")}


def runs_of(step, out):
    """The logs of all runs in order. The last one must have passed, which its record shows."""
    found = {path.name for path in out.glob(f"{step}-*.log")}
    logs = [out / f"{step}-{number}.log" for number in range(1, len(found) + 1)]
    if not logs or {log.name for log in logs} != found or not logs[-1].with_suffix(".json").exists():
        raise ValueError(f"the last run of {step} did not pass, or a log is missing")
    return logs


def publish(out):
    from check import check_observations, labelled, render, validate
    base = baseline()
    records = {}
    if out:
        if base != read(RESULTS / "baseline.json"):
            raise ValueError("review the changed baseline before publishing")
        for step in STEPS:
            *earlier, last = runs_of(step, out)
            entry = read(last.with_suffix(".json"))
            if entry != capture(step, last, entry["input"]):
                raise ValueError(f"{step} log changed")
            failed = [digest(log) for log in earlier if not log.with_suffix(".json").exists()]
            records[step] = seal(entry, runs=len(earlier) + 1, failed=failed)
        validate(records, base, inputs())
    RESULTS.mkdir(exist_ok=True)
    if not records and any((RESULTS / f"{step}.json").exists() for step in STEPS):
        raise ValueError("draft cannot replace a release")
    readme = ROOT / "README.md"
    # Both texts come first, so nothing is written if one cannot be made.
    texts = {HERE / "REPORT.md": render(base, records), readme: labelled(readme.read_text(encoding="utf8"), not records)}
    check_observations(read(RESULTS / "observations.json"))
    for name, data in {"baseline": base, **records}.items():
        save(RESULTS / f"{name}.json", data)
    for path, text in texts.items():
        path.write_text(text, encoding="utf8", newline="\n")


def main(command, *args):
    if command == "sources":
        print(encode(sources()))
    elif command == "inputs":
        sources()
        print(inputs())
    elif command == "prove":
        events, bin_dir, seconds, earlier = args
        print(encode(proof(Path(events), Path(bin_dir), int(seconds), bool(earlier))))
    elif command == "programs":
        # For sha256sum --check.
        programs = read(Path(args[0]))["programs"]
        for name in PROGRAMS:
            print(f"{programs[name]}  {name}")
    elif command == "trials":
        print(*trials(), sep="\n")
    elif command == "comparisons":
        for file, words in COMPARE.items():
            print(file, *words)
    elif command == "suites":
        groups = expected()
        suites = catalogue(groups) | later_catalogue(groups)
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
        save(RESULTS / "storm-sample.json", [storm_sample(*run) for run in dated(args)])
    elif command == "observations":
        save(RESULTS / "observations.json", observe(dated(args)))
    elif command == "draft":
        publish(None)
    elif command == "publish":
        publish(Path(args[0]))
    else:
        raise SystemExit("expected sources, inputs, prove, programs, trials, comparisons, suites, capture, draft or publish")


if __name__ == "__main__":
    main(*sys.argv[1:])
