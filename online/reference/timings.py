"""Independently recompute the trial statistics from raw client observations."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import ceil
from pathlib import Path

LEVELS = (1, 10, 100, 1000)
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


def tables(folder, levels=LEVELS):
    lines = [
        "| Players | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    routes = defaultdict(list)
    for n in levels:
        report, data = read(folder, n)
        r = report["combined"]
        lines.append(f"| {n:,} | {r['requests']:,} | {r['successes']:,} | "
                     f"{r['requests'] - r['successes']:,} | {r['requestsPerSec']:.2f} | "
                     f"{r['successesPerSec']:.2f} | {r['p50Ms']:,.2f} | {r['p95Ms']:,.2f} | "
                     f"{r['p99Ms']:,.2f} | {r['maxMs']:,.2f} |")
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
    args = parser.parse_args()
    print(tables(args.folder, args.players))
