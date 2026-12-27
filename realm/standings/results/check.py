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


# The measured game opened Rankings on the levels, so its first request did not name them.
EARLIER = {
    "97c30a04e310b54cadee35901977961906c5c17a4eb6e3912b31af7e5c8a620b":
        dict(schedule_sha256="fb57374d586299e7115d7695806ffb50680e579b29c8395b235b0679858277b9")}


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST, EARLIER)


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
    "arrival_compare": PRIOR_CASES["arrival_compare"],
    "rank_restart": dict(
        checkpoints=28, corruptions=17, forecasts=216, letters=8, metrics=18, mode="http", pages=246,
        refused=57, rows=1602, socialPages=15, stops=8, writes=13,
        forecast_sha256="c4b84cf444b84e5bd263d85d8320fefd4667f897d4dfb27ac46c47c650337c9c",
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
        f"| [Private HTTP](rank_restart.json) | {restart['pages']} rankings pages, {restart['writes']} committed "
        f"writes and {restart['refused']} refusals |",
        f"| [Levels and letters](rank_restart.json) | {restart['socialPages']} Friends pages and searches, and the "
        f"unread count beside the rankings after {restart['letters']} mailbox changes |",
        f"| [Changed files](rank_restart.json) | {restart['stops']} conflicts that stop the game, each followed "
        "by a restart from the last saved files |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, "
        f"{arrival['restarts']} restarts and {arrival['snapshots']} saved snapshots |",
    ]


def figures(build):
    """Every number from the build record that the report states in a sentence."""
    runs = {row["run"]: row for row in build["successful_builds"]}
    changed, final, full = runs["trial-01"], runs[build["final_check"]["run"]], build["verification"]
    return [
        f"All {build['added_faults']} new deliberate faults were refused, {build['added_witnesses']} of them with",
        f"/tree/{changed['revision']}) with the two test targets that our last change affects took "
        f"{changed['wall_s']:,.2f} seconds with the existing compiler and cache and reached {changed['peak_kib']:,} KiB.",
        f"/tree/{final['revision']}) differs only in",
        f"Building it took {final['wall_s']:,.2f} seconds,",
        f"All {build['native_tests']} tests across {build['native_targets']} targets passed, "
        f"including {build['app_tests']} application tests.",
        f"the {build['binary_bytes']:,}-byte binary",
        f"binds {build['source_count']} inputs",
        f"into {full['parts']} parts",
        f"They finished in {full['wall_s']:,.2f} seconds. Added together, the parts ran for {full['total_s']:,.2f} seconds. "
        f"The largest process reached {full['peak_kib']:,} KiB. Together they rejected all {full['faults_refused']} deliberate",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8")
    recorded.check_table(report.splitlines(), coverage_table(), "coverage")
    for figure in figures(build):
        require(report.count(figure) == 1, f"stale figure: {figure}")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
