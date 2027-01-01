"""The tables of README.md, computed from the runs beside it.

    python -B -m online.speed.tables --check
    python -B -m online.speed.tables --write

online/reference/timings.py reads each run and compares it with the samples of its client first.
"""
from __future__ import annotations

import argparse
from functools import cache
from pathlib import Path
import re

from online.reference import timings

HERE = Path(__file__).resolve().parent
README = HERE / "README.md"
# The machines with the series of runs on each. `edge` looks closer at the crowds around the limits of PocketRealm's server.
SIZES = {"half": ("half", "edge"), "one": ("one",), "whole": ("whole",)}
# The three servers of the page: the runs that hold each, and what the laboratory calls it there.
SERVERS = {"PocketRealm before": ("before", "original"), "PocketRealm": ("now", "original"), "Rattle": ("now", "candidate")}
# The later runs with a newer Rattle server, which works explorations out in memory, and what the laboratory calls its servers.
TRIPS = {"PocketRealm": "original", "Rattle": "earlier", "Rattle, in one go": "candidate"}
EXPLORE = "POST /api/v1/exploration/start"
# What the runs vary on purpose. Everything else has to be the same in all of them.
VARIED = {"servers", "original.image", "candidate.settings", "lab.machine", "storage.kind", "storage.filesystem", "steps", "turns"}


@cache
def runs(series):
    """The reports of each server by number of people and run, and the limits of its machine."""
    plan, servers = timings.collect([HERE / "runs" / f"{series}-{run}" for run in (1, 2)], "people")
    return servers, timings.size(plan["lab"]["machine"])


def crowds(size, name):
    """All reports of one of the three servers on a machine."""
    version, server = SERVERS[name]
    return {key: report for series in SIZES[size] for key, report in runs(f"{series}-{version}")[0].get(server, {}).items()}


def step(reports, number):
    """What the runs report about this number of people or players."""
    return [report for (n, _), report in sorted(reports.items()) if n == number]


def trials(reports, people):
    return [report["trials"][0] for report in step(reports, people)]


def bears(size, name):
    """The largest crowd that a server bore in both runs, and the next larger one that was tried."""
    reports = crowds(size, name)
    best, _ = timings.highest(reports)
    return best, min((n for n, _ in reports if n > best), default=None)


def common(size):
    """The largest crowd that all three servers bore."""
    return min(bears(size, name)[0] for name in SERVERS)


def machine(size):
    return runs(f"{size}-now")[1]


def own(trial):
    """What a server needed, and its Redis if it has one."""
    return [use for use in (trial["use"]["server"], trial["use"]["redis"]) if use]


def both(tried, text):
    """One value of both runs."""
    return " and ".join(dict.fromkeys(map(text, tried)))


def quick(tried):
    return both(tried, lambda trial: f"{trial['p95Ms']:,.0f}") + " ms" if all(trial["p95Ms"] for trial in tried) else "–"


def needs(tried):
    """How long the answers took, and what the server needed together with its Redis."""
    return [both(tried, lambda trial: f"{trial['p50Ms']:,.1f}") + " ms", quick(tried),
            both(tried, lambda trial: f"{sum(use['cpuMs'] for use in own(trial)) / trial['useMs']:.0%}"),
            both(tried, lambda trial: f"{trial['use']['postgresql']['cpuMs'] / trial['useMs']:.0%}"),
            both(tried, lambda trial: f"{sum(use['memoryMiB'] for use in own(trial)):,.0f}") + " MiB"]


NEEDS = ("Half of the answers", "95% of the answers", "CPU", "CPU of PostgreSQL", "Memory")


def answered(tried):
    return both(tried, lambda trial: f"{trial['successes'] / trial['requests']:.1%}")


def limits():
    return timings.table(("The server gets", *SERVERS), [
        [machine(size), *(f"{best:,}{' or more' * (larger is None)}" for best, larger in (bears(size, name) for name in SERVERS))]
        for size in SIZES])


def above():
    rows = []
    for size in SIZES:
        for name in SERVERS:
            _, people = bears(size, name)
            if people:
                tried = trials(crowds(size, name), people)
                rows.append([machine(size), name, f"{people:,}", answered(tried), quick(tried)])
    return timings.table(("The server gets", "Server", "People", "Answered", NEEDS[1]), rows)


def costs():
    rows = []
    for size in SIZES:
        people = common(size)
        rows += [[f"{people:,}", name, *needs(trials(crowds(size, name), people))] for name in SERVERS]
    return timings.table(("People", "Server", *NEEDS), rows)


def shared():
    people, _ = bears("half", "Rattle")
    return timings.table(("People", "Server", *NEEDS), [
        [f"{people:,}", name, *needs(trials(runs(series)[0]["candidate"], people))]
        for name, series in (("Rattle alone", "half-now"), ("Rattle in a shared world", "half-shared"))])


@cache
def hurry(storage):
    """What each of the three servers got done without pauses, by number of players."""
    found = {version: timings.collect([HERE / "runs" / f"work-{version}-{storage}"], "players")[1] for version in ("before", "now")}
    return {name: {n: report for (n, _), report in found[version][server].items()} for name, (version, server) in SERVERS.items()}


def work(storage):
    rows = []
    for players in hurry(storage)["Rattle"]:
        for name, reports in hurry(storage).items():
            done = reports[players]["combined"]
            rows.append([f"{players:,}", name, f"{done['successesPerSec']:,.0f}", f"{done['requests'] - done['successes']:,}",
                         f"{done['p50Ms']:,.1f} ms", f"{done['p95Ms']:,.0f} ms"])
    return timings.table(("Players", "Server", "Good answers per second", "Failed", *NEEDS[:2]), rows)


@cache
def trips(kind):
    """The reports of the later runs, of each of their servers by number of people and run."""
    return timings.collect([HERE / "runs" / f"trips-{kind}-{run}" for run in (1, 2)], "players" if kind == "work" else "people")[1]


def hurried():
    """Nobody pauses, and the newer server stands beside the other two."""
    found, rows = trips("work"), []
    for players in sorted({n for n, _ in found["candidate"]}):
        for name, server in TRIPS.items():
            tried = step(found[server], players)
            done = [report["combined"] for report in tried]
            rows.append([f"{players:,}", name, both(done, lambda one: f"{one['successesPerSec']:,.0f}"),
                         both(done, lambda one: f"{one['p50Ms']:,.1f}") + " ms", both(done, lambda one: f"{one['p95Ms']:,.0f}") + " ms",
                         both(tried, lambda one: f"{one['routes'][EXPLORE]:,.0f}") + " ms"])
    return timings.table(("Players", "Server", "Good answers per second", *NEEDS[:2], "95% of the explorations"), rows)


def paused():
    """Both Rattle servers on half a processor."""
    found, rows = trips("half"), []
    for people in sorted({n for n, _ in found["candidate"]}):
        for name in ("Rattle", "Rattle, in one go"):
            tried = trials(found[TRIPS[name]], people)
            rows.append([f"{people:,}", name, answered(tried), *needs(tried)])
    return timings.table(("People", "Server", "Answered", *NEEDS), rows)


TABLES = {"limits": limits, "above": above, "costs": costs, "shared": shared, "work": work, "hurried": hurried, "paused": paused}


def page():
    """The README with its tables computed again."""
    known, later = {}, {}
    for folder in sorted((HERE / "runs").iterdir()):
        # The later runs have another program, so they are compared with each other.
        timings.same(timings.read_plan(folder), folder, later if folder.name.startswith("trips-") else known, VARIED)

    def fill(match):
        begin, name, words = match.groups()
        return f"{begin}\n{TABLES[name](*words.split())}\n<!-- end -->"

    return re.sub(r"(<!-- table (\w+)(.*?) -->)\n.*?<!-- end -->", fill, README.read_text(encoding="utf-8"), flags=re.S)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    one = parser.add_mutually_exclusive_group(required=True)
    one.add_argument("--check", action="store_true", help="compare the tables of README.md with the runs")
    one.add_argument("--write", action="store_true", help="write these tables again")
    opt = parser.parse_args(argv)
    text = page()
    if opt.write:
        README.write_text(text, encoding="utf-8", newline="\n")
    elif text != README.read_text(encoding="utf-8"):
        raise SystemExit("online/speed/README.md doesn't fit the runs, repeat with --write")
    print("The tables of online/speed/README.md fit the runs")


if __name__ == "__main__":
    main()
