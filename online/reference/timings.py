"""Independently recompute the trial statistics from raw client observations."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import ceil
from pathlib import Path

LEVELS = (1, 10, 100, 1000)
SERVERS = ("original", "candidate")
COLUMNS = ("Requests", "HTTP 200", "Other", "Requests/s", "200/s", "p50 ms", "p95 ms", "p99 ms", "Max ms")
NEEDS = ("CPU ms/request", "PostgreSQL ms/request", "Memory MiB", "Client CPU")
PEOPLE = ("Wanted/s", "Answered/s", "Answered", "p50 ms", "p95 ms", "p99 ms", "Late", "Dropped", "Client delay ms")
PROGRAMS = {"server": "Server", "redis": "Redis", "postgresql": "PostgreSQL", "client": "Client"}
ROOT = Path(__file__).resolve().parent / "measurements"
TRACE = (
    "GET /player", "GET /turns", "GET /player/skills", "GET /hp", "GET /resources", "GET /zones",
    "PATCH /player/settings", "POST /zones/travel", "POST /zones/travel",
    "POST /exploration/start", "POST /combat/start", "GET /player",
)
TRACE = tuple(route.replace(" /", " /api/v1/") for route in TRACE)


def calculate(rows):
    times = sorted(row["us"] for row in rows)
    assert times and times[0] > 0
    counts = Counter(row["code"] for row in rows)
    summary = {
        "requests": len(times), "successes": counts["200"], "statuses": dict(counts),
        "meanMs": sum(times) / (len(times) * 1000), "maxMs": times[-1] / 1000,
    }
    for p in (50, 90, 95, 99):
        summary[f"p{p}Ms"] = times[ceil(p * len(times) / 100) - 1] / 1000
    return summary


def verify(rows, report, elapsed=None):
    for key, value in calculate(rows).items():
        if key == "meanMs":
            assert abs(report[key] - value) <= 0.00051, (key, report[key], value)
        else:
            assert report[key] == value, (key, report[key], value)
    if elapsed is not None:
        assert elapsed > 0
        assert abs(report["elapsedMs"] - elapsed) < 0.002
        for count, rate in [("requests", "requestsPerSec"), ("successes", "successesPerSec")]:
            assert abs(report[rate] - report[count] * 1000 / elapsed) < 0.006


def read(folder, n):
    report = json.loads((folder / f"{n}.json").read_bytes())
    with gzip.open(folder / f"{n}.samples.json.gz", "rt", encoding="utf-8") as data:
        trials = json.load(data)
    assert len(trials) == len(report["trials"]) == 3
    assert report["players"] == n
    by_route = defaultdict(list)
    total = []
    elapsed = 0
    for samples, summary in zip(trials, report["trials"], strict=True):
        assert len(samples) == n * len(TRACE)
        if "sockets" in summary:
            assert summary["sockets"]["connected"] == n
            assert 0 <= summary["sockets"]["disconnected"] <= n
            assert all(value >= 0 for value in summary["sockets"]["events"].values())
        routes = defaultdict(list)
        for offset, row in enumerate(samples):
            assert (row["actor"], row["position"]) == divmod(offset, len(TRACE))
            assert row["route"] == TRACE[row["position"]]
            routes[row["route"]].append(row)
            by_route[row["route"]].append(row)
        verify(samples, summary, summary["elapsedMs"])
        for key, rows in routes.items():
            verify(rows, summary["byRoute"][key])
        total.extend(samples)
        elapsed += summary["elapsedMs"]
    verify(total, report["combined"], elapsed)
    return report, by_route


def head(*labels, columns=COLUMNS):
    return ["| " + " | ".join(labels + columns) + " |",
            "| ---: |" + " --- |" * (len(labels) - 1) + " ---: |" * len(columns)]


def row(r, *labels):
    return "| " + " | ".join(labels) + (
        f" | {r['requests']:,} | {r['successes']:,} | "
        f"{r['requests'] - r['successes']:,} | {r['requestsPerSec']:.2f} | "
        f"{r['successesPerSec']:.2f} | {r['p50Ms']:,.2f} | {r['p95Ms']:,.2f} | "
        f"{r['p99Ms']:,.2f} | {r['maxMs']:,.2f} |")


def needs(report):
    """Whether a server uses Redis, and what it needs together with that. PostgreSQL works for both."""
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
    return redis, (f" {cpu(*own) / total['requests']:.2f} | {cpu('postgresql') / total['requests']:.2f} | "
                   f"{memory:,.0f} | {cpu('client') / total['elapsedMs']:.0%} |")


def compare(folder, levels=LEVELS):
    """Both servers of one run. They took turns, and only the server and its Redis may differ."""
    lines = head("Players", "Server", columns=COLUMNS + NEEDS)
    known = None
    for n in levels:
        reports = [read(folder / name, n)[0] for name in SERVERS]
        servers = []
        for first, name, report in zip((1, 2), SERVERS, reports, strict=True):
            assert report["server"]["name"] == name
            assert [trial["turn"] for trial in report["trials"]] == [first, first + 2, first + 4]
            redis, cells = needs(report)
            lines.append(row(report["combined"], f"{n:,}", name) + cells)
            servers.append((f"{name}, {'with' if redis else 'without'} Redis", report["server"]))
        same = [{key: value for key, value in report.items()
                 if key not in {"server", "players", "trials", "combined"}} for report in reports]
        known = known or (servers, same[0])
        assert same == [known[1]] * 2 and servers == known[0], "the runs had different surroundings"
    servers, same = known
    about = [f"* {name}: `{json.dumps(value)}`" for name, value in [*servers, ("both", same)]]
    return "\n".join([*about, "", "CPU time and memory include Redis for a server that uses it.", "", *lines])


def read_step(folder, n):
    """One step of a run whose people pause. Its samples start with the warm-up, before the time 0."""
    report = json.loads((folder / f"{n}.json").read_bytes())
    with gzip.open(folder / f"{n}.samples.json.gz", "rt", encoding="utf-8") as data:
        (samples,) = json.load(data)
    (trial,) = report["trials"]
    end = report["measuredMs"]
    assert report["people"] == trial["sockets"]["connected"] == n
    assert {row["actor"] for row in samples} == set(range(n)) and all(row["wanted"] < end for row in samples)
    wanted = [row for row in samples if row["wanted"] >= 0]
    sent = [row for row in wanted if row["us"] is not None]
    arrived = sum(row["code"] == "200" and 0 <= row["sent"] + row["us"] / 1000 < end for row in samples)
    verify(sent, trial | {"requests": trial["requests"] - trial["unsent"]})
    assert (trial["requests"], trial["late"]) == (len(wanted), sum(row["late"] for row in wanted))
    for key, count in [("requestsPerSec", len(wanted)), ("successesPerSec", arrived)]:
        assert abs(trial[key] - count * 1000 / end) < 0.006, (key, trial[key], count)
    return report, trial


def step_row(n, trial):
    cells = [f"{n:,}", f"{trial['requestsPerSec']:,.1f}", f"{trial['successesPerSec']:,.1f}",
             f"{trial['successes'] / trial['requests']:.2%}",
             *(f"{trial[key]:,.1f}" for key in ("p50Ms", "p95Ms", "p99Ms")), f"{trial['late']:,}",
             f"{trial['sockets']['disconnected']:,}", f"{trial['clientDelayP99Ms']:.1f}"]
    # Nothing is known about the containers of an external server.
    use = [trial["use"][key] for key in PROGRAMS] if "use" in trial else []
    cells += [f"{part['cpuMs'] / trial['useMs']:.0%}" if part else "none" for part in use]
    cells += [f"{part['memoryMiB']:,.0f}" if part else "none" for part in use]
    return "| " + " | ".join(cells) + " |"


def verdict(steps, p95, answered):
    """Name the highest step within both limits."""
    # A share of exactly 99.9% is enough, whatever its last binary digit says.
    good = [n for n, trial in steps.items()
            if trial["p95Ms"] < p95 and 100 * trial["successes"] / trial["requests"] > answered - 1e-9]
    limits = f"p95 below {p95:g} ms and at least {answered:g}% of the requests answered"
    if not good:
        return f"No step has {limits}."
    text = f"The highest step with {limits}: **{good[-1]:,} people**."
    if missed := [f"{n:,}" for n in steps if n < good[-1] and n not in good]:
        text += " A lower step missed them: " + ", ".join(missed) + "."
    if good[-1] == max(steps):
        text += " No higher step was measured, so it may bear more."
    return text


def people(folder, p95, answered):
    """The surroundings of one server, and its table."""
    reports, steps = [], {}
    for n in sorted(int(path.stem) for path in folder.glob("*.json")):
        report, steps[n] = read_step(folder, n)
        reports.append({key: value for key, value in report.items() if key not in {"people", "trials"}})
    about = reports[0]
    assert all(report == about for report in reports), "the steps had different surroundings"
    if server := about.pop("server", None):
        changed = [f"{key}={value}" for key, value in server.pop("settings").items()] + server.pop("arguments", [])
        place = {"disk": "on disk", "memory": "in memory"}[about["storage"]["kind"]]
        lines = [f"## {server['name'].capitalize()}, PostgreSQL {place}", "", f"`{json.dumps(server)}`", "",
                 "Settings that differ from the server's defaults: " + (", ".join(f"`{item}`" for item in changed) or "none") + "."]
    else:
        lines = ["## External server", "", "The lab knows neither its program nor its settings."]
    use = [title + unit for unit in (" CPU", " MiB") for title in PROGRAMS.values()] if "use" in steps[n] else []
    lines += ["", *head("People", columns=(*PEOPLE, *use)), *(step_row(n, trial) for n, trial in steps.items()), ""]
    failures = {n: Counter(trial["statuses"]) + Counter({"never sent": trial["unsent"]}) for n, trial in steps.items()}
    failed = [f"* {n:,} people: " + ", ".join(f"{count:,} × {code}" for code, count in codes.items() if code != "200")
              for n, codes in failures.items() if codes.total() > codes["200"]]
    return about, "\n".join([*lines, *failed, *[""] * bool(failed), verdict(steps, p95, answered)])


def pauses(folder, p95=500, answered=99.9):
    """A table for each server of a run whose people pause between two clicks."""
    folders = [folder / name for name in SERVERS] if (folder / SERVERS[0]).is_dir() else [folder]
    abouts, pages = zip(*(people(place, p95, answered) for place in folders), strict=True)
    assert all(about == abouts[0] for about in abouts), "the servers had different surroundings"
    about = abouts[0]
    pause, warm, measured, limit = (about[key] / 1000 for key in ("pauseMs", "warmMs", "measuredMs", "timeoutMs"))
    return "\n\n".join([
        f"Everybody has a live connection and clicks every {pause:g} seconds on average, evenly between {pause * 0.4:g} and "
        f"{pause * 1.6:g}. That pace is an assumption. {measured:g} seconds count, after {warm:g} seconds of warm-up. "
        f"A request without an answer fails after {limit:g} seconds. 100% CPU is one processor.",
        f"`{json.dumps(about)}`", *pages])


def tables(folder, levels=LEVELS):
    lines = head("Players")
    routes = defaultdict(list)
    for n in levels:
        report, data = read(folder, n)
        lines.append(row(report["combined"], f"{n:,}"))
        for route, samples in data.items():
            stats = calculate(samples)
            routes[route].append(f"{stats['p95Ms']:,.2f}")
    lines += ["", "### Response time by route", "",
              "The columns show p95 in milliseconds at each player count, including failed requests.", "",
              "| Route | " + " | ".join(f"{n:,}" for n in levels) + " |",
              "| --- |" + " ---: |" * len(levels)]
    for path, cells in routes.items():
        lines.append("| `" + path + "` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT)
    parser.add_argument("--players", nargs="+", type=int, choices=LEVELS, default=LEVELS)
    parser.add_argument("--p95", type=float, default=500, metavar="MS",
                        help="a server stays quick for its people below this (default 500)")
    parser.add_argument("--answered", type=float, default=99.9, metavar="PERCENT",
                        help="and when it answers at least this share of their requests (default 99.9)")
    args = parser.parse_args()
    if any("people" in json.loads(path.read_bytes()) for path in args.folder.rglob("[0-9]*.json")):
        print(pauses(args.folder, args.p95, args.answered))
    elif (args.folder / SERVERS[0]).is_dir():
        print(compare(args.folder, args.players))
        for name in SERVERS:
            print(f"\n## {name.capitalize()}\n\n{tables(args.folder / name, args.players)}")
    else:
        print(tables(args.folder, args.players))
