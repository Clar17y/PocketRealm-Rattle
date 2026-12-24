"""Check earned point decisions, saved campaigns and spending timings."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import rewards_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.badges.results.check import EXPECTED as PRIOR_CASES, SOURCES as PRIOR
from realm.field.results.check import read, require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("reward_replay",)
GAMES = ("arrival_compare", "reward_restart")
SOURCE_COUNT = 773
OUTINGS = "74b742506286cc771890b7e3c05878c762b513ac177050604ab6f62836854941"
ADDED = (
    *(f"realm/rewards/{path}" for path in LIBRARY),
    *(f"realm/rewards/probe/{path}" for path in ("BUILD.bazel", "src/main.rt", "proofs/Lib.antt")),
    "realm/app/src/attribute_awards.rt",
    "realm/checks/reward-reference.mjs", "realm/checks/reward-plans.mjs", "realm/checks/reward_replay.mjs",
    "realm/checks/reward_restart.py", "realm/checks/rewards_bench.py",
)
SOURCES = (
    *PRIOR, *ADDED,
    *(f"resources/{path}" for path in LIBRARY),
    "realm/checks/fortune-reference.mjs", "scripts/benchmark-realm.sh", "scripts/build-realm.sh",
    "scripts/verify-realm.sh",
)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


EXPECTED = {
    "reward_replay": dict(
        revision=REVISION, compared=True, rows=8700, negativeControls=41,
        verbs=dict(BASIS=503, ALLOC=333, LIFE=1258, LUCK=1614, HERO=4992),
        errors=dict(NOT_UNLOCKED=155, NO_POINTS=123, ALREADY_CLAIMED=155, NOT_FOUND=6,
                    INSUFFICIENT_ATTRIBUTE_POINTS=105, INVALID_STATE=87, INVALID_POINTS=49, INVALID_ATTRIBUTE=4),
        local=dict(BASIS=123, ALLOC=92, LUCK=4),
        pointDefinitions=32, earned=56, limit=160, boundaryPairs=644, profiles=52,
        badge_sha256=PRIOR_CASES["badge_replay"]["source_sha256"],
        stats_sha256="af6b20279f8afc2bfee403e61cb12f99abb8c51bfa45ab2a141359899f229f1d",
        input_sha256="4a24fd896b3509282d2d4f85152b576337df7b3d73850a5c93fb14477eef4445",
        output_sha256="fd1c053dc8ed3a158ad44ad1b31f4132b1c16b3a7f06f4ab8307210c4ef53210",
        wrong_sha256="419d8084faf8f66b7cbfcd86cfe071e9214170cef5f74d5b0a7fdd40f09283b0",
        supplied="Synthetic aggregates, unlock rows, opening balances, earned totals, HP bonuses, clocks "
                 "and draw words. Local cases cover NO_POINTS, allocation guards and invalid Luck. "
                 "HERO uses legacy melee masks only."),
    "arrival_compare": PRIOR_CASES["arrival_compare"],
    "reward_restart": dict(
        revision=REVISION, http=True, forecast_posts=18, negative_saves=25,
        supplied=["hunt", "named", "trip", "recovery"], projected_points=dict(hunt=3, named=4, trip=2, recovery=3),
        saves_sha256="fa6f32d677814b92cc06185f9a3370f8fa7e9380d9fb237b33978a3d6cb37b84"),
}


def coverage_table():
    replay = EXPECTED["reward_replay"]
    restart = EXPECTED["reward_restart"]
    local = sum(replay["local"].values())
    outings = read("outings", HERE)
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Native rules](reward_replay.json) | {replay['rows'] - local:,} comparisons with the original, "
        f"{local} local cases and {replay['negativeControls']} negative controls |",
        f"| [Point budgets](reward_replay.json) | {replay['pointDefinitions']} definitions worth "
        f"{replay['earned']} points, synthetic limit of {replay['limit']} points |",
        f"| [Luck and combat](reward_replay.json) | {replay['boundaryPairs']} Luck boundary pairs and "
        f"{replay['profiles']} combat profiles |",
        f"| [Saved campaigns](reward_restart.json) | {len(restart['supplied'])} supplied starts, "
        f"{restart['forecast_posts']} projected writes and {restart['negative_saves']} damaged saves |",
        f"| [Adventures with {outings['points']} points](outings.json) | {sum(outings['outings'].values())} outings "
        f"and {sum(outings['battles'].values())} battles from the original's records |",
        f"| [Earlier character path](arrival_compare.json) | "
        f"{EXPECTED['arrival_compare']['snapshots']} saved snapshots |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
    recorded.check_table(report, coverage_table(), "coverage")
    outings = read("outings", HERE)
    require(sha256((HERE / "outings.json").read_bytes()).hexdigest() == OUTINGS
            and outings["script_sha256"] == sha256((HERE / "outings.py").read_bytes()).hexdigest()
            and outings["binary_sha256"] == read("timing", HERE)["binary_sha256"], "outings record")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
