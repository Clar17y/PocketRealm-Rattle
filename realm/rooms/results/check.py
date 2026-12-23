"""Check site observations and print the two automatic-room timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
from realm.results import recorded
from realm.field.results.check import digest, positive, read, require
from realm.wilds.results.check import exact
from site_bench import CYCLES, GROUPS, WARMUPS, schedule

MODES = {"room": "Room", "replay": "Replay"}
METRICS = {"ready_ns": "Ready", "first_sites_ns": "First sites response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
PROBES = ("room_replay", "coffer_replay")
GAMES = ("site_compare", "site_restart")
SOURCE_COUNT = 316
SOURCES = ("realm/app/src/state.rt", "realm/app/src/site.rt", "realm/app/src/journal_store.rt",
           "realm/app/src/page.rt", "realm/rooms/src/lib.rt", "realm/rooms/probe/src/main.rt",
           "realm/coffer/src/lib.rt", "realm/sitegate/src/lib.rt", "realm/wilds/src/lib.rt",
           "realm/checks/site_bench.py", "realm/checks/journey_bench.py",
           *(f"realm/checks/{name}-reference.mjs" for name in ("room", "coffer", "site")),
           *(f"realm/checks/{name}.mjs" for name in PROBES),
           *(f"realm/checks/{name}.py" for name in GAMES))
STACKS = ("Rat Tail", "Rat Pelt", "Spider Silk", "Boar Hide", "Boar Tusk", "Copper Ore",
          "Oak Log", "Forest Sage", "Rough Ruby", "Tree Resin", "Raw Amber", "Minor Health Potion")


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "warmups", "processes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    groups = run["processes"]
    require(positive(run["warmups"]) and run["warmups"] == WARMUPS
            and isinstance(groups, list) and len(groups) == GROUPS, "schedule")
    # Recompute the exact save history. Response bytes are consistency-only.
    expected = schedule()[2]
    samples = {key: [] for key in (*MODES, *METRICS)}
    responses = set()
    for number, group in enumerate(groups, 1):
        require(isinstance(group, dict) and set(group) == {
            "process", *METRICS, *expected, "responses_sha256", "samples_ns"
        }, "process shape")
        require(positive(group["process"]) and group["process"] == number, "process order")
        exact({k: group[k] for k in expected}, expected, "campaign counts, balances or hashes")
        require(digest(group["responses_sha256"]), "response hash")
        responses.add(group["responses_sha256"])
        for key in METRICS:
            require(positive(group[key]) and group[key] < 2**63, key)
            samples[key].append(group[key])
        total = group["first_sites_ns"]
        require(group["ready_ns"] < total, "startup order")
        rows = group["samples_ns"]
        require(isinstance(rows, list) and len(rows) == CYCLES - WARMUPS, "incomplete process")
        for cycle, row in enumerate(rows, WARMUPS + 1):
            require(isinstance(row, dict) and list(row) == ["cycle", *MODES], "request order")
            require(positive(row["cycle"]) and row["cycle"] == cycle, "cycle order")
            for key in MODES:
                require(positive(row[key]), key)
                samples[key].append(row[key])
                total += row[key]
        require(total < group["elapsed_ns"], "elapsed time excludes requests")
    require(len(responses) == 1, "different responses")
    return samples, (run["binary_sha256"], responses.pop())


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES)


def histogram(data, key, size):
    values = data.get(key)
    require(isinstance(values, list) and len(values) == size and all(map(positive, values)), key)
    return sum(values)


def counts(data, key, labels=None):
    values = data.get(key)
    require(isinstance(values, dict) and values and all(
        isinstance(k, str) and k and positive(n) for k, n in values.items())
            and (labels is None or set(values) == labels), key)
    return sum(values.values())


def rooms(data):
    n, rounds, draws = (data.get(k) for k in ("rooms", "rounds", "draws"))
    require(positive(n) and positive(rounds) and positive(draws) and n <= rounds <= 100 * n
            and draws <= 18 * rounds and histogram(data, "sizes", 5) == n, "room totals")
    exact(data.get("variants"), 11 * 11 * 2, "mob variants")
    c = data.get("counts")
    labels = {"cleared", "defeated", "partialDefeats", "survivingAtLimit", "secondStarts", "exhausted",
              "defences", "cascades", "cascadeHits", "effectTicks", "playerHits", "mobHits"}
    require(isinstance(c, dict) and set(c) == labels and all(type(v) is int and v >= 0 for v in c.values()),
            "room counts")
    require(c["cleared"] + c["defeated"] == n and 0 < c["secondStarts"] <= c["cleared"]
            and 0 < c["partialDefeats"] <= c["defeated"] and 0 < c["survivingAtLimit"] <= c["defeated"]
            and rounds >= n + 99 * c["survivingAtLimit"], "room outcomes")
    require(0 < c["cascadeHits"] <= c["cascades"] <= rounds and 0 < c["exhausted"] <= rounds
            and 0 < c["defences"] <= rounds and c["effectTicks"] > 0
            and 2 * c["cascadeHits"] <= c["playerHits"] <= 2 * rounds
            and c["mobHits"] <= counts(data, "actions") <= 5 * rounds, "combat totals")


def coffers(data):
    rows = data.get("rows")
    require(positive(rows) and histogram(data, "recipes", 5) == histogram(data, "gear", 5)
            == histogram(data, "eliteKills", 11) == counts(data, "materialRolls") == rows
            and set(data["materialRolls"]) <= {str(i) for i in range(2, 15)}, "chest totals")
    hits = data.get("stackHits")
    require(isinstance(hits, dict) and set(hits) == set(STACKS) and all(
        type(hits[k]) is int and (hits[k] == 0 if 5 <= i < 11 else 0 < hits[k] <= rows)
        for i, k in enumerate(STACKS)), "stack hits")
    branches = data.get("branches")
    require(isinstance(branches, list) and len(branches) == 9, "chest branches")
    total = 0
    for i, branch in enumerate(branches):
        family = i % 3
        size, automatic = ((1, 1), (2, 1), (2, 2))[i // 3]
        require(isinstance(branch, dict) and all(positive(branch.get(k)) for k in ("rows", "unlock", "item"))
                and branch["unlock"] + branch["item"] <= branch["rows"], "chest awards")
        exact([branch.get(k) for k in ("family", "rooms", "automatic", "pairedFallbackItems")],
              [family, size, automatic, 4 if family == 2 else 8], "chest layout or fallback")
        require(branch["item"] >= branch["pairedFallbackItems"], "fallback items")
        total += branch["rows"]
    require(total == rows, "branch totals")
    for key, field in (("unlock", "recipes"), ("item", "gear")):
        for family in range(3):
            awards = sum(b[key] for b in branches[family::3])
            codes = data[field][1:]
            require(awards == (codes[family] if family < 2 else sum(codes[2:])), field)


def comparisons(data):
    require(positive(data.get("games")) and positive(data.get("submissions"))
            and 100 <= data["games"] <= data["submissions"], "campaign count")
    refused = {"STALE_FORM", "NOT_FOUND", "SITE_DECAYED", "INSUFFICIENT_TURNS",
               "STOCK_LIMIT", "WRONG_ZONE", "IS_RECOVERING", "NO_HP"}
    require(counts(data, "accepted") + counts(data, "refused", refused) == data["submissions"],
            "submissions")
    outcomes = {"cleared", "site_cleared", "knockout", "wounded_escape", "clean_escape"}
    layouts = {f"{family}/{size}" for family in range(3) for size in (1, 2)}
    require(counts(data, "outcomes", outcomes) == counts(data, "layouts", layouts)
            == data["accepted"].get("room"), "room outcomes")
    # The round limit overlaps the partial/intact breakdown. Chest flags
    # can also coincide, but recipes and gear are mutually exclusive.
    counts(data, "defeats", {"partial", "intact", "round_limit"})
    defeats = data["defeats"]
    lost = sum(data["outcomes"][k] for k in ("knockout", "wounded_escape", "clean_escape"))
    require(defeats["round_limit"] <= lost == defeats["partial"] + defeats["intact"], "defeat totals")
    awards = {f"{kind}_{i}" for kind in ("gear", "recipe") for i in range(1, 5)}
    counts(data, "rewards", awards | {"elite", "already_known", "skipped_room"})
    rewards = data["rewards"]
    cleared = data["outcomes"]["site_cleared"]
    require(max(rewards.values()) <= cleared and sum(rewards[k] for k in awards) <= cleared, "rewards")


def evidence(name, data):
    require(isinstance(data, dict) and data, name)
    for key, value in data.items():
        if key.endswith("_sha256"):
            require(digest(value), key)
    if name == "site_restart":
        passed = data.get("passed")
        require(isinstance(passed, list) and passed and all(isinstance(s, str) and s for s in passed)
                and len(set(passed)) == len(passed) and positive(data.get("rejected")), "restart cases")
        return
    require(data.get("revision") == REVISION, "oracle revision")
    hashes = ("input_sha256", "output_sha256") if name in PROBES else ("oracle_sha256", "replay_sha256")
    require(all(digest(data.get(key)) for key in hashes), "observation hashes")
    if name == "room_replay":
        rooms(data)
    elif name == "coffer_replay":
        coffers(data)
    else:
        require(name == "site_compare", name)
        comparisons(data)


def observations(build):
    recorded.observations(build, HERE, evidence)


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
