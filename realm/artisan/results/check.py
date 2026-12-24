"""Check workshop charges, stack histories, consumable use and local timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import artisan_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.tactics.results.check import EXPECTED as HUNTS, SOURCES as HUNT_SOURCES
from realm.wilds.results.check import exact

PROBES = ("produce_replay", "phials_replay")
GAMES = ("arrival_compare", "artisan_restart")
SOURCE_COUNT = 631
ADDED = (
    *(f"realm/artisan/{path}" for path in (*LIBRARY, "src/data.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "artisan", "produce-reference", "phials-reference", "production-seeds")),
    "realm/app/src/production.rt", "realm/app/src/production_page.rt",
    "realm/checks/artisan_restart.py", "realm/checks/artisan_bench.py",
)
SOURCES = (*HUNT_SOURCES, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


EXPECTED = {
    "produce_replay": dict(
        revision=REVISION, referenceOnly=False, rows=1237, stackableRecipesPaid=59, equipmentPreflights=137,
        sources=dict(service=1204, saveLimit=2, schemaStub=3, seed=11, localState=6, wire=11),
        outcomes=dict(OK=191, INSUFFICIENT_LEVEL=196, BACKPACK_FULL=321, INSUFFICIENT_ITEMS=312,
                      INSUFFICIENT_TURNS=61, FORGE_LEVEL_TOO_LOW=39, RECIPE_NOT_UNLOCKED=68, STOCK_LIMIT=2,
                      INVALID_QUANTITY=3, IS_RECOVERING=2, OVER_ENCUMBERED=2, NO_CRAFTING_FACILITY=10,
                      NOT_FOUND=2, STATION=11, INVALID_STATE=6, INVALID_REQUEST=11),
        input_sha256="3730ce040624084b12ff487b7e3ac4a0fdbe3988dd152ed1f4289590fc7f6970",
        output_sha256="575b22588fcfa8f16b2f1ff61fb40c2fcee2e8da94afdc3a68c294abaee2e8ca",
        modeled=["synthetic levels, inventories and bank", "quantity schema without Zod or HTTP",
                 "no external effects, real locks or gear rolls", "local stack bounds and malformed requests"]),
    "phials_replay": dict(
        revision=REVISION, compared=True, rows=23, outcomes=dict(victory=12, defeat=4, draw=7),
        consumed=[1, 2, 1, 1, 0, 0, 1, 1, 1, 5, 4, 2, 2, 4],
        input_sha256="5451b574946b064f54caa6ce4727b1a876233c8b4a408a4d1008971a1c2e03c6",
        trace_sha256="264f57c66867e474e587f7e1b436241c881b9b011e98785e3a0a8d9fb932fb7b"),
    "arrival_compare": dict(HUNTS["arrival_compare"],
        replay_sha256="db9aa8ed7fbc848000a031ac1fd73c89e7183c0045b433fb0511d8a681a8b6d1"),
    "artisan_restart": dict(
        revision=REVISION, referenceOnly=False, recipes=196, projections=65, malformed=30,
        passed=["first_day", "mouse_drops", "named", "windows", "catalogue", "boundaries", "stations",
                "fifo", "potions", "PR17", "race", "lost_reply", "pending", "malformed"],
        saves_sha256="c9b117a6f8268c4727aa4e2fc44095fd9660ec3b55890841a16a94b099a1d42a",
        seed_sha256="a67b5f4c6d553f906d4830472129812f2aafbd08f54c017dcead27204a6f4806"),
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def coverage_table():
    orders, bottles = (EXPECTED[name] for name in PROBES)
    start, game = (EXPECTED[name] for name in GAMES)
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Production](produce_replay.json) | {orders['rows']:,} rows, {orders['sources']['service']:,} "
        f"original service calls, {orders['outcomes']['OK']} successful orders |",
        f"| [Catalogue](produce_replay.json) | {game['recipes']} recipes, {orders['stackableRecipesPaid']} "
        f"stackable outputs made, {orders['equipmentPreflights']} equipment capacity refusals |",
        f"| [Carried potions](phials_replay.json) | {bottles['rows']} original fights, "
        f"{sum(bottles['consumed'][9:])} potions consumed from the five new types |",
        f"| [Campaigns](artisan_restart.json) | {len(game['passed'])} groups, {game['projections']} "
        f"projected saves, {game['malformed']} malformed or invalid clock cases |",
        f"| [First day](arrival_compare.json) | {start['games']} characters, {start['restarts']} restarts "
        f"and {start['snapshots']} snapshots |",
    ]


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
    lines = coverage_table()
    require(report.count(lines[0]) == 1, "missing or duplicate coverage table")
    start = report.index(lines[0])
    require(report[start:start + len(lines)] == lines, "stale coverage")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
