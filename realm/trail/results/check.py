"""Check both journey histories, then print the two HTTP timing distributions."""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
from evidence.sources import unique_keys
from realm.checks.build_inputs import verify_manifest
from realm.field.results.check import digest, positive, read, require
from realm.wilds.results.check import exact
from journey_bench import Campaign, CYCLES, GROUPS, WARMUPS
from journey_compare import KINDS, RESULTS

MODES = {"explore": "Explore", "replay": "Replay"}
METRICS = {"ready_ns": "Ready", "first_explore_ns": "First explore response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
PROBES = ("trail_replay", "ambush_replay", "finds_replay")
GAMES = ("journey_compare", "journey_restart")
SOURCES = ("realm/app/src/state.rt", "realm/app/src/journey.rt", "realm/app/src/journal_store.rt",
           "realm/app/src/page.rt", "realm/trail/src/lib.rt", "realm/trail/probe/src/main.rt",
           "realm/dens/src/lib.rt", "realm/finds/src/lib.rt", "realm/wilds/src/lib.rt",
           "realm/checks/journey_bench.py", "realm/checks/journey-reference.mjs",
           *(f"realm/checks/{name}.mjs" for name in PROBES),
           *(f"realm/checks/{name}.py" for name in GAMES))


def history(journeys):
    require(isinstance(journeys, list) and len(journeys) == CYCLES, "journey count")
    campaign = Campaign()
    try:
        for cycle, save in enumerate(journeys, 1):
            require(isinstance(save, str) and save.isascii(), "journey save")
            campaign.accept(save.encode("ascii"))
            campaign.counts["replays"] += 1
            if cycle < CYCLES:
                # Reconstruct all intervening recovery, travel and rest commits.
                list(campaign.prepare())
        return campaign.result()
    except (AssertionError, ValueError) as error:
        raise ValueError(f"journey {cycle} failed validation: {error}") from error


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "warmups", "journeys", "processes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    groups = run["processes"]
    require(positive(run["warmups"]) and run["warmups"] == WARMUPS
            and isinstance(groups, list) and len(groups) == GROUPS, "schedule")
    expected = history(run["journeys"])
    samples = {key: [] for key in (*MODES, *METRICS)}
    responses = set()
    for number, group in enumerate(groups, 1):
        require(isinstance(group, dict) and set(group) == {
            "process", *METRICS, *expected, "responses_sha256", "samples_ns"
        }, "process shape")
        require(positive(group["process"]) and group["process"] == number, "process order")
        exact({key: group[key] for key in expected}, expected, "campaign counts, balances or hashes")
        require(digest(group["responses_sha256"]), "response hash")
        responses.add(group["responses_sha256"])
        for key in METRICS:
            require(positive(group[key]) and group[key] < 2**63, key)
            samples[key].append(group[key])
        require(group["ready_ns"] < group["first_explore_ns"], "startup order")
        rows = group["samples_ns"]
        require(isinstance(rows, list) and len(rows) == CYCLES - WARMUPS, "incomplete process")
        total = group["first_explore_ns"]
        for cycle, row in enumerate(rows, WARMUPS + 1):
            require(isinstance(row, dict) and list(row) == ["cycle", *MODES], "request order")
            require(positive(row["cycle"]) and row["cycle"] == cycle, "cycle order")
            for key in MODES:
                require(positive(row[key]), key)
                samples[key].append(row[key])
                total += row[key]
        require(total < group["elapsed_ns"], "elapsed time excludes requests")
    require(len(responses) == 1, "different responses")
    return samples, (run["binary_sha256"], expected["saves_sha256"], responses.pop())


def table(first, repeat):
    a, original = validate(first)
    b, repeated = validate(repeat)
    require(original == repeated, "different binary, saves or responses on repeat")
    require(any(a[key] != b[key] for key in MODES), "duplicate request timings")
    lines = ["| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |",
             "|---|---:|---:|---:|---:|---:|"]
    for key, label in {**MODES, **METRICS}.items():
        unit = "KiB" if key == "peak_kib" else "ms"
        cells = [f"{label} ({unit})", str(len(a[key]))]
        for series in (a, b):
            values = sorted(series[key])
            for n in (median(values), values[ceil(len(values) * .95) - 1]):
                cells.append(str(n) if unit == "KiB" else f"{n / 1e6:.4f}")
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def verify_build(build, verify_sources=False):
    require(isinstance(build, dict) and digest(build.get("binary_sha256"))
            and digest(build.get("probe_sha256")) and positive(build.get("binary_bytes"))
            and positive(build.get("native_tests")), "build")
    for key in ("contract_commit", "initial_integration"):
        require(isinstance(build.get(key), str) and re.fullmatch("[0-9a-f]{40}", build[key]), key)
    affinity = build.get("affinity")
    require(isinstance(affinity, list) and affinity and all(type(n) is int and n >= 0 for n in affinity)
            and len(set(affinity)) == len(affinity), "CPU affinity")
    builds = build.get("successful_builds")
    require(isinstance(builds, list) and builds, "successful builds")
    runs = set()
    for row in builds:
        require(isinstance(row, dict) and isinstance(row.get("run"), str) and row["run"]
                and row["run"] not in runs and positive(row.get("peak_kib"))
                and type(row.get("wall_s")) in (int, float) and 0 < row["wall_s"] < 2**63,
                "build measurement")
        runs.add(row["run"])
    sources = build.get("source_sha256")
    require(isinstance(sources, dict) and all(
        digest(value) and name != "." and Path(name).as_posix() == name
        for name, value in sources.items()
    ), "source manifest")
    # The final native build supplies the full inventory, including shared kernels.
    verify_manifest(build, len(sources), SOURCES, verify_sources)
    entries = build.get("observations")
    require(isinstance(entries, dict) and set(entries) == {*PROBES, *GAMES}, "observations")
    for name, record in entries.items():
        role = "probe_sha256" if name in PROBES else "binary_sha256"
        require(isinstance(record, dict) and set(record) == {"binary_sha256", "result_sha256"}
                and record["binary_sha256"] == build[role] and digest(record["result_sha256"]), name)


def evidence(name, data):
    require(isinstance(data, dict) and data, name)
    for key, value in data.items():
        if key.endswith("_sha256"):
            require(digest(value), key)
    if name == "journey_restart":
        passed = data.get("passed")
        require(isinstance(passed, list) and passed and all(isinstance(s, str) and s for s in passed)
                and len(set(passed)) == len(passed) and positive(data.get("rejected")), "restart cases")
        return
    if name != "ambush_replay" or "revision" in data:
        require(data.get("revision") == REVISION, "oracle revision")
    hashes = ("input_sha256", "output_sha256") if name in PROBES else ("oracle_sha256", "replay_sha256")
    require(all(digest(data.get(key)) for key in hashes), "observation hashes")

    def counts(key, labels=None, allow_zero=()):
        values = data.get(key)
        require(isinstance(values, dict) and values and all(
            positive(n) or (label in allow_zero and type(n) is int and n == 0)
            for label, n in values.items())
                and (labels is None or set(values) == set(labels)), key)
        return sum(values.values())

    if name == "journey_compare":
        require(positive(data.get("games")) and positive(data.get("submissions"))
                and counts("accepted") + counts("refused") == data["submissions"], "submissions")
        require(counts("tiers", "1234") == counts("spend", ("full", "partial"))
                == data["accepted"].get("explore"), "explore counts")
        counts("events", KINDS[1:])
        require(counts("outcomes", RESULTS[1:]) == counts("roles", ("trash", "elite"))
                == data["events"]["ambush"], "ambush counts")
    elif name == "ambush_replay":
        require(positive(data.get("fights")) and positive(data.get("rounds")) and positive(data.get("draws"))
                and counts("counts", ("victory", "defeat", "draw"), ("draw",)) == data["fights"]
                and data["fights"] <= data["rounds"] <= 100 * data["fights"], "fights")
    elif name == "trail_replay":
        operations = ("tape", "ambush", "node", "exit", "site", "cacheFamily")
        require(positive(data.get("rows")) and counts("counts", operations) == data["rows"], "trail rows")
        for key in ("turns", "tapeDraws", "emptyTapes", "simultaneousTurns", "slots", "layouts"):
            require(positive(data.get(key)), key)
        require(4 * data["turns"] <= data["tapeDraws"] <= 6 * data["turns"], "tape draws")
    else:
        def total(values, size):
            require(isinstance(values, list) and len(values) == size and all(map(positive, values)), name)
            return sum(values)

        gems = data.get("gems")
        require(positive(data.get("rows")) and positive(data.get("caches"))
                and isinstance(gems, list) and len(gems) == 2, "finds counts")
        require(sum(total(row, 3) for row in gems) == total(data.get("gear"), 5)
                == total(data.get("rarity"), 6) == data["caches"]
                and data["caches"] + total(data.get("events"), 10) == data["rows"], "finds rows")


def observations(build):
    for name, record in build["observations"].items():
        raw = (HERE / f"{name}.json").read_bytes()
        require(sha256(raw).hexdigest() == record["result_sha256"], f"recorded {name}")
        evidence(name, json.loads(raw, object_pairs_hook=unique_keys))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timings", type=Path, default=HERE, help="Directory with timing.json and repeat.json")
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    recorded = args.timings.resolve() == HERE
    first, repeat = read("timing", args.timings), read("repeat", args.timings)
    lines = table(first, repeat)
    if recorded or args.verify_sources:
        build = read("build", HERE)
        verify_build(build, args.verify_sources)
    if recorded:
        require(first["binary_sha256"] == build["binary_sha256"], "recorded binary")
        observations(build)
        report = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        require(report.count(lines[0]) == 1, "missing or duplicate timing table")
        start = report.index(lines[0])
        require(report[start:start + len(lines)] == lines, "stale timings")
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()
