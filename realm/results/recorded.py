"""Check the saved native executable, probe, observations and HTTP samples."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from evidence.sources import unique_keys
from realm.checks.build_inputs import verify_manifest
from realm.field.results.check import digest, positive, read, require
from realm.wilds.results.check import exact


def validate(run, driver, modes, metrics, first_response, earlier={}):
    """`earlier` has what the plan of an older recorded program had instead, by the fingerprint of that program."""
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "warmups", "processes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["warmups"], driver.WARMUPS, "warmups")
    groups = run["processes"]
    require(isinstance(groups, list) and len(groups) == driver.GROUPS, "process count")
    expected = driver.schedule()[2] | earlier.get(run["binary_sha256"], {})
    samples = {key: [] for key in (*modes, *metrics)}
    require(isinstance(groups[0], dict) and digest(groups[0].get("responses_sha256")), "response hash")
    identity = groups[0]["responses_sha256"]

    def collect(row, keys):
        for key in keys:
            require(positive(row[key]) and row[key] < 2**63, key)
            samples[key].append(row[key])

    for i, group in enumerate(groups, 1):
        require(isinstance(group, dict) and set(metrics) <= group.keys(), "process metrics")
        history = {k: v for k, v in group.items() if k not in metrics and k != "samples_ns"}
        exact(history, dict(expected, process=i, responses_sha256=identity), "process history or order")
        collect(group, metrics)
        total = group[first_response]
        require(group["ready_ns"] < total, "startup order")
        rows = group.get("samples_ns")
        require(isinstance(rows, list) and len(rows) == driver.CYCLES - driver.WARMUPS, "incomplete process")
        for cycle, row in enumerate(rows, driver.WARMUPS + 1):
            require(isinstance(row, dict) and list(row) == ["cycle", *modes], "request order")
            exact(row["cycle"], cycle, "cycle order")
            collect(row, modes)
            total += sum(row[k] for k in modes)
        require(total < group["elapsed_ns"], "elapsed time excludes requests")
    return samples, (run["binary_sha256"], identity)


HEADING = ("| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |",
           "|---|---:|---:|---:|---:|---:|")


def row(label, first, repeat, unit="ms"):
    cells = [f"{label} ({unit})", str(len(first))]
    for values in (sorted(first), sorted(repeat)):
        for n in (median(values), values[(95 * len(values) - 1) // 100]):
            cells.append(str(n) if unit == "KiB" else f"{n / 1e6:.4f}")
    return "| " + " | ".join(cells) + " |"


def table(first, repeat, validate, modes, metrics):
    a, original = validate(first)
    b, repeated = validate(repeat)
    require(original == repeated, "different binary or responses on repeat")
    require(any(a[key] != b[key] for key in modes), "duplicate request timings")
    return [*HEADING, *(row(label, a[key], b[key], "KiB" if key == "peak_kib" else "ms")
                        for key, label in {**modes, **metrics}.items())]


def verify_build(build, verify_sources, source_count, sources_required, probes, games, *, separate=False):
    require(isinstance(build, dict) and digest(build.get("binary_sha256")), "build executable")
    probe = build.get("probe_sha256")
    if separate:
        require(isinstance(probe, dict) and set(probe) == set(probes)
                and all(map(digest, probe.values())) and len(set(probe.values())) == len(probes),
                "distinct probes")
        identities = dict(probe)
    else:
        require(digest(probe), "probe executable")
        identities = dict.fromkeys(probes, probe)
    require(build["binary_sha256"] not in identities.values(), "game used as probe")
    identities.update(dict.fromkeys(games, build["binary_sha256"]))
    for key in ("binary_bytes", "native_tests"):
        if key in build:
            require(positive(build[key]), key)
    sources = build.get("source_sha256")
    require(isinstance(sources, dict) and all(
        isinstance(name, str) and name != "." and Path(name).as_posix() == name and digest(value)
        for name, value in sources.items()), "source manifest")
    count = build.get("source_count", source_count)
    require(positive(count) and (source_count is None or count == source_count), "source count")
    verify_manifest(build, count, sources_required, verify_sources)
    entries = build.get("observations")
    require(isinstance(entries, dict) and set(entries) == {*probes, *games}, "observations")
    for name, record in entries.items():
        require(isinstance(record, dict) and set(record) == {"binary_sha256", "result_sha256"}
                and record["binary_sha256"] == identities[name] and digest(record["result_sha256"]), name)


def fingerprints(expected):
    """Check whole results against fingerprints that do not depend on the capture hashes in the build record."""
    def evidence(name, data):
        require(name in expected, "unknown observation")
        require(sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == expected[name], name)
    return evidence


def observations(build, directory, evidence):
    for name, record in build["observations"].items():
        raw = (directory / f"{name}.json").read_bytes()
        require(sha256(raw).hexdigest() == record["result_sha256"], f"recorded {name}")
        evidence(name, json.loads(raw, object_pairs_hook=unique_keys))


def check_table(report, lines, label):
    require(report.count(lines[0]) == 1, f"missing or duplicate {label} table")
    start = report.index(lines[0])
    require(report[start:start + len(lines)] == lines, f"stale {label}")


def check_report(text, table, sentences):
    """The report has the table of its checks and says each recorded figure once."""
    check_table(text.splitlines(), table, "coverage")
    for sentence in sentences:
        require(text.count(sentence) == 1, f"stale figure: {sentence}")


def report(directory, description, table, verify_build, observations):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--timings", type=Path, default=directory, help="Directory with timing.json and repeat.json")
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    recorded = args.timings.resolve() == directory
    first, repeat = read("timing", args.timings), read("repeat", args.timings)
    lines = table(first, repeat)
    if recorded or args.verify_sources:
        build = read("build", directory)
        verify_build(build, args.verify_sources)
    if recorded:
        require(first["binary_sha256"] == build["binary_sha256"], "recorded binary")
        observations(build)
        report = (directory / "REPORT.md").read_text(encoding="utf-8").splitlines()
        check_table(report, lines, "timings")
    print(*lines, sep="\n")
