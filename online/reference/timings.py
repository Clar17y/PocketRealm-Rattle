"""Compute the results of both benchmarks again from the client's samples, and check the published tables."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
from itertools import groupby
import json
from math import ceil, inf
from pathlib import Path
import re

SERVERS = ("original", "candidate")
ROOT = Path(__file__).resolve().parent / "measurements"
README = ROOT / "README.md"
# These parts of a report may differ between two servers or two steps. The others describe the surroundings.
OWN = {"server", "people", "players", "broken", "trials", "combined", "routes"}
WORK = ("Requests", "HTTP 200", "Other", "Requests/s", "200/s", "p50 ms", "p95 ms", "p99 ms", "Max ms")
NEEDS = ("CPU ms/request", "PostgreSQL ms/request", "Memory MiB", "Client CPU")
PEOPLE = ("Wanted/s", "Answered/s", "Answered", "p50 ms", "p95 ms", "p99 ms", "Late", "Dropped", "Client delay ms")
PROGRAMS = {"server": "Server", "redis": "Redis", "postgresql": "PostgreSQL", "client": "Client"}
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
        assert abs(report[key] - count * 1000 / ms) < 0.006, (key, report[key], count)


def load(place, n):
    """A report and the samples of its trials. The earlier results hold rows, the others columns."""
    report = json.loads((place / f"{n}.json").read_bytes())
    with gzip.open(place / f"{n}.samples.json.gz", "rt", encoding="utf-8") as file:
        trials = [trial if isinstance(trial, list) else
                  [dict(zip(trial, row)) for row in zip(*trial.values(), strict=True)] for trial in json.load(file)]
    assert len(trials) == len(report["trials"])
    return report, trials


def read_level(place, n):
    """The checked report of a benchmark without pauses."""
    report, trials = load(place, n)
    assert report["players"] == n and ("broken" in report or len(trials) == 3)
    sequence = [(actor, position, route) for actor in range(n) for position, route in enumerate(TRACE)]
    for rows, trial in zip(trials, report["trials"]):
        assert [(row["actor"], row["position"], row["route"]) for row in rows] == sequence
        assert "sockets" not in trial or trial["sockets"]["connected"] == n
        verify(rows, trial)
        verify_rates(trial, trial["elapsedMs"], trial["requests"], trial["successes"])
    if total := [row for rows in trials for row in rows]:
        combined = report["combined"]
        verify(total, combined)
        assert abs(combined["elapsedMs"] - sum(trial["elapsedMs"] for trial in report["trials"])) < 0.002
        verify_rates(combined, combined["elapsedMs"], combined["requests"], combined["successes"])
        report["routes"] = {route: calculate(rows)["p95Ms"] for route, rows in by_route(total).items()}
    return report


def read_step(place, n):
    """The checked report of one step with people who pause. The samples begin with the warm-up, before the time 0."""
    report, trials = load(place, n)
    end = report["measuredMs"]
    assert report["people"] == n and ("broken" in report or len(trials) == 1)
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
    return report


def places(folder):
    """The results of each server. Those of an external one lie in the folder itself."""
    return {name: folder / name for name in SERVERS if (folder / name).is_dir()} or {"external": folder}


def steps(place):
    return [int(path.stem) for path in place.glob("[0-9]*.json")]


def collect(folders, read):
    """The reports of each server by step and run, after a check that nothing but the server and the step changed."""
    servers = {}
    for run, folder in enumerate(folders, 1):
        for name, place in places(folder).items():
            for n in steps(place):
                servers.setdefault(name, {})[n, run] = read(place, n)
    assert servers, "there are no results"
    about, *others = [{key: value for key, value in report.items() if key not in OWN}
                      for reports in servers.values() for report in reports.values()]
    assert all(other == about for other in others), "the results have different surroundings"
    for name, reports in servers.items():
        program, *others = [report.get("server") for report in reports.values()]
        assert all(other == program for other in others), f"the results are of more than one {name}"
        servers[name] = dict(sorted(reports.items()))
    if len(servers) > 1:
        turns = [(step, trial["turn"]) for reports in servers.values() for step, report in reports.items()
                 for trial in report["trials"]]
        assert len(set(turns)) == len(turns), "the servers didn't take turns"
    return servers, about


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


def describe(servers, about):
    """The surroundings and the servers in words. The files hold the rest."""
    lines = [f"* Machine: {about['cpu']}, {about['logicalCpus']} logical processors"]
    if "storage" in about:
        place = {"disk": "on disk", "memory": "in memory"}[about["storage"]["kind"]]
        lines.append(f"* A server gets {size(about['machine'])}. PostgreSQL keeps its data {place}.")
    for name, reports in servers.items():
        if server := next(iter(reports.values())).get("server"):
            origin = [f"{key} `{server[key]}`" for key in ("commit", "program", "sha256") if key in server]
            changed = [f"{key}={value}" for key, value in server["settings"].items()] + server.get("arguments", [])
            lines.append(f"* {name.capitalize()}: " + ", ".join([*origin, *(f"image `{image}`" for image in server["image"])]) +
                         ". Settings that differ from its defaults: " + (", ".join(f"`{item}`" for item in changed) or "none"))
    return "\n".join(lines)


def failures(who, statuses):
    codes = [f"{count:,} × {code}" for code, count in statuses.items() if code != "200"]
    return [f"* {who}: " + ", ".join(codes)] if codes else []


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
    servers, about = collect([folder], read_level)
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
        notes += failures(who, total["statuses"])
        routes[n][name] = report["routes"]
    parts = [describe(servers, about)]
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
    """The most people that a server bears in every run, and the most memory in MiB that its program needs for them.

    Tests of other texts with these numbers, such as realm/online/HOSTING.md, can use it."""
    reports = collect(folders, read_step)[0][name]
    best, _ = highest(reports)
    needed = [report["trials"][0]["use"]["server"]["memoryMiB"] for (n, _), report in reports.items() if n == best]
    return best, max(needed, default=None)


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
    servers, about = collect(folders, read_step)
    pause, warm, measured, limit = (about[key] / 1000 for key in ("pauseMs", "warmMs", "measuredMs", "timeoutMs"))
    parts = [describe(servers, about),
             f"Everybody clicks every {pause:g} s on average. {measured:g} s count, after {warm:g} s of warm-up. "
             f"A request without an answer fails after {limit:g} s. 100% CPU is one processor."]
    for name, reports in servers.items():
        done = {step: report["trials"][0] for step, report in reports.items() if "broken" not in report}
        notes = [line for (n, run), trial in done.items() for line in failures(f"{n:,} people in run {run}", trial["statuses"])]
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
        servers, about = collect([*runs], read_step)
        found = [highest(servers[name]) for name in SERVERS]
        rows.append([size(about["machine"]), *((f"{best:,}" if best else "no step") + " or more" * top for best, top in found)])
    return table(("The server gets", *(name.capitalize() for name in SERVERS)), rows)


def images(folders, n=500):
    """The original with the same people in different images, while everything else is the same."""
    rows, notes, known = [], [], []
    for _, runs in groupby(folders, series):
        servers, about = collect([*runs], read_step)
        for (step, run), report in servers["original"].items():
            if step == n:
                server = dict(report["server"])
                (image,) = server.pop("image")
                known.append((about, server))
                if "broken" in report:
                    notes.append(f"* `{image}` in run {run}: broke down, because {report['broken']}")
                else:
                    rows.append([f"`{image}`", str(run), *step_cells(report["trials"][0])])
    assert all(surroundings == known[0] for surroundings in known), "the images had different surroundings"
    return "\n\n".join([step_table(("Image", "Run"), rows)] * bool(rows) + ["\n".join(notes)] * bool(notes))


PAGES = {"work": lambda folders: work(*folders), "people": people, "summary": summary, "images": images}


def published():
    """The README with all tables computed again from the published files, and the runs that are still missing."""
    missing = {}

    def fill(match):
        begin, page, names = match.groups()
        folders = {name: ROOT / name for name in names.split()}
        absent = [name for name, folder in folders.items() if not any(map(steps, places(folder).values()))]
        missing.update(dict.fromkeys(absent))
        return f"{begin}\n{'**Not measured yet.**' if absent else PAGES[page]([*folders.values()])}\n<!-- end -->"

    text = README.read_text(encoding="utf-8")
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
    elif any("people" in json.loads((place / f"{n}.json").read_bytes())
             for place in places(args.folders[0]).values() for n in steps(place)):
        print(people(args.folders, args.p95, args.answered))
    else:
        print("\n\n".join(map(work, args.folders)))


if __name__ == "__main__":
    main()
