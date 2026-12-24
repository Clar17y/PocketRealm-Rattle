"""Check recorded paid mail, recovery, retention and private HTTP timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import mail_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import read, require
from realm.gifts.results.check import EXPECTED as PRIOR_CASES, SOURCES as PRIOR
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("mail_replay",)
GAMES = ("arrival_compare", "mail_restart", "mail_stress")
SOURCE_COUNT = 809
ADDED = (
    *(f"realm/mail/{path}" for path in (*LIBRARY, "src/validate.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    "realm/app/src/post.rt", "realm/app/src/post_page.rt", "realm/app/src/post_store.rt",
    "realm/checks/mail-reference.mjs", "realm/checks/mail-plans.mjs", "realm/checks/mail_replay.mjs",
    "realm/checks/mail_restart.py", "realm/checks/mail_stress.py", "realm/checks/mail_bench.py",
)
# Earlier readers require a subset. Complete it with the last published manifest's
# path names only. Changed files are checked against the new build's own hashes.
SOURCES = tuple(dict.fromkeys((*PRIOR, *read("build", REALM / "tokens/results")["source_sha256"], *ADDED)))


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], "07b856d80dd8b54651c527f78b82e71d4fec4661", "mail contract")


# Pin the full comparison separately from the manifest's hash of each capture.
EXPECTED = {
    "mail_replay": dict(
        revision=REVISION, compared=True, rows=899,
        histories=[
            dict(name="authorization", players=64, rows=97, sent=3, read=2, deleted=0, refused=30),
            dict(name="sender first", players=2, rows=29, sent=2, read=1, deleted=2, refused=6),
            dict(name="recipient first", players=2, rows=29, sent=2, read=0, deleted=2, refused=6),
            dict(name="crossing from 1", players=2, rows=16, sent=2, read=1, deleted=1, refused=0),
            dict(name="crossing from 2", players=2, rows=16, sent=2, read=1, deleted=1, refused=0),
            dict(name="shared oldest", players=4, rows=354, sent=104, read=1, deleted=2, refused=7),
            dict(name="different oldest", players=4, rows=358, sent=104, read=2, deleted=2, refused=6),
        ],
        verbs=dict(START=7, REV=285, LIST=250, SEND=245, COUNT=41, GET=40, READ=15, DEL=16),
        errors=dict(SELF_MAIL=1, NOT_FOUND=31, NOT_FRIENDS=11, BLOCKED=8, INSUFFICIENT_GOLD=4),
        peakUnread=100, repeatedDeletes=2, aborted=2, hiddenBoth=1,
        observations=dict(
            sameAccount="SELF_MAIL", missingSender="NOT_FOUND", inactiveSender="account ID and Unknown",
            text="Service strips controls except TAB/CR/LF, keeps outer spaces and permits empty results. "
                 "UTF-16 slicing can split a pair. Local validation precedes the probe.",
            read="Original recipient read marks once. Fixture rolls back that mark for read-only GET "
                 "and keeps it for READ.",
            repeatedDelete="Original succeeds on a hidden copy while the other remains. Local NOT_FOUND excluded.",
            pruning="Original can retain a row hidden on both sides. Local storage removes it."),
        negativeControls=[
            "freeLetter", "wrongId", "errorOrder", "mutationOnRefusal", "foreignLeak", "hiddenLeak",
            "mixedRecipient", "senderMarkedRead", "wrongTime", "unread", "shortSubject", "shortBody",
            "tieOrder", "lostEntry", "extraTab", "reorderedReplies", "missingLF", "extraLine"],
        source_sha256="2f0037a94ab7454a86bbffaf54b0bd8961fc7fa1fbd7637db85f62d27078f376",
        coverage_sha256="b8f4cc56e32b7da869052b8539a5bb99e28f9581fefda8dd1206de6feaf8643c",
        input_sha256="9303960143439c3d6a796c7948b5c53f4127361f0c353315817eca1f89107c8e",
        output_sha256="23fdcd4646bcdc6b48b9541c1fc1b8ac2320bfea5eaa42b148698cc01e88948c",
        supplied="Private synthetic roster, social edges, balances, transactions and clock. "
                 "Revision IDs and timestamp tie order are local projections."),
    # The family gear release corrected the catalog, which this campaign opens and hashes.
    "arrival_compare": dict(
        PRIOR_CASES["arrival_compare"],
        replay_sha256="70c216111cecc583998af4371f7a7a916e7c35fca2a1bfb090e23384cb4a6bfb"),
    "mail_restart": dict(
        checkpoints=10, conflicts=3, damaged=46, http=True, lostReplies=1, races=1, recoveries=6,
        saves_sha256="f1053ecbeaf77ddf2b075e84c8e4a811bb93e4167801d592d4dd05b67890c5fc"),
    "mail_stress": dict(
        corruptions=15, inbox=98, mode="http", pages=324, refused=221, retained=100, revision=117,
        sends=105, sent=99, unread=95,
        group_sha256="591839c5f3ebd8d54016563d3f0542ef2b74be7d9a6de149f89250ae067eb753",
        mail_sha256="b37d17c1024c17671be8640107cf511350fa7a1a2cccd4cc5a2dc35a6f05b8b5",
        members_sha256="25db1b7f53a245eb3e5f9600fe88bb5da5b2ea98890662be41b36b5758eaa1dd"),
}


def coverage_table():
    replay, restart = EXPECTED["mail_replay"], EXPECTED["mail_restart"]
    stress, arrival = EXPECTED["mail_stress"], EXPECTED["arrival_compare"]
    histories = replay["histories"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Service comparison](mail_replay.json) | {replay['rows']} rows across {len(histories)} histories, "
        f"{sum(replay['errors'].values())} refusals and {len(replay['negativeControls'])} negative controls |",
        f"| [Committed changes](mail_replay.json) | {sum(h['sent'] for h in histories)} sends, "
        f"{sum(h['read'] for h in histories)} first reads and {sum(h['deleted'] for h in histories)} deletions |",
        f"| [Recovery](mail_restart.json) | {restart['checkpoints']} checkpoints, "
        f"{restart['damaged']} damaged states, "
        f"{restart['recoveries']} recoveries and {restart['conflicts']} conflicts |",
        f"| [HTTP stress](mail_stress.json) | {stress['pages']} pages, {stress['refused']} refusals, "
        f"{stress['sends']} sends and {stress['corruptions']} damaged saves refused by the driver's own check |",
        f"| [Visibility at revision {stress['revision']}](mail_stress.json) | {stress['retained']} letters, "
        f"{stress['inbox']} Inbox copies, {stress['sent']} Sent copies and {stress['unread']} unread |",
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


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
