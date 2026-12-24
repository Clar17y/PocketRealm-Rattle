"""Check original friend and block transitions, private clients and local timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import friends_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.results import recorded, release
from realm.rooms.results.check import REVISION
from realm.tokens.results.check import EXPECTED as PREVIOUS, SOURCES as PRIOR
from realm.wilds.results.check import exact

PROBES = ("friend_replay",)
GAMES = ("arrival_compare", "friend_restart")
SOURCE_COUNT = 740
RELEASE = "33bf46b98cce49f478364149a6a013b1ffec4e88c67ffafd93ec88ecfc3d9b77"
ADDED = (
    *(f"realm/friends/{path}" for path in (*LIBRARY, "src/ledger.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/app/src/{name}.rt" for name in ("circle", "session", "party", "friend_page")),
    "realm/checks/friend_replay.mjs", "realm/checks/friend-reference.mjs",
    "realm/checks/friend_restart.py", "realm/checks/friends_bench.py",
    "realm/http/src/lib.rt", "realm/http/src/tests.rt", "realm/save/src/lib.rt", "scripts/play-realm.sh",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


EXPECTED = {
    "friend_replay": dict(
        revision=REVISION, compared=True, rows=851, histories=12, searches=206, aliases=8, peak=173,
        successes=dict(send=240, accept=160, remove=6, decline=5, block=137, unblock=7),
        refused=78, errors=dict(SELF_REQUEST=3, SELF_BLOCK=2, NOT_FOUND=49, ALREADY_PENDING=5,
                               ALREADY_FRIENDS=4, BLOCKED=4, MAX_PENDING=3, MAX_FRIENDS=5, TARGET_MAX_FRIENDS=3),
        negativeControls=["revision", "result", "count", "id", "sender", "recipient", "kind", "created",
                          "accepted", "missingRecord", "wrongError", "unapprovedWrite", "visibility",
                          "badEnvelope", "truncated", "extraLine"],
        input_sha256="223407a16edae6b322471afed0b145bf1d5b33f7060353ba72bc50267f48708f",
        output_sha256="563596c7639130a566f17be511769a2654f3089d67ad8620cc156ddfa6d6a1ff"),
    "arrival_compare": PREVIOUS["arrival_compare"],
    "friend_restart": dict(
        players=3, gameChanges=2, socialChanges=17, races=1, conflicts=1, lostReplies=1, corruptions=30, failedEnrollments=1,
        members_sha256="af2db0ea0d839d67f5bcd98016152ba6d342b55052f2d6ff80812b7351aee8ff",
        world_sha256="8c5c0eb4afa363ca7fb7a287f1b76a10580ecc4cafc88953a6a56662ae425a51"),
}


def coverage_table():
    ref = EXPECTED["friend_replay"]
    calls = ref["successes"]
    http = EXPECTED["friend_restart"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original services](friend_replay.json) | {ref['rows']} commands in {ref['histories']} histories, "
        f"{sum(calls.values())} changes, {ref['searches']} visibility checks and {ref['refused']} refusals |",
        f"| [Requests and acceptance](friend_replay.json) | {calls['send']} requests, {calls['accept']} acceptances, "
        f"{calls['block']} block operations and {calls['unblock']} unblocks |",
        f"| [Private clients](friend_restart.json) | {http['players']} players, {http['gameChanges']} campaign writes, "
        f"{http['socialChanges']} shared revisions and {http['corruptions']} damaged records |",
        f"| [Solo character creation](arrival_compare.json) | {EXPECTED['arrival_compare']['snapshots']} saved snapshots |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8")
    recorded.check_table(report.splitlines(), coverage_table(), "coverage")
    release.verify((HERE / "release.json").read_bytes(), RELEASE, build, report)


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
