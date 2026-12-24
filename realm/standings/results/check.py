"""Check recorded private standings, committed rankings and HTTP timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import standings_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.mail.results.check import EXPECTED as PRIOR_CASES, SOURCES as PRIOR
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("rank_replay",)
GAMES = ("arrival_compare", "rank_restart")
SOURCE_COUNT = 824
ADDED = (
    *(f"realm/standings/{path}" for path in
      (*LIBRARY, "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt")),
    "realm/app/src/rankings.rt", "realm/app/src/rank_page.rt",
    "realm/checks/rank-reference.mjs", "realm/checks/rank_replay.mjs",
    "realm/checks/rank_restart.py", "realm/checks/standings_bench.py",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], "eaa0cd378920971d6aa3237e43abc2d943154f3d", "standings contract")


# Pin the semantic results independently of the capture hashes in the build.
EXPECTED = {
    "rank_replay": dict(
        revision=REVISION, compared=True, rows=2683, metrics=18, serviceScores=1151, serviceBoards=1288,
        top=734, around=734, offscreen=245, absent=25, privateBoards=52, exactScores=11, exactBoards=180,
        invalidMetrics=3, invalidRosters=50,
        negativeControls=[
            "tieOrder", "sharedRank", "offscreenRank", "clippedPage", "wrongWindow", "hiddenPlayer",
            "hiddenCount", "inventedRank", "myScore", "roundedScore", "wrongMetric", "invalidAccepted",
            "extraTab", "crlf", "reorderedReplies", "omittedFinalLine", "missingLF", "extraLine"],
        source_sha256="e8803364705c5cf196b2aa94be97b476fff2c10bd45992aed7f9b5601b768d88",
        input_sha256="ab8a4a418bc94d46f675968602bc3a060efa5a7fba0c3b1ed4cf9c8604689996",
        output_sha256="f52228c19a1372f41198a1a7d0de017ecfb00d7c89215938426066db874a8f69",
        observed="Pinned refresh, categories, personal scores and Top/Around reads on synthetic data.",
        supplied="In-memory Redis reverse ASCII ties, local eligibility and invalid inputs. "
                 "Exact u64 cases use source-derived BigInt arithmetic and numeric ID ordering."),
    # Measured before the family gear release corrected the catalog, which this campaign opens and hashes.
    "arrival_compare": dict(
        PRIOR_CASES["arrival_compare"],
        replay_sha256="5d9e4815dbd2bc178550eb0169d0ab2c22ddf5d1261bfa2f24e7f9e312074de7"),
    "rank_restart": dict(
        checkpoints=17, corruptions=16, forecasts=176, metrics=18, mode="http", pages=190, refused=49,
        rows=1496, writes=12,
        forecast_sha256="41f4bc904011baf795e2c0bb532c21e495bef648b8c17439d939c9668fc14507",
        members_sha256="d732b504e9c22d33d1fd3689748b954cee34f20b4ad553476df5461df9b2afc1"),
}


def coverage_table():
    replay, restart, arrival = (EXPECTED[name] for name in ("rank_replay", "rank_restart", "arrival_compare"))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Service comparison](rank_replay.json) | {replay['metrics']} metrics, "
        f"{replay['serviceScores']:,} personal scores and {replay['serviceBoards']:,} boards "
        f"including {replay['privateBoards']} with supplied visibility |",
        f"| [Exact integer model](rank_replay.json) | {replay['exactScores']} scores and "
        f"{replay['exactBoards']} boards |",
        f"| [Combined windows](rank_replay.json) | {replay['top']} Top 25 and {replay['around']} My Rank, "
        f"{replay['offscreen']} off-screen viewers and {replay['absent']} absent viewers |",
        f"| [Probe comparison](rank_replay.json) | {replay['rows']:,} rows including "
        f"{replay['invalidMetrics']} invalid metrics and {replay['invalidRosters']} invalid rosters, "
        f"{len(replay['negativeControls'])} negative controls |",
        f"| [Private forecasts](rank_restart.json) | {restart['forecasts']} views with {restart['rows']:,} rows "
        f"across {restart['checkpoints']} checkpoints and {restart['corruptions']} page corruption checks |",
        f"| [Private HTTP](rank_restart.json) | {restart['pages']} pages, {restart['writes']} committed writes "
        f"and {restart['refused']} refusals |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, "
        f"{arrival['restarts']} restarts and {arrival['snapshots']} saved snapshots |",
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
