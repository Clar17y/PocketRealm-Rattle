"""Check the saved native executable, probe, observations and HTTP samples."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from evidence.sources import unique_keys
from realm.checks.build_inputs import verify_manifest
from realm.field.results.check import digest, positive, read, require


def table(first, repeat, validate, modes, metrics):
    a, original = validate(first)
    b, repeated = validate(repeat)
    require(original == repeated, "different binary or responses on repeat")
    require(any(a[key] != b[key] for key in modes), "duplicate request timings")
    lines = ["| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |",
             "|---|---:|---:|---:|---:|---:|"]
    for key, label in {**modes, **metrics}.items():
        unit = "KiB" if key == "peak_kib" else "ms"
        cells = [f"{label} ({unit})", str(len(a[key]))]
        for series in (a, b):
            values = sorted(series[key])
            for n in (median(values), values[(95 * len(values) - 1) // 100]):
                cells.append(str(n) if unit == "KiB" else f"{n / 1e6:.4f}")
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def verify_build(build, verify_sources, source_count, sources_required, probes, games):
    require(isinstance(build, dict) and digest(build.get("binary_sha256"))
            and digest(build.get("probe_sha256")) and build["binary_sha256"] != build["probe_sha256"],
            "build executables")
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
        role = "probe_sha256" if name in probes else "binary_sha256"
        require(isinstance(record, dict) and set(record) == {"binary_sha256", "result_sha256"}
                and record["binary_sha256"] == build[role] and digest(record["result_sha256"]), name)


def observations(build, directory, evidence):
    for name, record in build["observations"].items():
        raw = (directory / f"{name}.json").read_bytes()
        require(sha256(raw).hexdigest() == record["result_sha256"], f"recorded {name}")
        evidence(name, json.loads(raw, object_pairs_hook=unique_keys))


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
        require(report.count(lines[0]) == 1, "missing or duplicate timing table")
        start = report.index(lines[0])
        require(report[start:start + len(lines)] == lines, "stale timings")
    print(*lines, sep="\n")
