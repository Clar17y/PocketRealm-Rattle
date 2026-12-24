"""Check individual equipment rolls, campaign history and HTTP timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import smith_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.artisan.results.check import EXPECTED as WORKSHOP, SOURCES as WORKSHOP_SOURCES
from realm.field.results.check import require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("smith_replay",)
GAMES = ("arrival_compare", "smith_restart")
SOURCE_COUNT = 657
ADDED = (
    *(f"{area}/{path}" for area in ("craft", "bonuses") for path in LIBRARY),
    *(f"realm/smith/{path}" for path in (*LIBRARY, "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/checks/{name}.mjs" for name in ("smith_replay", "smith-reference", "smith-campaigns")),
    "realm/checks/smith_restart.py", "realm/checks/smith_bench.py", "realm/results/recorded.py",
)
SOURCES = (*WORKSHOP_SOURCES, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


CAMPAIGNS = ["miner", "weapon", "luck", "capacity", "learned", "expired", "champion", "serial"]
EXPECTED = {
    "smith_replay": dict(
        revision=REVISION, referenceOnly=False, rows=12074, recipes=137, boss=4, hybrid=1,
        slots=dict(main_hand=27, head=16, chest=17, legs=12, boots=11, gloves=12, belt=10, ring=9,
                   neck=7, charm=9, off_hand=2, backpack=5),
        counts=dict(common=1860, uncommon=2784, rare=4004, epic=3426),
        discarded=10214, repeats=2616, repeatedFractions=340, nonRounded=40, fractionalAmounts=14,
        maxPoints=12, championChanges=822, adjacent=959, boundaries=1105, belowInteger=26,
        recipes_sha256="ce1f5b56052eb3e7492aad9d74d3171fe39e0f0b77d216e0e7c496a4627e5e96",
        observations_sha256="372df682454cb6e6f242e3763bdfd1b512d5bc0f44cea85d4441a7cad624b55d",
        input_sha256="ac5d30fe13d6d7a98937b1241d6d4085538f00f3b80cc757d33529d4c27f27af",
        output_sha256="0a63d8dc340bfff9f630ee19b49458354c3b2f1c0ecc754b4436feff6e487bb5",
        modeled="Synthetic admitted orders, levels, luck and entitlement. No transaction."),
    "arrival_compare": dict(WORKSHOP["arrival_compare"],
        replay_sha256="c8ff4f6b7b8a08fc2ebe66f800e59d5e4b2491e0106ceb495ab8185062ab311c"),
    "smith_restart": dict(
        revision=REVISION, referenceOnly=False, projections=49, limitBytes=65536,
        campaigns=CAMPAIGNS, passed=[*CAMPAIGNS, "race", "lost_reply", "barriers", "malformed"],
        planned=dict(actions=31, barriers=9, lostReply=1, malformed=27, orders=12, pieces=25, race=1),
        playerReachable=["miner"],
        reference_sha256="4a7286ad6d9f9231d7aac782ec971b65e79341eebd2676fa6605da47e99f5b5a",
        saves_sha256="358d3a3693bd3d7019c78c986387c2acf6e269eb27e7bc4998391fcc06ba6bc4",
        limits="Selected recipes and fixed clocks. No browser, live game or disk fault injection.",
        synthetic="Root campaigns use supplied stock, progress, seeds or prior reports."),
}


def coverage_table():
    rolls, games = EXPECTED["smith_replay"], EXPECTED["smith_restart"]
    counts, plans = rolls["counts"], games["planned"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original equipment rolls](smith_replay.json) | {rolls['rows']:,} items across "
        f"{rolls['recipes']} recipes and {len(rolls['slots'])} positions |",
        f"| [Rarity](smith_replay.json) | {counts['common']:,} common, {counts['uncommon']:,} uncommon, "
        f"{counts['rare']:,} rare and {counts['epic']:,} epic |",
        f"| [Bonus and durability](smith_replay.json) | {rolls['adjacent']} consecutive item pairs, "
        f"{rolls['boundaries']:,} level boundaries, {rolls['belowInteger']} lower durability floors |",
        f"| [Campaigns](smith_restart.json) | {len(games['campaigns'])} routes, {plans['orders']} orders, "
        f"{plans['pieces']} pieces, {games['projections']} projected saves and {plans['malformed']} invalid cases |",
        f"| [Character creation](arrival_compare.json) | {EXPECTED['arrival_compare']['snapshots']} saved snapshots |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
    recorded.check_table(report, coverage_table(), "coverage")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
