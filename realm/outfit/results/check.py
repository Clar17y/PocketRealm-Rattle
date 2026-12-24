"""Check offline equipment evidence and print both HTTP timing distributions."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import outfit_bench
from realm.results import recorded
from realm.field.results.check import read, require
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"activate": "First wear", "swap": "Swap", "equipment": "Equipment", "remove": "Remove"}
METRICS = {"ready_ns": "Ready", "first_equipment_ns": "First equipment response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("outfit_replay", "upkeep_replay", "loadout_replay", "company_replay", "lucky_replay")
GAMES = ("outfit_compare", "outfit_restart")
SOURCE_COUNT = 525
SOURCES = (
    "realm/outfit/CONTRACT.md", "realm/assets.py", "realm/style.css",
    "inventory/pinned.mjs", "measure/combat.mjs", "prefixes/game.mjs", "threat/game.mjs",
    *(f"{name}/src/lib.rt" for name in ("damage", "escape", "events", "inventory", "prefixes", "progression",
                                       "regen", "resources", "rolls", "support", "templates")),
    *(f"realm/{name}/src/data.rt" for name in ("wardrobe", "roster", "relics", "vault")),
    *(f"realm/{name}/src/lib.rt" for name in ("outfit", "upkeep", "wardrobe", "harvest", "attributes",
                                             "fortune", "arena", "frontier", "wilds", "dens", "rooms", "sitegate",
                                             "vault", "roster", "relics", "kit", "pack", "rest", "save", "trail",
                                             "field", "land", "coffer", "finds", "spoils", "workshop", "atlas",
                                             "gate", "http", "places", "training")),
    *(f"realm/{name}/probe/src/main.rt" for name in ("outfit", "upkeep", "duels", "formation", "harvest")),
    *(f"realm/app/src/{name}.rt" for name in ("api", "art", "attire", "cargo", "gear", "goods", "hunt",
                                             "journal_store", "journey", "main", "page", "profile", "rack",
                                             "ruins", "site", "state", "world", "world_store")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "outfit-world", "working-gear", "wardrobe", "roster",
                                             "relics", "vault", "vault-world")),
    *(f"realm/checks/{name}-reference.mjs" for name in ("outfit", "upkeep", "harvest", "frontier", "arena",
                                                       "relics", "kit", "vault", "advance")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "outfit_bench", "bench", "compare", "build_inputs",
                                            "build_compare", "build_restart", "lifecycle", "upgrade", "gear_compare",
                                            "gear_restart", "pack_restart", "world_compare", "world_restart",
                                            "vault_bench", "vault_world")),
    *(f"realm/checks/{name}_{role}.py" for name in ("field", "work", "hunt", "journey", "site")
      for role in ("bench", "compare")),
    *(f"realm/checks/{name}_restart.py" for name in ("hunt", "journey", "site")),
)


def validate(run):
    return recorded.validate(run, outfit_bench, MODES, METRICS, "first_equipment_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# Pin full transcript identities and coverage independently of the build manifest.
GATES = [131, 12, 9, 10]
RESULTS = dict(OK=810, NOT_FOUND=324, INVALID_SLOT=1944, INVALID_STACK=324, INSUFFICIENT_LEVEL=240)
PIECES = [10, 6380, 8, 6, 6, 6, 6, 6, 6, 6, 6, 6, 310]
UPKEEP = dict(terms=162, repair=11517, wear=13195, price=11371)
LUCK = [0, 1, 2, 3, 5, 7, 10]
ACCEPTED = {"deposit": 2, "discard": 1, "equip": 58, "repair": 3, "sell-gear": 2,
            "unequip": 17, "withdraw": 1, "world-room": 1}
REFUSED = dict(INSUFFICIENT_LEVEL=34, INVALID_FORM=2, INVALID_SLOT=2, ITEM_EQUIPPED=2,
               ITEM_IN_STASH=1, NOT_FOUND=13, NOT_SELLABLE=2, STALE_FORM=3)
EXPECTED = {
    "outfit_replay": dict(
        revision=REVISION, ok=True, compared=True, rows=sum(RESULTS.values())+sum(PIECES),
        templates=sum(GATES), slots=12, gates=GATES, eligibility=sum(RESULTS.values()), results=RESULTS,
        projections=sum(PIECES), by_piece_count=PIECES, rarities=5, champions=[0, 1], fractional=1952, brokenBelts=128,
        input_sha256="9cb750129db67f9ef9d1cf362d90862748dd88c1174e556b3769cb31626d25f0",
        output_sha256="00eae8009428592d6a0d6720c744bcdf12052f4a62e0fadb373ffcb8d6ec87b3"),
    "upkeep_replay": dict(
        revision=REVISION, compared=True, smoke=False, templates=sum(GATES), packs=5, zeroPrices=51,
        rows=sum(UPKEEP.values()), counts=UPKEEP,
        outcomes=dict(skipped=162, refilled=10485, destroyed=870, unpaid=157,
                      warnings=4351, breaks=2324, unsellable=1785),
        input_sha256="f35f8974e86fea1cdc14e3ee24f4dbeaf8248cc422e0383817652930ff00d809",
        output_sha256="ee57da4a16581aab92c4e0dfd6cb6bd87fb609003e162d69815973203e52af46"),
    "loadout_replay": dict(
        revision=REVISION, compared=True, smoke=False, rows=1041, kinds=28, masks=6,
        counts=dict(hunts=347, trash=321, elite=373, victories=910, defeats=102, draws=29, rounds=15893,
                    rngDraws=86666, physical=4401, magic=857, criticals=244, defends=25),
        input_sha256="b12257a23d40caa58ad4a40cf4e95cdee3dcbb9959dfd59a7142e5eac8de300a",
        output_sha256="1f3fbac8b89001579b4ceff0ea8ebe600830ae06ab9ba6bc2c01ae0abc4bf598"),
    "company_replay": dict(
        revision=REVISION, compared=True, smoke=False, rows=357, kinds=28, masks=6,
        counts=dict(clears=81, lethalClears=1, partialLosses=139, limit=3, rounds=3891, rngDraws=20210,
                    defended=598, criticals=89, cascadeHits=512, dodged=2818, venomTicks=639, wither=129, magic=433),
        input_sha256="5ef0d529082fde90a95c8dd3af7659318f842a3b7afb75e7a6912e259ad30191",
        output_sha256="014d64cea0472d8327b3b65f6fef09c7efec5c7b66b9ad082969351f701b61fb"),
    "lucky_replay": dict(
        revision=REVISION, compared=True, nodes=25, luckValues=LUCK, rows=1400, checks=600, changed=300,
        input_sha256="b86038748ebab51497cebe1fe68aeb2d8dbf4c01b6339ae5df0fc1db83479766",
        output_sha256="f3c65e376d6c4fabf588b59bb7aac676450b161c1f7caf14b5b05aa66406ac68"),
    "outfit_compare": dict(
        revision=REVISION, replayed=True, games=23, restarts=13, below=24, eligible=24, locked=8,
        accepted=ACCEPTED, refused=REFUSED, submissions=sum(ACCEPTED.values())+sum(REFUSED.values()),
        input_sha256="60563292deceb8d3318b1ddf4920927428378452d8643ada702bc429e864aeaa",
        output_sha256="1ceb8d40d3801989ee0e0d2965407a124607d75dc4b002c1d31326be2bdbc08c"),
    "outfit_restart": dict(
        passed=["duplicate", "lost_reply", "full_pack", "stash_swap", "sale", "last_serial", "repair",
                "destruction", "earned_chest", "clipped_hp", "mixed_logs", "breakage", "zero_hp"], rejected=31),
}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    require(data.keys() == expected.keys(), f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")


def coverage(data):
    """Numeric columns in the prose table in REPORT.md, in reading order."""
    gear, upkeep, hunts, rooms, gems = (data[name] for name in PROBES)
    game, restart = (data[name] for name in GAMES)
    repairs = upkeep["outcomes"]
    fight = rooms["counts"]
    return {
        "outfit_replay": [gear["eligibility"], gear["projections"], gear["fractional"], gear["brokenBelts"]],
        "upkeep_replay": [upkeep["rows"], upkeep["templates"], repairs["destroyed"], repairs["unpaid"], repairs["breaks"]],
        "loadout_replay": [hunts["rows"], hunts["counts"]["rounds"], hunts["counts"]["criticals"]],
        "company_replay": [rooms["rows"], fight["rounds"], fight["partialLosses"], fight["venomTicks"], fight["lethalClears"]],
        "lucky_replay": [gems["rows"], len(gems["luckValues"])],
        "outfit_compare": [game["submissions"], game["games"], game["restarts"], game["eligible"], game["locked"]],
        "outfit_restart": [len(restart["passed"]), restart["rejected"]],
    }


def check_counts(report):
    for name, expected in coverage(EXPECTED).items():
        rows = [row for row in report.splitlines() if row.startswith("| [") and f"]({name}.json) |" in row]
        require(len(rows) == 1, f"missing or duplicate {name} row")
        numbers = re.findall(r"\b[0-9]+(?:,[0-9]{3})*\b", rows[0].split("|")[2])
        require(numbers == [f"{value:,}" for value in expected], f"stale {name} coverage")


def observations(build):
    recorded.observations(build, HERE, evidence)
    check_counts((HERE / "REPORT.md").read_text(encoding="utf-8"))


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
