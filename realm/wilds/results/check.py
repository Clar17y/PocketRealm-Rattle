"""Validate offline combat evidence and print both HTTP timing distributions."""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
from evidence.sources import unique_keys
from realm.checks.build_inputs import verify_manifest
from realm.field.results.check import digest, positive, read, require

MODES = {"fight": "Fight", "replay": "Replay"}
METRICS = {"ready_ns": "Ready", "first_hunt_ns": "First hunt response", "peak_kib": "Server peak"}
# Projected independently of the executable. The stream starts with PR2 and
# includes all 39 commits. PR4 finishes at revision 40 with 62,745 turns.
FINAL_SAVE = "91da592b6a17523b891cc6020b9e99d85df7b6412d9e27771a620f4459ed89f7"
SAVE_STREAM = "809590bb198ab3fa134f2ba78a0d94c951977eb3636b9886d5887cc1d0368e60"
COUNTS = dict(fights=20, replays=20, rounds=516, rests=19, rest_turns=255)
WILD = dict(fights=8474, rounds=150110, draws=911926,
            counts=dict(victory=3719, defeat=4696, draw=59))
SOURCE_COUNT = 218
SOURCES = ("realm/app/src/state.rt", "realm/app/src/hunt.rt", "realm/wilds/src/lib.rt",
           "realm/spoils/src/lib.rt", "realm/checks/hunt_bench.py", "realm/checks/hunt_compare.py",
           "realm/checks/hunt-reference.mjs", "realm/checks/wild-reference.mjs")


def exact(actual, expected, label):
    # JSON distinguishes true from 1 and floating-point counts from integers.
    require(json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True),
            label)


def evidence(wild, compare, restart):
    for name, data in (("wild_fights", wild), ("hunt_compare", compare), ("hunt_restart", restart)):
        require(isinstance(data, dict) and data, name)
        for key, value in data.items():
            if key.endswith("_sha256"):
                require(digest(value), key)
    exact({key: wild.get(key) for key in WILD}, WILD, "wild fight counts")
    require(digest(wild.get("input_sha256")) and digest(wild.get("output_sha256")), "wild hashes")
    require(set(compare) == {"revision", "games", "submissions", "accepted", "refused",
                             "outcomes", "oracle_sha256", "replay_sha256"}, "service fields")
    require(compare["revision"] == "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31", "oracle revision")
    for key in ("accepted", "refused", "outcomes"):
        counts = compare[key]
        require(isinstance(counts, dict) and counts and all(positive(n) for n in counts.values()), key)
    require(positive(compare["games"]) and positive(compare["submissions"]), "campaign counts")
    require(sum(compare["accepted"].values()) + sum(compare["refused"].values())
            == compare["submissions"], "submission count")
    require(sum(compare["outcomes"].values()) == compare["accepted"].get("fight"), "fight count")
    passed = restart.get("passed")
    require(isinstance(passed, list) and passed and all(isinstance(s, str) and s for s in passed)
            and len(set(passed)) == len(passed), "restart cases")


def verify_build(build, verify_sources=False):
    require(isinstance(build, dict) and digest(build.get("binary_sha256"))
            and positive(build.get("binary_bytes")) and positive(build.get("native_tests")), "build")
    sources = build.get("source_sha256")
    require(isinstance(sources, dict) and all(
        digest(value) and name != "." and Path(name).as_posix() == name
        for name, value in sources.items()
    ), "source manifest")
    verify_manifest(build, SOURCE_COUNT, SOURCES, verify_sources)


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "warmups", "processes"}
            and digest(run["binary_sha256"]), "binary or run shape")
    groups = run["processes"]
    require(positive(run["warmups"]) and run["warmups"] == 4
            and isinstance(groups, list) and len(groups) == 8, "schedule")
    samples = {key: [] for key in (*MODES, *METRICS)}
    responses = set()
    for number, group in enumerate(groups, 1):
        require(isinstance(group, dict) and set(group) == {
            "process", *METRICS, "counts", "final_rev", "save_sha256", "saves_sha256",
            "responses_sha256", "samples_ns"
        }, "process shape")
        require(positive(group["process"]) and group["process"] == number, "process order")
        for key in METRICS:
            require(positive(group[key]), key)
            samples[key].append(group[key])
        require(group["ready_ns"] < group["first_hunt_ns"], "startup order")
        exact(group["counts"], COUNTS, "process counts")
        require(positive(group["final_rev"]) and group["final_rev"] == 40
                and group["save_sha256"] == FINAL_SAVE and group["saves_sha256"] == SAVE_STREAM,
                "save history")
        require(digest(group["responses_sha256"]), "responses")
        responses.add(group["responses_sha256"])
        rows = group["samples_ns"]
        require(isinstance(rows, list) and len(rows) == 16, "incomplete process")
        for cycle, row in enumerate(rows, 5):
            require(isinstance(row, dict) and list(row) == ["cycle", *MODES], "request order")
            require(positive(row["cycle"]) and row["cycle"] == cycle, "cycle order")
            for mode in MODES:
                require(positive(row[mode]), f"{mode} time")
                samples[mode].append(row[mode])
    require(len(responses) == 1, "different responses")
    return samples, (run["binary_sha256"], responses.pop())


def table(first, repeat):
    a, original = validate(first)
    b, repeated = validate(repeat)
    require(original == repeated, "different binary or responses on repeat")
    require(a != b, "duplicate timing run")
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


def observations(build):
    """Keep historical executable identities separate from future replay runs."""
    entries = build.get("observations")
    names = ("wild_fights", "hunt_compare", "hunt_restart")
    require(isinstance(entries, dict) and set(entries) == set(names), "observation files")
    data = []
    for name in names:
        record = entries[name]
        require(isinstance(record, dict) and digest(record.get("binary_sha256")), "observation binary")
        role = "probe_sha256" if name == "wild_fights" else "binary_sha256"
        require(record["binary_sha256"] == build.get(role), "executable identity")
        raw = (HERE / f"{name}.json").read_bytes()
        require(sha256(raw).hexdigest() == record.get("result_sha256"), f"recorded {name}")
        data.append(json.loads(raw, object_pairs_hook=unique_keys))
    evidence(*data)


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
