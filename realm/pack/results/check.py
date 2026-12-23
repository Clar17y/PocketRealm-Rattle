"""Validate offline backpack evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
import pack_bench
from realm.results import recorded
from realm.field.results.check import digest, positive, read, require
from realm.rooms.results.check import REVISION, counts
from realm.wilds.results.check import exact

MODES = {"deposit": "Split stack", "withdraw-batch": "Withdraw batch", "claim": "Claim loot",
         "discard": "Discard mace", "read": "Storage"}
METRICS = {"ready_ns": "Ready", "first_storage_ns": "First storage response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("pack_replay",)
GAMES = ("pack_compare", "pack_restart")
SOURCE_COUNT = 347
SOURCES = ("realm/pack/CONTRACT.md", "realm/pack/src/lib.rt", "realm/pack/probe/src/main.rt",
           "inventory/src/lib.rt", "inventory/pinned.mjs",
           *(f"realm/{name}/src/lib.rt" for name in ("coffer", "finds", "spoils")),
           *(f"realm/app/src/{name}.rt" for name in ("api", "cargo", "gear", "hunt", "journey", "site",
                                                    "state", "journal_store", "page", "main")),
           *(f"realm/checks/{name}.py" for name in (*GAMES, "pack_bench", "gear_compare", "gear_restart",
                                                    "site_bench", "journey_bench")),
           *(f"realm/checks/{name}.mjs" for name in (*PROBES, "pack-reference", "pack-rewards", "hunt-reference",
                                                     "finds-reference", "coffer-reference", "wild-reference",
                                                     "room-reference", "trail-reference")))


def validate(run):
    return recorded.validate(run, pack_bench, MODES, METRICS, "first_storage_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES)


def replay(data):
    # Fixed grids from pack_replay.requests(), including u32 and u64 boundaries.
    grid = dict(admission=1022, consume=1104, transfer=612, active=55, selection=2288, grant=70)
    exact(data.get("counts"), grid, "probe grids")
    exact(data.get("rows"), sum(grid.values()), "probe rows")
    exact(data.get("admissions"), [720, 80, 76, 146], "admission decisions")
    exact([data.get(k) for k in ("consumeErrors", "transferErrors", "claims", "selected")],
          [422, 531, 1456, 2084], "probe outcomes")
    exact(data.get("scenarios"), {
        "transfers": dict(deposited=2, consumed=[6, 3], left=[0, 1], brokenReturned=True),
        "batch": dict(used=32, limits=[32, 24], merged=9),
        "work": {"craftRemoved": ["old", "new"], "gem": 1, "used": 25, "yield": 2, "rawXp": 5},
        "pending": dict(aggregated=[5, 1, 1, 1], picked=["ore", "gear"], remaining=8, expiredAtMs=600000),
        "caches": dict(granted=4, overflow=[["resin", 4], ["gear", 1], ["gear", 1]]),
    }, "pack scenarios")
    exact(data.get("modeled"), [
        "synthetic rows and rollback", "Redis EX and GETDEL", "typed inputs without Zod or HTTP",
        "neutral ancillary services", "cache path for normal loot", "unknown action", "local stack bounds",
        "before creation",
    ], "modeled boundaries")
    require(data.get("input_sha256") == "2bf8fab22a5059b4cab50b6b660925471a6dfe5114ae46e131e99fc2e442bc74",
            "probe transcript")


def comparisons(data):
    fields = {"games", "submissions", "sessions", "gear", "materials", "claimed", "discarded", "fallback"}
    require(set(data) == fields | {"actions", "revision", "input_sha256", "output_sha256"}
            and all(positive(data[k]) for k in fields), "campaign counters")
    games = counts(data, "actions", {"hunt", "journey", "room"})
    require(games == data["games"] and data["actions"]["hunt"] == 11*12
            and data["actions"]["room"] >= 3*15, "campaign totals")
    # An overflowing game frees one slot, claims the last session and
    # retries twice. Each earlier session still holds at least one entry.
    claimed = data["claimed"]
    require(claimed <= games and data["submissions"] == games + 4*claimed, "claim submissions")
    require(claimed < data["sessions"] and
            data["sessions"] + data["discarded"] <= data["gear"] + data["materials"], "overflow totals")


def evidence(name, data):
    require(isinstance(data, dict) and name in (*PROBES, *GAMES), name)
    if name == "pack_restart":
        exact(data, dict(passed=["legacy", "fifo", "batch", "champion", "wilderness", "identity",
                                 "selection", "expiry", "claim_once", "rollback", "forms", "boundaries", "invalid"],
                         rejected=36), "restart cases")
        return
    require(data.get("revision") == REVISION, "oracle revision")
    require(digest(data.get("input_sha256")) and digest(data.get("output_sha256")), "observation hashes")
    if name == "pack_replay":
        require(set(data) == {"revision", "rows", "counts", "admissions", "consumeErrors", "transferErrors",
                              "claims", "selected", "scenarios", "modeled", "input_sha256", "output_sha256"},
                "probe fields")
        replay(data)
    else:
        comparisons(data)


def observations(build):
    recorded.observations(build, HERE, evidence)


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
