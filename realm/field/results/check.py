"""Validate the saved replays and print both Forest Edge timing distributions."""
import argparse
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
from evidence.sources import unique_keys
from realm.checks.build_inputs import verify_manifest

MODES = {"outward": "To Forest Edge", "gather": "Gather", "return": "To Millbrook", "sell": "Sell"}
# PR2 after recovery and 20 trips. Revision 81, 64,025 turns, seed 4092090893,
# 20 gold, 20 character XP, skills 35/35/30, one Rough Ruby and one Tree Resin.
FINAL_SAVE = "fa23a08e1632be56fe3e83d6cb81fe2d75d82bcc2b2d84280d3c5666f46fd970"
# Expected PR2 replays from compare.py and field_compare.py at the pinned fixture inputs.
SERVICE_REPLAY = "219444df71d43a50f75e94bf0b3db24664cf9b25e692409a78f13b253ef64151"
FIELD = {
    "revision": "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31",
    "oracle_sha256": "5208b22a47fa5468e7bca9127f4d88b67b5d28f7fdd9e6e2a1a25e46ae381d47",
    "replay_sha256": "4bf8736ac3afe29d19a7b4cd8e4e9abf9442907e20cc6210125b1c9e7025e69f",
    "games": 21, "submissions": 91,
    "accepted": {"travel": 11, "gather": 39, "sell": 10},
    "refused": {"ALREADY_IN_ZONE": 2, "STALE_FORM": 1, "NOT_IN_TOWN": 1, "WRONG_ZONE": 1,
                "INVALID_QUANTITY": 4, "NOT_FOUND": 7, "INSUFFICIENT_TURNS": 4,
                "IS_RECOVERING": 2, "INVALID_TURNS": 6, "NODE_DEPLETED": 1, "GOLD_LIMIT": 2},
}
UPGRADE = {"passed": ["fresh_pr2", "pr1_battle", "restart_retries", "travel_gather_sale",
                      "skill_reset", "long_saves", "invalid_saves"]}


def read(name, root=HERE):
    return json.loads((root / f"{name}.json").read_bytes(), object_pairs_hook=unique_keys)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def evidence(field, service, upgrade):
    # Service inputs and outcomes match the previous study. PR2 changes the replay bytes.
    original = read("compare", REALM / "results")
    original["replay_sha256"] = SERVICE_REPLAY
    for name, data, expected in (("field_compare", field, FIELD), ("compare", service, original)):
        # Compare exact labels and counts, distinguishing e.g. true and 1.
        require(json.dumps(data, sort_keys=True) == json.dumps(expected, sort_keys=True), name)
    require(upgrade == UPGRADE, "upgrade")


def positive(value):
    return type(value) is int and value > 0


def validate(run):
    require(isinstance(run, dict) and digest(run.get("binary_sha256")), "binary")
    groups = run.get("processes")
    require(type(run.get("warmups")) is int and run["warmups"] == 4
            and isinstance(groups, list) and len(groups) == 8, "schedule")
    samples = {key: [] for key in (*MODES, "cycle", "ready_ns", "first_home_ns", "peak_kib")}
    responses = set()
    for number, group in enumerate(groups, 1):
        require(isinstance(group, dict) and positive(group.get("process"))
                and group["process"] == number, "process order")
        for key in ("ready_ns", "first_home_ns", "peak_kib"):
            require(positive(group.get(key)), key)
            samples[key].append(group[key])
        require(group["ready_ns"] < group["first_home_ns"], "startup")
        require(positive(group.get("final_rev")) and group["final_rev"] == 81
                and group.get("save_sha256") == FINAL_SAVE, "final save")
        require(digest(group.get("responses_sha256")), "responses")
        responses.add(group["responses_sha256"])
        rows = group.get("samples_ns")
        require(isinstance(rows, list) and len(rows) == 16, "incomplete process")
        for cycle, row in enumerate(rows, 5):
            require(isinstance(row, dict) and list(row) == ["cycle", "node", *MODES], "request order")
            require(positive(row["cycle"]) and row["cycle"] == cycle and type(row["node"]) is int
                    and row["node"] == (cycle - 1) % 3, "cycle or node order")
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
    labels = dict(MODES, cycle="Sum of four requests", ready_ns="Ready",
                  first_home_ns="First town response", peak_kib="Server peak")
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
    evidence(read("field_compare"), read("compare"), read("upgrade"))
    first, repeat = read("timing", args.timings), read("repeat", args.timings)
    lines = table(first, repeat)
    if args.timings == HERE or args.verify_sources:
        build = read("build")
        verify_manifest(build, 128, ["realm/app/src/state.rt", "realm/field/src/lib.rt",
                        "realm/checks/field_bench.py"], args.verify_sources)
        if args.timings == HERE:
            require(first["binary_sha256"] == build["binary_sha256"], "recorded binary")
            text = (HERE / "REPORT.md").read_text(encoding="utf-8")
            require("\n".join(lines) in text, "outdated timing table")
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()
