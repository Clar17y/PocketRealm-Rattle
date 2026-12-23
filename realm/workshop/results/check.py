"""Check the workshop replays and print both ingot timing distributions."""
import argparse
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
from realm.field.results.check import digest, positive, read, require
from realm.checks.build_inputs import verify_manifest

MODES = {"outward": "To Forest Edge", "gather": "Gather", "return": "To Millbrook",
         "craft": "Craft", "sell-goods": "Sell ingot"}
METRICS = {"ready_ns": "Ready", "first_home_ns": "First town response", "peak_kib": "Server peak"}
# PR3 after recovery and 20 trips, revision 101. 63,325 turns, 20 gold, four
# rubies, 100 character XP, 200 Mining XP and 160 Refining XP.
FINAL_SAVE = "f331f81b30d6afb3da689d27f7d764ef41a1737f2cb6b4cd1cbea47f8080df11"
WORK = {
    "revision": "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31",
    "oracle_sha256": "7cb1277b3c70679322a29dd93725d8d8f84b198c29b10a1f1d22098470375d94",
    "replay_sha256": "15667f26ee98381f5250e8cabc6e210d78a859a129b16fd01f74a821c29d757d",
    "games": 23, "submissions": 128,
    "accepted": {"craft": 36, "use": 8, "sell-goods": 18, "recover": 2, "sell": 2},
    "refused": {"INSUFFICIENT_ITEMS": 8, "NOT_FOUND": 14, "IS_RECOVERING": 3, "STALE_FORM": 16,
                "INVALID_ITEM_TYPE": 1, "INVALID_QUANTITY": 1, "GOLD_LIMIT": 2, "STOCK_LIMIT": 2,
                "COMBAT_ONLY": 3, "INSUFFICIENT_TURNS": 7, "REVISION_LIMIT": 1,
                "NO_CRAFTING_FACILITY": 1, "NOT_IN_TOWN": 1, "FULL_HP": 2},
}
RESTART = {"passed": ["journey", "old_discovery", "long_idle", "malformed", "invalid_saves"]}


def evidence(work, restart):
    # JSON distinguishes boolean and floating-point substitutions for exact counts.
    require(json.dumps(work, sort_keys=True) == json.dumps(WORK, sort_keys=True), "work_compare")
    require(restart == RESTART, "work_restart")


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "warmups", "processes"}
            and digest(run["binary_sha256"]), "binary or run shape")
    groups = run["processes"]
    require(positive(run["warmups"]) and run["warmups"] == 4
            and isinstance(groups, list) and len(groups) == 8, "schedule")
    samples = {key: [] for key in (*MODES, "cycle", *METRICS)}
    responses = set()
    for number, group in enumerate(groups, 1):
        require(isinstance(group, dict) and set(group) == {
            "process", *METRICS, "final_rev", "save_sha256", "responses_sha256", "samples_ns"
        }, "process shape")
        require(positive(group["process"]) and group["process"] == number, "process order")
        for key in METRICS:
            require(positive(group[key]), key)
            samples[key].append(group[key])
        require(group["ready_ns"] < group["first_home_ns"], "startup")
        require(positive(group["final_rev"]) and group["final_rev"] == 101
                and group["save_sha256"] == FINAL_SAVE, "final save")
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
            samples["cycle"].append(sum(row[key] for key in MODES))
    require(len(responses) == 1, "different responses")
    return samples, (run["binary_sha256"], responses.pop())


def table(first, repeat):
    a, original = validate(first)
    b, repeated = validate(repeat)
    require(original == repeated, "different binary or responses on repeat")
    lines = ["| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |",
             "|---|---:|---:|---:|---:|---:|"]
    labels = {**MODES, "cycle": "Sum of five requests", **METRICS}
    for key, label in labels.items():
        unit = "KiB" if key == "peak_kib" else "ms"
        cells = [f"{label} ({unit})", str(len(a[key]))]
        for series in (a, b):
            values = sorted(series[key])
            for n in (median(values), values[ceil(len(values) * .95) - 1]):
                cells.append(str(n) if unit == "KiB" else f"{n / 1e6:.4f}")
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timings", type=Path, default=HERE, help="Directory with timing.json and repeat.json")
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    evidence(read("work_compare", HERE), read("work_restart", HERE))
    first, repeat = read("timing", args.timings), read("repeat", args.timings)
    lines = table(first, repeat)
    if args.timings == HERE or args.verify_sources:
        build = read("build", HERE)
        verify_manifest(build, 149, ["realm/app/src/state.rt", "realm/workshop/src/lib.rt",
                        "realm/checks/work_bench.py"], args.verify_sources)
        if args.timings == HERE:
            require(first["binary_sha256"] == build["binary_sha256"], "recorded program")
            report = (HERE / "REPORT.md").read_text(encoding="utf-8")
            require("\n".join(lines) in report, "stale timings")
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()
