"""Compute the results of both benchmarks again from the client's samples, and check the published tables."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
from itertools import groupby, pairwise
import json
from math import ceil, inf
from pathlib import Path
import re

SERVERS = ("original", "candidate")
ROOT = Path(__file__).resolve().parent / "measurements"
README = ROOT / "README.md"
WORK = ("Requests", "HTTP 200", "Other", "Requests/s", "200/s", "p50 ms", "p95 ms", "p99 ms", "Max ms")
NEEDS = ("CPU ms/request", "PostgreSQL ms/request", "Memory MiB", "Client CPU")
PEOPLE = ("Wanted/s", "Answered/s", "Answered", "p50 ms", "p95 ms", "p99 ms", "Late", "Dropped", "Client delay ms")
PROGRAMS = {"server": "Server", "redis": "Redis", "postgresql": "PostgreSQL", "client": "Client"}
STORAGE = {"disk": "on disk", "memory": "in memory"}
TEXT = {"Server", "Route", "Image", "The server gets"}
TRACE = (
    "GET /player", "GET /turns", "GET /player/skills", "GET /hp", "GET /resources", "GET /zones",
    "PATCH /player/settings", "POST /zones/travel", "POST /zones/travel",
    "POST /exploration/start", "POST /combat/start", "GET /player",
)
TRACE = tuple(route.replace(" /", " /api/v1/") for route in TRACE)


def rank(values, percent):
    return values[ceil(percent * len(values) / 100) - 1]


def calculate(rows):
    """The statistics of some requests. One that was never sent has no time and waits longer than all others."""
    times = sorted(inf if row["us"] is None else row["us"] for row in rows)
    assert times and times[0] > 0
    counts = Counter(row["code"] for row in rows)
    values = {"meanMs": sum(times) / len(times), "maxMs": times[-1], **{f"p{p}Ms": rank(times, p) for p in (50, 90, 95, 99)}}
    return {"requests": len(times), "successes": counts["200"], "statuses": dict(counts),
            **{key: None if us == inf else us / 1000 for key, us in values.items()}}


def by_route(rows):
    routes = defaultdict(list)
    for row in rows:
        routes[row["route"]].append(row)
    return routes


def verify(rows, report):
    for key, value in calculate(rows).items():
        rounded = key == "meanMs" and value is not None
        assert abs(report[key] - value) <= 0.00051 if rounded else report[key] == value, (key, report[key], value)
    if "byRoute" in report:
        for route, part in by_route(rows).items():
            verify(part, report["byRoute"][route])


def verify_rates(report, ms, requests, successes):
    for key, count in [("requestsPerSec", requests), ("successesPerSec", successes)]:
        rate = count * 1000 / ms
        # The client rounds a rate to 0.01, and the time to 0.001 ms only after that.
        assert abs(report[key] - rate) < 0.006 + rate * 0.0005 / ms, (key, report[key], rate)


def load(place, n):
    """A report and the samples of its trials. The earlier results hold rows, the others columns."""
    report = json.loads((place / f"{n}.json").read_bytes())
    with gzip.open(place / f"{n}.samples.json.gz", "rt", encoding="utf-8") as file:
        trials = [trial if isinstance(trial, list) else
                  [dict(zip(trial, row)) for row in zip(*trial.values(), strict=True)] for trial in json.load(file)]
    assert len(trials) == len(report["trials"])
    return report, trials


def check_level(report, trials, settings):
    """Compare a result without pauses with its samples, and add the p95 of each route."""
    n = report["players"]
    sequence = [(actor, position, route) for actor in range(n) for position, route in enumerate(TRACE)]
    for rows, trial in zip(trials, report["trials"]):
        assert [(row["actor"], row["position"], row["route"]) for row in rows] == sequence
        sockets = trial.get("sockets", {"connected": 0})["connected"]
        assert sockets == (n if settings["live"] else 0), "the live connections don't fit the plan"
        verify(rows, trial)
        verify_rates(trial, trial["elapsedMs"], trial["requests"], trial["successes"])
    if total := [row for rows in trials for row in rows]:
        combined = report["combined"]
        verify(total, combined)
        assert abs(combined["elapsedMs"] - sum(trial["elapsedMs"] for trial in report["trials"])) < 0.002
        verify_rates(combined, combined["elapsedMs"], combined["requests"], combined["successes"])
        report["routes"] = {route: calculate(rows)["p95Ms"] for route, rows in by_route(total).items()}


def check_step(report, trials, settings):
    """Compare a result with pauses with its samples. These begin with the warm-up, before the time 0."""
    n, end = report["people"], settings["measuredMs"]
    for rows, trial in zip(trials, report["trials"]):
        assert trial["sockets"]["connected"] == n and {row["actor"] for row in rows} == set(range(n))
        arrived = 0
        for row in rows:
            if row["us"] is not None:
                arrived += row["code"] == "200" and 0 <= row["wanted"] + row["delay"] + row["us"] / 1000 < end
                # Somebody waits from the moment of the click, also while the answer to the one before is still open.
                row["us"] += round(row["delay"] * 1000)
        wanted = [row for row in rows if 0 <= row["wanted"] <= end]
        verify(wanted, trial)
        verify_rates(trial, end, len(wanted), arrived)
        delays = sorted(row["delay"] for row in wanted if row["us"] is not None and not row["late"])
        assert trial.get("clientDelayP99Ms") == (rank(delays, 99) if delays else None)
        assert trial["late"] == sum(row["late"] for row in wanted)


CHECKS = {"people": check_step, "players": check_level}


def read_plan(folder):
    """What a run was going to do. It writes that down before its first trial."""
    file = folder / "run.json"
    assert file.is_file(), f"{folder} has no run.json, so nobody knows what was planned"
    return json.loads(file.read_bytes())


def read_run(folder, kind):
    """The plan of a run and the checked reports of each server by step. All that was planned is there, and nothing else."""
    plan = read_plan(folder)
    assert kind in plan, f"{folder} holds the other benchmark"
    servers, files = {}, {folder / "run.json"}
    for name in plan["servers"]:
        servers[name] = {}
        for step in plan["steps"]:
            n, order = step["size"], step["order"]
            pair = [folder / name / f"{n}{end}" for end in (".json", ".samples.json.gz")]
            assert all(file.is_file() for file in pair), f"{folder} is incomplete: the {name} has no result at step {n:,}"
            files.update(pair)
            report, trials = load(folder / name, n)
            origin = [report.get(key) for key in ("run", "server", kind)]
            assert origin == [plan["run"], name, n], f"{pair[0]} comes from another run or place"
            turns = [*range(order.index(name) + 1, len(order) * plan[kind]["trials"] + 1, len(order))]
            ran = [trial["turn"] for trial in report["trials"]]
            assert ran == (turns[:len(ran)] if "broken" in report else turns), f"{pair[0]}: the {name} didn't take its turns"
            CHECKS[kind](report, trials, plan[kind])
            servers[name][n] = report
            if "broken" in report:
                break  # It isn't tried with more.
    others = [str(file) for file in folder.rglob("*") if file.is_file() and file not in files]
    assert not others, f"{', '.join(others)} can't come from this run: not planned, or above a breakdown"
    return plan, servers


def same(plan, folder, known, varied=()):
    """Check that a run had the same servers, surroundings and settings as the others, which `known` describes."""
    parts = plan["servers"] | {name: part for name, part in plan.items() if name not in ("run", "steps", "servers")}
    facts = {f"{name}.{key}": value for name, part in parts.items() for key, value in part.items()}
    # Nothing may be missing in one of them either.
    facts |= {f"parts of {name}": sorted(part) for name, part in parts.items()}
    facts |= {"servers": [*plan["servers"]]} | {part: [step[key] for step in plan["steps"]] for part, key in
                                                [("steps", "size"), ("turns", "order")]}
    changed = [name for name, value in facts.items() if name not in varied and known.setdefault(name, value) != value]
    assert not changed, f"{folder} differs from the other runs in {', '.join(changed)}"


def collect(folders, kind):
    """The plan that some runs share apart from the order of the servers, and the reports of each server by step and run."""
    runs = [read_run(folder, kind) for folder in folders]
    plans, known, names = [plan for plan, _ in runs], {}, ", ".join(map(str, folders))
    for folder, plan in zip(folders, plans):
        same(plan, folder, known, {"turns"})
    assert len({plan["run"] for plan in plans}) == len(plans), f"{names}: one run counts twice"
    for one, other in pairwise([step["order"] for step in plan["steps"]] for plan in plans):
        assert one == [order[::-1] for order in other], f"{names}: every second run needs --reverse"
    return plans[0], {name: dict(sorted(((n, run), report) for run, (_, servers) in enumerate(runs, 1)
                                        for n, report in servers[name].items())) for name in plans[0]["servers"]}


def table(head, rows):
    lines = [head, ["---" if name in TEXT else "---:" for name in head], *rows]
    return "\n".join("| " + " | ".join(cells) + " |" for cells in lines)


def ms(value):
    """A dash stands for a request that was never sent."""
    return "–" if value is None else f"{value:,.1f}"


def size(machine):
    parts = [f"{machine['cpus']:g} processor" + "s" * (machine["cpus"] != 1)] if "cpus" in machine else []
    parts += [f"{machine['memoryMiB']:,} MiB"] if "memoryMiB" in machine else []
    return " and ".join(parts) or "the whole machine"


def describe(plan):
    """The surroundings and the servers in words. The plan holds the rest."""
    lines = ["* Machine: {cpu}, {logicalCpus} logical processors".format(**plan["client"])]
    if "memoryGiB" in plan["client"]:  # The earlier laboratory didn't note it.
        lines[0] += ", {memoryGiB} GiB of memory".format(**plan["client"])
    if "storage" in plan:
        lines.append(f"* A server gets {size(plan['lab']['machine'])}. "
                     f"PostgreSQL keeps its data {STORAGE[plan['storage']['kind']]}.")
    if plan.get("players", {}).get("live"):
        lines.append("* Each player has a live connection.")
    for name, server in plan["servers"].items():
        if server:
            origin = [f"{key} `{server[key]}`" for key in ("commit", "program", "sha256") if key in server]
            changed = [f"{key}={value}" for key, value in server["settings"].items()] + server.get("arguments", [])
            lines.append(f"* {name.capitalize()}: " + ", ".join([*origin, *(f"image `{image}`" for image in server["image"])]) +
                         ". Settings that differ from its defaults: " + (", ".join(f"`{item}`" for item in changed) or "none"))
    return "\n".join(lines)


def remarks(who, statuses, trials):
    """What a reader of a table should know about one of its rows."""
    codes = [f"{count:,} × {code}" for code, count in statuses.items() if code != "200"]
    lines = [f"* {who}: " + ", ".join(codes)] if codes else []
    if any(strained(trial) for trial in trials):
        lines.append(f"* {who}: the client itself was late or busy, so it may have been the limit")
    return lines


def strained(trial):
    """Whether the client's own delay reached half of the p95, or one of its threads was busy for 80% of the time."""
    return 2 * (trial.get("clientDelayP99Ms") or 0) >= (trial["p95Ms"] or inf) or trial.get("busiestThread", 0) >= 0.8


def needs(report):
    """What a server needs, together with Redis if it uses that. PostgreSQL works for both."""
    trials = [trial["use"] for trial in report["trials"]]
    redis = trials[0]["redis"] is not None
    assert all((use["redis"] is not None) == redis for use in trials), "only some trials used Redis"
    own = ("server", "redis") if redis else ("server",)

    def cpu(*names):
        spent = [use[name]["cpuMs"] for use in trials for name in names]
        assert min(spent) >= 0
        return sum(spent)

    total = report["combined"]
    memory = max(sum(use[name]["memoryMiB"] for name in own) for use in trials)
    return (f"{cpu(*own) / total['requests']:.2f}", f"{cpu('postgresql') / total['requests']:.2f}",
            f"{memory:,.0f}", f"{cpu('client') / total['elapsedMs']:.0%}")


def work(folder):
    """How much each server of one run gets done when nobody pauses."""
    return compare(*collect([folder], "players"))


def history(folder):
    """The same for a run of the original in the earlier laboratory, which wrote no plan."""
    reports = {}
    for n in sorted(int(path.stem) for path in (folder / "original").glob("[0-9]*.json")):
        report, trials = load(folder / "original", n)
        assert report["players"] == n and len(trials) == 3
        check_level(report, trials, {"live": "sockets" in report["trials"][0]})
        reports[n, 1] = report
    return compare({"client": report, "servers": {}}, {"original": reports})


def compare(plan, servers):
    reports = sorted(((n, name, report) for name, found in servers.items() for (n, _), report in found.items()),
                     key=lambda item: item[0])
    rows, notes, routes = [], [], defaultdict(dict)
    for n, name, report in reports:
        who = f"{n:,} player{'s' * (n > 1)}, {name}"
        if "broken" in report:
            notes.append(f"* {who}: broke down, because {report['broken']}")
            continue
        total = report["combined"]
        rows.append([f"{n:,}", name, f"{total['requests']:,}", f"{total['successes']:,}",
                     f"{total['requests'] - total['successes']:,}", *(f"{total[key]:,.2f}" for key in (
                         "requestsPerSec", "successesPerSec", "p50Ms", "p95Ms", "p99Ms", "maxMs")),
                     *(needs(report) if "use" in report["trials"][0] else ())])
        notes += remarks(who, total["statuses"], report["trials"])
        routes[n][name] = report["routes"]
    parts = [describe(plan)]
    if rows:
        parts.append(table(("Players", "Server", *WORK, *NEEDS)[:len(rows[0])], rows))
    if notes:
        parts.append("\n".join(notes))
    if routes:
        parts += ["The p95 of each route in milliseconds, failed requests included: " + " / ".join(servers),
                  table(("Route", *(f"{n:,}" for n in routes)), [
                      (f"`{route}`", *(" / ".join(f"{found[name][route]:,.2f}" if name in found else "–" for name in servers)
                                       for found in routes.values())) for route in dict.fromkeys(TRACE)])]
    return "\n\n".join(parts)


def step_cells(trial):
    # Nothing is known about the containers of an external server.
    use = [trial["use"][key] for key in PROGRAMS] if "use" in trial else []
    return [f"{trial['requestsPerSec']:,.1f}", f"{trial['successesPerSec']:,.1f}", f"{trial['successes'] / trial['requests']:.2%}",
            *(ms(trial[key]) for key in ("p50Ms", "p95Ms", "p99Ms")), f"{trial['late']:,}",
            f"{trial['sockets']['disconnected']:,}", ms(trial.get("clientDelayP99Ms")),
            *(f"{part['cpuMs'] / trial['useMs']:.0%}" if part else "none" for part in use),
            *(f"{part['memoryMiB']:,.0f}" if part else "none" for part in use)]


def step_table(labels, rows):
    head = (*labels, *PEOPLE, *(title + unit for unit in (" CPU", " MiB") for title in PROGRAMS.values()))
    return table(head[:len(rows[0])], rows)


def within(report, p95, answered):
    if "broken" in report:
        return False
    (trial,) = report["trials"]
    # A share of exactly 99.9% is enough, whatever its last binary digit says.
    enough = 100 * trial["successes"] / trial["requests"] > answered - 1e-9
    return enough and trial["p95Ms"] is not None and trial["p95Ms"] < p95


def highest(reports, p95=500, answered=99.9):
    """The most people within both limits in every run, and whether no run went higher."""
    good = Counter(n for (n, _), report in reports.items() if within(report, p95, answered))
    best = max((n for n, count in good.items() if count == len({run for _, run in reports})), default=0)
    return best, best == max(n for n, _ in reports)


def bears(folders, name):
    """The most people that a server bears in every run, the plan, the most MiB that its program needs for them, and
    PostgreSQL's processor time as a multiple of its own. Tests of other texts with these numbers can use it."""
    plan, servers = collect(folders, "people")
    best, _ = highest(servers[name])
    assert best, f"no step of the {name} is within the limits"
    used = [report["trials"][0]["use"] for (n, _), report in servers[name].items() if n == best]
    server, postgresql = (sum(use[program]["cpuMs"] for use in used) for program in ("server", "postgresql"))
    return best, plan, max(use["server"]["memoryMiB"] for use in used), postgresql / server


def verdict(reports, p95, answered):
    best, top = highest(reports, p95, answered)
    limits = (f"p95 below {p95:g} ms and at least {answered:g}% of the requests answered" +
              " in every run" * (len({run for _, run in reports}) > 1))
    text = f"The highest step with {limits}: **{best:,} people**." if best else f"No finished step has {limits}."
    if missed := [f"{n:,} people in run {run}" for (n, run), report in reports.items()
                  if n < best and not within(report, p95, answered)]:
        text += f" These lower steps are outside the limits: {', '.join(missed)}."
    for (n, run), report in reports.items():
        if "broken" in report:
            text += f" In run {run} it broke down at {n:,} people: {report['broken']}."
    return text + " No higher step was measured, so it may bear more." * top


def people(folders, p95=500, answered=99.9):
    """For how many people each server stays quick. Several runs of the same servers share a table."""
    plan, servers = collect(folders, "people")
    pause, warm, measured, limit = (plan["people"][key] / 1000 for key in ("pauseMs", "warmMs", "measuredMs", "timeoutMs"))
    parts = [describe(plan),
             f"Everybody clicks every {pause:g} s on average. {measured:g} s count, after {warm:g} s of warm-up. "
             f"A request without an answer fails after {limit:g} s. 100% CPU is one processor."]
    for name, reports in servers.items():
        done = {step: report["trials"][0] for step, report in reports.items() if "broken" not in report}
        notes = [line for (n, run), trial in done.items()
                 for line in remarks(f"{n:,} people in run {run}", trial["statuses"], [trial])]
        parts.append(f"**{name.capitalize()}**")
        if done:
            parts.append(step_table(("People", "Run", "Turn"), [
                [f"{n:,}", str(run), str(trial["turn"]), *step_cells(trial)] for (n, run), trial in done.items()]))
        if notes:
            parts.append("\n".join(notes))
        parts.append(verdict(reports, p95, answered))
    return "\n\n".join(parts)


def series(folder):
    """Several runs of the same servers are named NAME-1, NAME-2 and so on."""
    return folder.name.rpartition("-")[0]


def summary(folders):
    """The most people that each server bears on each machine."""
    rows = []
    for _, runs in groupby(folders, series):
        plan, servers = collect([*runs], "people")
        found = [highest(servers[name]) for name in SERVERS]
        rows.append([size(plan["lab"]["machine"]),
                     *((f"{best:,}" if best else "no step") + " or more" * top for best, top in found)])
    return table(("The server gets", *(name.capitalize() for name in SERVERS)), rows)


def images(folders, n=500):
    """The original with the same people in different images, while everything else is the same."""
    rows, notes = [], []
    for _, runs in groupby(folders, series):
        runs = [*runs]
        plan, servers = collect(runs, "people")
        (image,) = plan["servers"]["original"]["image"]
        for run, folder in enumerate(runs, 1):
            # A server that broke down with fewer people wasn't tried with so many.
            report = next((report for (step, number), report in servers["original"].items()
                           if number == run and (step == n or step < n and "broken" in report)), None)
            assert report, f"{folder} has neither a result at step {n:,} nor a breakdown before it"
            who = f"`{image}` in run {run}"
            if "broken" in report:
                cells = ["broke down", *["–"] * (len(PEOPLE) + 2 * len(PROGRAMS) - 1)]
                notes.append(f"* {who}: broke down at {report['people']:,} people, because {report['broken']}")
            else:
                (trial,) = report["trials"]
                cells = step_cells(trial)
                notes += remarks(who, trial["statuses"], [trial])
            rows.append([f"`{image}`", str(run), *cells])
    return "\n\n".join([step_table(("Image", "Run"), rows)] + ["\n".join(notes)] * bool(notes))


PAGES = {"history": lambda folders: history(*folders), "work": lambda folders: work(*folders),
         "people": people, "summary": summary, "images": images}
# What the runs of these tables vary on purpose. All else is the same on the whole page, apart from its history.
# On Alpine only the original runs.
VARIED = {"summary": {"lab.machine", "steps", "turns"}, "people": {"lab.machine", "steps", "turns"},
          "images": {"original.image", "servers", "steps", "turns"}, "work": {"storage.kind", "storage.filesystem"}}


def belong(page, folders, heading, known):
    """Check that the runs of a table were made as its heading says, and like all others on the page."""
    for folder in folders:
        plan = read_plan(folder)
        same(plan, folder, known, VARIED[page])
        twin = known.setdefault("runs", {}).setdefault(plan["run"], folder)
        assert twin == folder, f"{folder} is a copy of {twin}"
        if page == "people":
            proper = size(plan["lab"]["machine"])
        elif page == "work":
            proper = STORAGE[plan["storage"]["kind"]]
        else:
            continue
        assert proper.lower() == heading.lower(), f"{folder} belongs below the heading {proper!r}, not below {heading!r}"


def published():
    """The README with all tables computed again from the published files, and the runs that are still missing."""
    text = README.read_text(encoding="utf-8")
    missing, known = {}, {"servers": [*SERVERS]}

    def fill(match):
        begin, page, names = match.groups()
        folders = {name: ROOT / name for name in names.split()}
        absent = [name for name, folder in folders.items() if not folder.is_dir()]
        missing.update(dict.fromkeys(absent))
        if page in VARIED:
            # A run that doesn't belong here shows up before the others of its table are there.
            belong(page, [folder for name, folder in folders.items() if name not in absent],
                   re.findall("^#+ (.+)$", text[:match.start()], re.M)[-1], known)
        return f"{begin}\n{'**Not measured yet.**' if absent else PAGES[page]([*folders.values()])}\n<!-- end -->"

    return re.sub(r"(<!-- timings (\w+) (.+?) -->)\n.*?<!-- end -->", fill, text, flags=re.S), [*missing]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="*", metavar="FOLDER",
                        help="output of bench. Several runs of bench --people belong together")
    parser.add_argument("--p95", type=float, default=500, metavar="MS",
                        help="a server stays quick for its people below this (default 500)")
    parser.add_argument("--answered", type=float, default=99.9, metavar="PERCENT",
                        help="and when it answers at least this share of their requests (default 99.9)")
    one = parser.add_mutually_exclusive_group()
    one.add_argument("--check", action="store_true", help="compare the tables of measurements/README.md with the published files")
    one.add_argument("--write", action="store_true", help="write these tables again")
    args = parser.parse_args(argv)
    if args.check or args.write:
        page, missing = published()
        if args.write:
            README.write_text(page, encoding="utf-8", newline="\n")
        elif page != README.read_text(encoding="utf-8"):
            raise SystemExit("measurements/README.md doesn't fit the published files, repeat timings --write")
        if missing:
            raise SystemExit("NOT MEASURED YET: " + ", ".join(missing))
        print("The tables of measurements/README.md fit the published files")
    elif not args.folders:
        parser.error("name the output of bench, or use --check or --write")
    elif "people" in read_plan(args.folders[0]):
        print(people(args.folders, args.p95, args.answered))
    else:
        print("\n\n".join(map(work, args.folders)))


if __name__ == "__main__":
    main()
