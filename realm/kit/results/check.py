"""Validate offline equipment evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
from gear_bench import CYCLES, GROUPS, WARMUPS, schedule
from realm.results import recorded
from realm.field.results.check import digest, positive, read, require
from realm.rooms.results.check import REVISION, counts
from realm.wilds.results.check import exact

MODES = {"equip": "Swap belt", "repair": "Repair mace", "sell-gear": "Sell mace", "read": "Equipment"}
METRICS = {"ready_ns": "Ready", "first_equipment_ns": "First equipment response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("kit_replay", "armed_replay")
GAMES = ("gear_compare", "gear_restart")
SOURCE_COUNT = 332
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
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES)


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
    recorded.observations(build, HERE, evidence)


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
