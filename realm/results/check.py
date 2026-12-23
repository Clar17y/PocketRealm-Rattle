"""Read the native game's saved evidence and reconstruct the timing table."""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from evidence.sources import unique_keys

MODES = {"turns": "Turn state", "town": "Town page", "rest": "Rest and save", "replay": "Replay page"}
EXPECTED = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"


def read(name, root=HERE):
    return json.loads((root / f"{name}.json").read_bytes(), object_pairs_hook=unique_keys)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def positive(n):
    return type(n) is int and n > 0


def digest(text):
    return isinstance(text, str) and re.fullmatch("[0-9a-f]{64}", text) is not None


def validate_sources(build, verify):
    sources = build["source_sha256"]
    require(len(sources) == 84 and {"realm/style.css", "realm/app/src/main.rt",
            "realm/checks/bench.py", "realm/gate/specs/Lib.antt"} <= sources.keys(), "source manifest")
    for name, expected in sources.items():
        require(re.fullmatch(r"[A-Za-z0-9_./-]+", name) and ".." not in name and
                not name.startswith("/") and digest(expected), "bad source entry")
        if verify:
            path = (ROOT / name).resolve()
            require(path == ROOT / name and path.is_file()
                    and sha256(path.read_bytes()).hexdigest() == expected, name)


def evidence():
    service, battles, checks = read("compare"), read("fights"), read("lifecycle")
    require(service["revision"] == EXPECTED, "game revision")
    require(service["accepted"] == {"recover":44, "rest":63, "stamina":40, "mana":38}, "accepted")
    require(service["refused"] == {"FULLY_RESTED":10, "INSUFFICIENT_TURNS":73, "IS_RECOVERING":6,
                                   "NOT_RECOVERING":6, "RESOURCE_FULL":18}, "refused")
    require(sum(service["accepted"].values()) + sum(service["refused"].values())
            == service["submissions"] == 298, "submissions")
    require(sum(service["groups"].values()) == sum(service["tiers"].values())
            == service["games"] == 276, "save count")
    require((battles["fights"], battles["rounds"], battles["draws"]) == (3460, 100677, 202367),
            "training totals")
    require(battles["counts"] == {"victory":1495, "defeat":1571, "draw":394}, "outcomes")
    for item, keys in ((service, ("oracle_sha256", "replay_sha256")),
                       (battles, ("input_sha256", "output_sha256"))):
        require(all(digest(item[key]) for key in keys), "fixture digest")
    require(sorted(checks["passed"]) == sorted("recovery rest headers origin malformed unknown_target "
            "stale simultaneous lost_response_restart save_conflict save_failure invalid_save clock_range exclusive_owner "
            "revision_limit training replay cooldown_59999_60000".split()), "lifecycle")


def validate(data, binary):
    require(digest(binary) and data["binary_sha256"] == binary, "binary")
    groups = data["processes"]
    require(data["warmups"] == 4 and len(groups) == 8, "schedule")
    saves, responses = set(), []
    samples = {k: [] for k in MODES}
    for i, group in enumerate(groups):
        require(all(positive(group[name]) for name in ("ready_ns", "first_home_ns", "peak_kib"))
                and group["ready_ns"] < group["first_home_ns"], "process measurement")
        require(group["rounds"] == 11 and len(group["samples_ns"]) == 16, "incomplete run")
        saves.add(group["save_sha256"])
        responses.append(group["responses_sha256"])
        for j, row in enumerate(group["samples_ns"]):
            order = list(MODES)
            pos = (i + j) % 4
            require(list(row) == order[pos:] + order[:pos], "order")
            for key, ns in row.items():
                require(positive(ns), "time")
                samples[key].append(ns)
    require(len(saves) == 1 and all(map(digest, saves)), "different saves")
    require(all(map(digest, responses)) and responses[:4] == responses[4:]
            and len(set(responses)) == 4, "response order or content")
    return samples, (saves, responses)


def table(runs, binary):
    (a, first), (b, second) = [validate(d, binary) for d in runs]
    require(first == second, "different outputs on repeat")
    lines = []
    for key, label in MODES.items():
        numbers = []
        for series in (a, b):
            values = sorted(series[key])
            numbers.extend([median(values), values[ceil(len(values)*.95)-1]])
        lines.append(f"| {label} | " + " | ".join(f"{n/1e6:.4f}" for n in numbers) + " |")
    for label, key, divisor in [("Ready", "ready_ns", 1e6), ("First town response", "first_home_ns", 1e6),
                                ("Server peak KiB", "peak_kib", 1)]:
        results = []
        for data in runs:
            values = sorted(g[key] for g in data["processes"])
            results.append(f"{median(values)/divisor:.3f} ({values[0]/divisor:.3f}–{values[-1]/divisor:.3f})")
        lines.append(f"| {label} | " + " | ".join(results) + " |")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-sources", action="store_true")
    parser.add_argument("--timings", type=Path, help="Read fresh timing.json and repeat.json instead")
    args = parser.parse_args()
    build = read("build")
    validate_sources(build, args.verify_sources)
    evidence()
    runs = [read(name, args.timings or HERE) for name in ("timing","repeat")]
    binary = runs[0]["binary_sha256"] if args.timings else build["binary_sha256"]
    lines = table(runs, binary)
    if not args.timings:
        report = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        require(all(line in report for line in lines), "outdated report")
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()
