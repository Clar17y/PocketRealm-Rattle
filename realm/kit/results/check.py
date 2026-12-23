"""Validate offline equipment evidence and print both HTTP timing distributions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
from evidence.sources import unique_keys
from gear_bench import CYCLES, GROUPS, WARMUPS, schedule
from realm.checks.build_inputs import verify_manifest
from realm.field.results.check import digest, positive, read, require
from realm.rooms.results.check import REVISION, counts
from realm.wilds.results.check import exact

MODES = {"equip": "Swap belt", "repair": "Repair mace", "sell-gear": "Sell mace", "read": "Equipment"}
METRICS = {"ready_ns": "Ready", "first_equipment_ns": "First equipment response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("kit_replay", "armed_replay")
GAMES = ("gear_compare", "gear_restart")
SOURCE_COUNT = None  # Pin with the recorded build.
SOURCES = ("realm/kit/src/lib.rt", "realm/kit/probe/src/main.rt", "realm/rest/src/lib.rt",
           *(f"realm/app/src/{name}.rt" for name in ("gear", "state", "journal_store", "page", "main")),
           *(f"realm/checks/{name}.py" for name in (*GAMES, "gear_bench", "site_bench", "journey_bench")),
           *(f"realm/checks/{name}.mjs" for name in (*PROBES, "kit-reference", "gear-reference",
                                                     "wild-reference", "room-reference")))


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "warmups", "processes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["warmups"], WARMUPS, "warmups")
    groups = run["processes"]
    require(isinstance(groups, list) and len(groups) == GROUPS, "process count")
    expected = schedule()[2]
    samples = {key: [] for key in (*MODES, *METRICS)}
    require(isinstance(groups[0], dict) and digest(groups[0].get("responses_sha256")), "response hash")
    identity = groups[0]["responses_sha256"]

    def collect(row, keys):
        for key in keys:
            require(positive(row[key]) and row[key] < 2**63, key)
            samples[key].append(row[key])

    for i, group in enumerate(groups, 1):
        require(isinstance(group, dict) and set(METRICS) <= group.keys(), "process metrics")
        history = {k: v for k, v in group.items() if k not in METRICS and k != "samples_ns"}
        exact(history, dict(expected, process=i, responses_sha256=identity), "process history or order")
        collect(group, METRICS)
        total = group["first_equipment_ns"]
        require(group["ready_ns"] < total, "startup order")
        rows = group.get("samples_ns")
        require(isinstance(rows, list) and len(rows) == CYCLES - WARMUPS, "incomplete process")
        for cycle, row in enumerate(rows, WARMUPS + 1):
            require(isinstance(row, dict) and list(row) == ["cycle", *MODES], "request order")
            exact(row["cycle"], cycle, "cycle order")
            collect(row, MODES)
            total += sum(row[k] for k in MODES)
        require(total < group["elapsed_ns"], "elapsed time excludes requests")
    return samples, (run["binary_sha256"], identity)


def table(first, repeat):
    a, identity = validate(first)
    b, other = validate(repeat)
    require(identity == other, "different binary or responses on repeat")
    require(any(a[k] != b[k] for k in MODES), "duplicate request timings")
    lines = ["| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |",
             "|---|---:|---:|---:|---:|---:|"]
    for key, label in {**MODES, **METRICS}.items():
        unit = "KiB" if key == "peak_kib" else "ms"
        cells = [f"{label} ({unit})", str(len(a[key]))]
        for run in (a, b):
            values = sorted(run[key])
            for n in (median(values), values[(95 * len(values) - 1) // 100]):
                cells.append(str(n) if unit == "KiB" else f"{n / 1e6:.4f}")
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def verify_build(build, verify_sources=False):
    require(isinstance(build, dict) and digest(build.get("binary_sha256"))
            and digest(build.get("probe_sha256")) and build["binary_sha256"] != build["probe_sha256"],
            "build executables")
    for key in ("binary_bytes", "native_tests"):
        if key in build:
            require(positive(build[key]), key)
    sources = build.get("source_sha256")
    require(isinstance(sources, dict) and all(
        isinstance(k, str) and k != "." and Path(k).as_posix() == k and digest(v)
        for k, v in sources.items()), "source manifest")
    count = build.get("source_count", SOURCE_COUNT)
    require(positive(count) and (SOURCE_COUNT is None or count == SOURCE_COUNT), "source count")
    verify_manifest(build, count, SOURCES, verify_sources)
    entries = build.get("observations")
    require(isinstance(entries, dict) and set(entries) == {*PROBES, *GAMES}, "observations")
    for name, record in entries.items():
        role = "probe_sha256" if name in PROBES else "binary_sha256"
        require(isinstance(record, dict) and set(record) == {"binary_sha256", "result_sha256"}
                and record["binary_sha256"] == build[role] and digest(record["result_sha256"]), name)


def kit(data):
    # Rows from the mask, eligibility, repair, wear and price grids in kit_replay.
    grid = [16, 64, 91 * 45, 7208 + 7206, 13465]
    exact(data.get("counts"), grid, "kit operations")
    exact(data.get("rows"), sum(grid), "kit rows")
    exact(data.get("initial"), [60, 60, 60, 90], "durability")
    exact(data.get("costs"), [[50, 75]] * 3 + [[75, 113]], "repair costs")
    exact(data.get("sale"), [[0] * 5] * 3 + [[20, 40, 80, 160, 320]], "prices")
    repairs = []
    for rarity in range(1, 6):
        # Boundary pairs and three endpoints give five words losing one
        # point and two for each larger loss. Only maxima above loss survive.
        words = 3 + 2 * (6 - rarity)
        decay = [5 * 89] + [2 * (90 - d) for d in range(2, 7 - rarity)]
        repairs.append(dict(rarity=rarity, words=words, destroyed=91 * words - sum(decay), decay=decay))
    exact(data.get("repair"), repairs, "repair grid")
    exact(data.get("wear"), [
        dict(enhanced=0, hitCounts=501, warnings=1676, breaks=2338, alreadyBroken=501),
        dict(enhanced=1, hitCounts=501, warnings=1852, breaks=2587, alreadyBroken=501),
    ], "wear grid")


def armed(data):
    counts(data, "counts", {"hunts", "ambushes", "rooms", "rounds", "rngDraws", "playerHits", "mobHits",
                            "draws", "defends", "spells", "manaRegen", "partialDefeats",
                            "armorChanges", "dodgeChanges"})
    c = data["counts"]
    exact([c[k] for k in ("hunts", "ambushes", "rooms")], [1978, 3925, 3909], "combat grids")
    exact(data.get("sizes"), [789, 784, 768, 800, 768], "room sizes")
    rows = c["hunts"] + c["ambushes"] + c["rooms"]
    exact(data.get("rows"), rows, "combat rows")
    rounds = c["rounds"]
    require(rows + 99 * c["draws"] <= rounds <= 100 * rows and c["draws"] <= rows - c["rooms"]
            and c["partialDefeats"] <= c["rooms"] and c["manaRegen"] <= c["ambushes"]
            and c["playerHits"] <= 2 * rounds and c["mobHits"] <= 5 * rounds
            and max(c["defends"], c["spells"]) <= rounds and c["rngDraws"] <= 18 * rounds
            and max(c["armorChanges"], c["dodgeChanges"]) <= rows // 2, "combat totals")


def comparisons(data):
    exact(data.get("names"), ["Rat Hide Gloves", "Spider Silk Belt", "Boar Hide Boots", "Boar Tusk Mace"],
          "templates")
    games, total = data.get("games"), data.get("submissions")
    require(positive(games) and games == counts(data, "starts", {"PR5", "PR6", "PR7"})
            and positive(total) and total >= max(100, games), "campaigns")
    actions = {"equip", "unequip", "repair", "sell-gear", "fight", "recover"}
    errors = {"STALE_FORM", "INVALID_SLOT", "NOT_FOUND", "ITEM_EQUIPPED", "NOT_SELLABLE", "NOT_IN_TOWN",
              "INSUFFICIENT_LEVEL", "INSUFFICIENT_TURNS", "IS_RECOVERING", "GOLD_LIMIT"}
    require(counts(data, "accepted", actions) + counts(data, "refused", errors) == total, "submissions")
    a = data["accepted"]
    require(counts(data, "repairs", {"full", "refilled", "destroyed"}) == a["repair"]
            == counts(data, "costs", {"0", "50", "75", "113"})
            and data["costs"]["0"] == data["repairs"]["full"], "repair totals")
    require(counts(data, "prices") == a["sell-gear"] and set(data["prices"]) <= {
        "1", "9", "19", "39", "79", "159", "20", "40", "80", "160", "320"}, "sales")
    require(counts(data, "outcomes") == a["fight"] and {"victory", "knockout"} <= data["outcomes"].keys(),
            "outcomes")
    counts(data, "wear", {"ordinary", "enhanced", "warnings", "breaks", "playerHitsLanded", "mobHitsLanded"})
    wear = data["wear"]
    require(wear["ordinary"] + wear["enhanced"] == a["fight"]
            and wear["warnings"] + wear["breaks"] <= 4 * a["fight"], "wear totals")


def evidence(name, data):
    require(isinstance(data, dict) and name in (*PROBES, *GAMES), name)
    for key, value in data.items():
        if key.endswith("_sha256"):
            require(digest(value), key)
    if name == "gear_restart":
        passed = data.get("passed")
        require(isinstance(passed, list) and passed and all(isinstance(s, str) and s for s in passed)
                and len(set(passed)) == len(passed) and positive(data.get("rejected")), "restart cases")
        return
    require(data.get("revision") == REVISION, "oracle revision")
    output = "output_sha256" if name in PROBES else "replay_sha256"
    require(digest(data.get("input_sha256")) and digest(data.get(output)), "observation hashes")
    {"kit_replay": kit, "armed_replay": armed, "gear_compare": comparisons}[name](data)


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
