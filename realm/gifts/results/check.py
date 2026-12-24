"""Check legendary claims, equipment bounds, saved campaigns and full-bag timings."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import gifts_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import read, require
from realm.results import recorded, release
from realm.rewards.results.check import EXPECTED as PRIOR_CASES, SOURCES as PRIOR
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("gift_replay",)
GAMES = ("arrival_compare", "gift_restart")
SOURCE_COUNT = 791
RELEASE = "d5b66856b81fe397203a566678b6bc3ee1fca2136b8f50b13b5880e9b94a5aba"
COLLECTION = "b7c3cd7e4864ea837386fcc6494242534abf82e0517316662e2fb250eef611c1"
ADDED = (
    *(f"realm/gifts/{path}" for path in LIBRARY),
    *(f"realm/gifts/probe/{path}" for path in ("BUILD.bazel", "src/main.rt", "proofs/Lib.antt")),
    "realm/app/src/deliveries.rt", "realm/styles/src/award_tests.rt", "realm/outfit/src/award_tests.rt",
    "realm/checks/gift-reference.mjs", "realm/checks/gift-bounds.mjs", "realm/checks/gift-plans.mjs",
    "realm/checks/gift_replay.mjs", "realm/checks/gift_restart.py", "realm/checks/gifts_bench.py",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], "93af20ff27a3a3f8638d6c47f72e45fb1a242e5d", "gift contract")


def choices(*rows):
    return [dict(kind=kind, base=base, bonus=bonus, total=base+bonus) for kind, base, bonus in rows]


# Each stat uses its own best working loadout. The two Vex kinds have no confirmed producer.
MIXED = dict(attack=94, rangedPower=59, magicPower=121, accuracy=51, armor=254, magicDefence=173,
             health=115, dodge=59, luck=79, critChance=93, critDamage=345, inventorySlots=4)
BOUNDS = dict(
    crafted=137, starters=4, gifts=19, repeatedStatCases=668,
    limits=dict(attack=200, rangedPower=200, magicPower=200, accuracy=200, armor=249,
                magicDefence=200, health=128, dodge=200, luck=200, inventorySlots=200),
    mixed=MIXED, exceeds=["armor"],
    examples=dict(
        armor=choices((4, 1, 0), (24, 8, 8), (103, 21, 24), (104, 26, 32), (105, 23, 28),
                      (106, 16, 20), (107, 13, 0), (108, 13, 16), (154, 5, 0)),
        health=choices((24, 6, 8), (28, 4, 4), (36, 12, 16), (155, 8, 0), (3, 2, 0),
                       (158, 12, 0), (134, 16, 20), (9, 3, 4))),
    attributes=160, hpWithGear=1015, hpWithoutGear=900,
    includingUnconfirmedVex=dict(kinds=[137, 138], withVex=dict(MIXED, accuracy=58, magicDefence=185, health=129),
                                 exceeds=["armor", "health"]),
    scope="Per-stat sums of slot maxima, including four duplicate picks on non-gifts. "
          "Crit in percentage points. Working stats only. Vex producers and joint RNG reachability unverified.",
)

EXPECTED = {
    "gift_replay": dict(
        revision=REVISION, compared=True, rows=8546, negativeControls=20,
        verbs=dict(ID=165, GET=158, AT=1580, NEW=6643),
        refused=dict(ID=146, GET=139, AT=1485, NEW=6548),
        claims=dict(families=19, slots=11, capacity=24, after=43,
                    definitions_sha256="c9763123242f059ba04dfde0421647f8db1ad584bf14d8bff86622d0fe37eb5d"),
        bounds=BOUNDS,
        source_sha256="bf0bacf53744d63f2c9f30e00ca71ec24355e0fa616cc33ce78d2a1e74af07b6",
        coverage_sha256="e31dc3941262ad9457cd26366d3b6f9ef413cd1e0f75f4f15eb4aba1ad299688",
        input_sha256="63063977621c17b08c174fa918e6011c3ad23720959c92cd46b54914869225e8",
        output_sha256="ed0642643b9e231f65d436f2e539156f4246fef88ae26c60d2a7c82a14f52272",
        wrong_sha256="5cffe2b051f09b7b20440cf0939a7821ffe230fb1d3a0d1101e49b8295aa86f4",
        supplied="Synthetic family kill counts, player, bag, transactions, stale read, gear and draws. "
                 "Identity, serial guards and inclusive issue times are local projections."),
    "arrival_compare": PRIOR_CASES["arrival_compare"],
    "gift_restart": dict(
        revision=REVISION, http=True, supplied=["hunt", "full"], forecast_posts=16, negative_saves=40,
        families=19, award=54, item="Ratcatcher's Gloves", hits_taken=9, durability_hundredths=19973,
        saves_sha256="2037b25541e739dae7c44494c04fc67caafefb3188398669e60417ece6ff3916"),
}


def coverage_table():
    replay = EXPECTED["gift_replay"]
    claims, bounds = replay["claims"], replay["bounds"]
    restart, arrival = EXPECTED["gift_restart"], EXPECTED["arrival_compare"]
    collection = read("collection", HERE)
    lost = collection["lost"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Award decisions](gift_replay.json) | {replay['rows']:,} comparisons, "
        f"{sum(replay['refused'].values()):,} refusals and {replay['negativeControls']} negative controls |",
        f"| [Original claims](gift_replay.json) | {claims['families']} families across {claims['slots']} slots, "
        f"bag from {claims['capacity']} to {claims['after']} items |",
        f"| [Mixed equipment](gift_replay.json) | {bounds['crafted']} crafted kinds, {bounds['starters']} starters, "
        f"{bounds['gifts']} gifts and {bounds['repeatedStatCases']} repeated-stat cases |",
        f"| [Working maxima](gift_replay.json) | {bounds['mixed']['armor']} armor, "
        f"{bounds['mixed']['health']} health, {bounds['hpWithGear']:,} HP with gear and "
        f"{bounds['hpWithoutGear']} without, excluding unconfirmed Vex kinds |",
        f"| [Saved campaigns](gift_restart.json) | {len(restart['supplied'])} supplied starts, "
        f"{restart['forecast_posts']} projected writes and {restart['negative_saves']} damaged saves |",
        f"| [Every reward in play](collection.json) | {collection['rewards']} rewards claimed, worn and lost "
        f"on the rebuilt game, {lost['backpack']} from the backpack, {lost['stash']} from the stash and "
        f"{lost['repair']} in a repair |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, "
        f"{arrival['restarts']} restarts and {arrival['snapshots']} saved snapshots |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8")
    recorded.check_table(report.splitlines(), coverage_table(), "coverage")
    release.verify((HERE / "release.json").read_bytes(), RELEASE, build, report)
    collection = read("collection", HERE)
    require(sha256((HERE / "collection.json").read_bytes()).hexdigest() == COLLECTION
            and collection["script_sha256"] == sha256((HERE / "collection.py").read_bytes()).hexdigest()
            and collection["binary_sha256"] == read("release", HERE)["binary_sha256"], "collection record")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
