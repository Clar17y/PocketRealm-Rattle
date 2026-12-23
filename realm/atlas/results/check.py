"""Validate offline world evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
import world_bench
from realm.results import recorded
from realm.field.results.check import read, require
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"outward": "Paid departure", "travel-log": "Travel log", "return": "Free return", "map": "Map"}
METRICS = {"ready_ns": "Ready", "first_map_ns": "First map response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("atlas_replay", "land_replay", "frontier_replay", "harvest_replay", "places_replay", "relics_replay")
GAMES = ("world_compare", "world_restart")
SOURCE_COUNT = 428
MODULES = tuple(name.removesuffix("_replay") for name in PROBES)
SOURCES = (
    "realm/atlas/CONTRACT.md", "realm/assets.py", "realm/style.css",
    "inventory/pinned.mjs", "measure/combat.mjs", "prefixes/game.mjs", "threat/game.mjs",
    "realm/roster/src/data.rt", "realm/relics/src/data.rt",
    *(f"realm/{name}/src/lib.rt" for name in (*MODULES, "roster", "pack", "kit")),
    *(f"realm/{name}/probe/src/main.rt" for name in MODULES),
    *(f"realm/app/src/{name}.rt" for name in ("api", "art", "cargo", "gear", "goods", "hunt", "journal_store",
                                             "journey", "main", "page", "site", "state", "world", "world_store")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "world_bench", "pack_restart", "gear_compare", "gear_restart",
                                            "hunt_restart", "journey_restart", "site_restart", "bench", "compare",
                                            "lifecycle", "upgrade", "build_inputs")),
    *(f"realm/checks/{name}_{role}.py" for name in ("hunt", "journey", "site", "work", "field")
      for role in ("bench", "compare")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "roster", "relics")),
    *(f"realm/checks/{name}-reference.mjs" for name in (*MODULES[1:], "world", "kit")),
)


def validate(run):
    return recorded.validate(run, world_bench, MODES, METRICS, "first_map_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# Fixed cohorts shared by the pinned seed, service projections and native probes.
ZONES, WILD, REMOTE = 11, 9, 8
MOBS, NODES, ITEMS, FAMILIES, PREFIXES = 107, 25, 88, 19, 11
GEMS, GEAR = 15, 36
EDGES = 2 * 10
TOWN_EDGES = 4
PAID_EDGES = EDGES - 4  # Four wilderness leaves can only return to their previous zone.


def grid(*sizes):
    return dict(rows=sum(sizes), counts={str(i): n for i, n in enumerate(sizes, 1)})


# atlas_replay tries every pair, then four extra requests per edge except
# the exact 600-turn fare, six interruptions per wilderness edge and seven
# discovery cases. It emits the same transcript fields in both modes.
TRIPS = ZONES**2 + 4*EDGES - 1 + 6*(EDGES - TOWN_EDGES) + 7
ATLAS = dict(
    **grid(ZONES, (ZONES+2)**2, TRIPS, 768, 2**ZONES+1), reachableMasks=33,
    input_sha256="e9df0d321dbf9b6155d6e55ce5671d75481c3dada72686d4e1969f07435bbeaa",
    output_sha256="c5ab8bbb9dde0a83a0926296739d544f9cf9d3164989b28e610e00b7ea000b56")

LAND = dict(
    **grid(2956, 4669, 9991, 5977, 122, 2836), compared=True, zones=WILD,
    tapeTurns=1728600, tapeDraws=9441974, simultaneous=140, oneShotOrders=3, travelTurns=28224,
    emptyTrips=16, resources=NODES, mobs=[MOBS, MOBS], prefixRolePairs=[2*PREFIXES, 2*PREFIXES],
    input_sha256="bc4e6535d9d76bead9072aa4ef3c4cb1b18456d87d098d830899878f047bd201",
    output_sha256="9bfa914ffd04137cf32bc42c378752e3eac62d4e6f69fd7fe6a0a63f22d951e7")

# Each template has a hunt and both ambush roles per prefix, plus an
# elite ambush per equipment mask. Include the focused and recovery rows.
FIGHTS = dict(
    hunts=MOBS*PREFIXES + 4, ambushes=MOBS*(2*PREFIXES + 16) + 72,
    bossFixtures=100, elites=MOBS*(PREFIXES + 16) + 39, rounds=73723, draws=3,
    defeats=1989, victories=3327, rngDraws=464608, playerHits=37591, mobHits=56008,
    playerFirst=2754, mobFirst=2565, defends=413, criticals=5583, physicalHits=46461,
    magicHits=9547, spells=16674, channels=5249, heals=350, hpRestored=2804, buffs=2144,
    debuffs=2286, poisonHits=1042, drainHits=357, fractionalEnds=4121, invalid=18)
FRONTIER = dict(
    focusedOnly=False, compared=True, rows=FIGHTS["hunts"] + FIGHTS["ambushes"] + FIGHTS["invalid"],
    templates=MOBS, zones=WILD, tiers=4, masks=16, counts=FIGHTS,
    effects=["combatantA.accuracy", "combatantA.attack", "combatantA.defence", "combatantA.evasion",
             "combatantB.attack", "combatantB.defence", "combatantB.evasion"],
    input_sha256="c6e3e0baa2fd01e922975137812d4f90ead2b87e78a933932df0c1dc0588478b",
    output_sha256="48c43003e2f6879b4f72a046143ec3e64ce206c9e6175eb5a6d78429e099b1cc")

HARVEST = dict(
    **grid(627, 19136, 58321, ITEMS+2), compared=True, nodes=NODES, transitions=2*NODES,
    opponents=MOBS, bosses=2, dropRows=318, singletonHits=14607, items=ITEMS,
    input_sha256="bc6a3477e7bd87f819c74109163b41743be87785bc3384347d7f31497b08e55f",
    output_sha256="708fc016b9a4c52440d3f10be2898ac47dbaa55915d455d88607b8d2ca01f5eb")

# Each event seed runs occupied and free. Bad zone, tier and query rows
# are separate from successful discoveries and event pairs.
SITES, EVENTS = 28140, WILD*305*2
PLACES = dict(
    smoke=False, compared=True, rows=SITES + EVENTS + 4*3 + 3 + 1, sites=SITES, slots=214688,
    eventRows=EVENTS, draws=1002998, families=FAMILIES, mobs=MOBS, layouts=214, bosses=["2/14", "4/26", "6/14"],
    input_sha256="3e8d5b7691ee159747dab15ddf3c4fa66a0a20239958bcaf54aad0fe245c2b04",
    output_sha256="6ccf811cca365d1095419e2480d0ee1246ee815d1cd49770946da9fa3d7b4fba")

# Three sites and two champion states per zone. Six of the 418 cache
# seeds get four extra bag layouts. Each family has an end-of-list query.
PICKS, CACHES = WILD*9, WILD*3*2*(418*2 + 6*4)
RELICS = dict(
    smoke=False, compared=True, rows=PICKS + CACHES + GEMS + 2*GEAR + FAMILIES, zones=WILD,
    picks=PICKS, caches=CACHES, emptyHits=266, merges=324, gearOverflow=3713, fallbacks=19247,
    gems=GEMS, gear=GEAR, fallbackGear=GEAR, rarities=5,
    input_sha256="465f0605102fad8210cbe483691a20d1b07163387ca0023a57da922a08d442f7",
    output_sha256="ac30f6bae98bf283fc52e42d5bcd3d0b052d794865f42d6804ecc9163d212e80")

# world-reference runs one paid level from towns and three elsewhere,
# plus five legacy departures and two paid legs through Thornwall.
PAID_GAMES = TOWN_EDGES + 3*(PAID_EDGES - TOWN_EDGES)
# Each remote zone gets a harvest and four exploration seeds. Add the
# foreign node, three points per exit threshold and four aborted completions.
EXPLORATIONS = REMOTE*5 + 1 + 5*3 + 4
COMPARE = dict(
    replayed=True, games=EDGES + PAID_EDGES + PAID_GAMES + 5 + 2 + REMOTE*2 + EXPLORATIONS,
    submissions=264, free_edges=EDGES, paid_edges=PAID_EDGES,
    routes=dict(free=73, paid=PAID_GAMES+7, multiple_ambushes=13, abort_with_rewards=5),
    accepted=dict(explore=EXPLORATIONS, fight=REMOTE*2, gather=REMOTE*2+1, travel=120),
    refused=dict(ALREADY_IN_ZONE=1, INSUFFICIENT_TURNS=PAID_EDGES, INVALID_MOB=1, INVALID_TIER=1,
                 INVALID_ZONE=1, IS_RECOVERING=22, NO_CONNECTION=1, STALE_FORM=5, WRONG_ZONE=2,
                 ZONE_NOT_DISCOVERED=1),
    locations={str(i): n for i, n in enumerate([29, 19, 35, 22, 12, 12, 20, 28, 16, 11, 9])},
    events=dict(cache=25, combat=131, exit=14, local=8, resource=17, site=18),
    travel=dict(clean_escape=1, knockout=24, victory=65, wounded_escape=5),
    explore=dict(clean_escape=1, knockout=10, victory=24, wounded_escape=1),
    refunds=dict(explore=12, travel=26), hits=dict(combatDraws=5525, mob=644, player=392),
    input_sha256="bca76f531a0d9766d69e372c86c2891ccfffacbe6bae9d07a6c1db809cbc1493",
    output_sha256="512607b3befa4024618c293c6cf1a6ac2f48a724fb24eb75de8fb32283f6f1c9")

RESTART = dict(
    passed=["migration", "first_exit", "thornwall", "returning", "inventory", "simultaneous"],
    images=295, rejected=6+26+6+7,
    sweep=dict(total=REMOTE*4*14, aborted=259, knockouts=237, new_goods=223, pending=222, largest=3951,
               saves_sha256="b1464c9a950df3364d744e35f057adbb7b2d0a02736ec7ff45727d1eda4f470b"))

EXPECTED = {"atlas_replay": ATLAS, "land_replay": LAND, "frontier_replay": FRONTIER,
            "harvest_replay": HARVEST, "places_replay": PLACES, "relics_replay": RELICS,
            "world_compare": COMPARE, "world_restart": RESTART}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    if name != "world_restart":
        expected = dict(expected, revision=REVISION)
    require(data.keys() == expected.keys(), f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")

    if name == "frontier_replay":
        c = data["counts"]
        n = data["rows"] - c["invalid"]
        require(n == c["victories"] + c["defeats"] + c["draws"] == c["playerFirst"] + c["mobFirst"]
                and c["mobHits"] == c["physicalHits"] + c["magicHits"], "combat totals")
        require(n + 99*c["draws"] <= c["rounds"] <= 100*n
                and c["rngDraws"] <= 2*n + 8*c["rounds"], "combat caps")
    elif name == "world_compare":
        accepted, routes = data["accepted"], data["routes"]
        require(sum(accepted.values()) == sum(data["locations"].values())
                == data["submissions"] - sum(data["refused"].values()), "submission totals")
        require(accepted["travel"] == routes["free"] + routes["paid"]
                and data["events"]["combat"] == sum(data["travel"].values()) + sum(data["explore"].values()),
                "route and encounter totals")
        # An abort on the final turn has no refund.
        for action in ("travel", "explore"):
            outcomes = data[action]
            require(data["refunds"][action] <= sum(outcomes.values()) - outcomes["victory"], "refunds")


def observations(build):
    recorded.observations(build, HERE, evidence)


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
