"""Check original quest outcomes, saved campaigns and the Wanderer claim timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import quests_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.forge.results.check import EXPECTED as PREVIOUS, SOURCES as PRIOR
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("quest_replay", "quest_calendar")
GAMES = ("arrival_compare", "quest_restart")
SOURCE_COUNT = 706
ADDED = (
    *(f"realm/quests/{path}" for path in (*LIBRARY, "src/data.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/app/src/quest_{name}.rt" for name in ("events", "page", "store")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "quest_data", "quest-reference", "quest-plans")),
    "realm/checks/quest_restart.py", "realm/checks/quests_bench.py",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES)


CAMPAIGNS = [
    "Rowan_01", "rowan_01", "upgrade", "awards10", "awards10-supplied", "awards11", "awards11-supplied",
    "awards26", "awards26-supplied", "crafted", "road", "legacy",
]
EXPECTED = {
    "quest_replay": dict(
        revision=REVISION, compared=True, rows=945, opens=771, paidKinds=15, prefixes=10,
        rewardEndpoints=90, repeatedCategories=207, coupled=[0, 2, 5], localExclusions=["pvp", "casino"],
        errors=dict(QUEST_NOT_CLAIMABLE=20, QUEST_NOT_ACTIVE=6, INCOMPLETE_DAILIES=2,
                    NO_REROLLS=2, ALREADY_CLAIMED=1),
        discardedDraws=4, claimBeforeReset=7, negativeControls=7,
        input_sha256="0fd4cf29a9f6ed662f997dc33876f851687786238f85131f4773088b7f119a42",
        output_sha256="e5fc8edf163006738e499c766a2d3a6a2929e7b537cb63b41f38c5d9d133f332",
        draws_sha256="c01bd942c5e5b3d727f835f3bd90f9d7a20ab74fc1ef3c4a1bc31a1797d54cd5",
        wrong_sha256="2369003a5957453280f82a38ed8bb86fd3fe69cbc0b92cc38886752b276f4cb0"),
    "quest_calendar": dict(
        revision=REVISION, compared=True, commands=6554, visits=564, dayGaps=108, weekGaps=48,
        dailyRolls=286, weeklyRolls=76, heldReplacement=196, heldCompleted=52, heldPaid=302,
        expiredPaid=100, sharedProgress=109, dailyClaims=1562, weeklyClaims=108, bonuses=502,
        refusals=76, negativeControls=3, schedules=dict(
            pools=["local", "full"], steady=70, reroll=70,
            gapsFromEachWeekday=[0, 1, 2, 3, 5, 6, 7, 9, 13, 14, 28, 29, 34, 56, 57, 58, 121, 122],
            unpaid=[0, 21, 23, 24, 26, 27, 63, 64],
            limits=[946684800000, 946771200000, 946857600000, 946944000000,
                    4102185599999, 4102271999999, 4102358399999, 4102444799999]),
        input_sha256="7377fb9e15dd411100a9a9392322a0cc09e4fb345c8e7d8963decfb4036d822e",
        output_sha256="519a6ac01879cd678b5db549616501a875152ed74ade803e8a71e5864311e3fb"),
    "arrival_compare": dict(PREVIOUS["arrival_compare"],
        replay_sha256="75b4d4647a26157781e1016ad0279d6ffb294c0cc0c845a0dc3359e36893829a"),
    "quest_restart": dict(
        revision=REVISION, referenceOnly=False, campaigns=CAMPAIGNS, limitBytes=65536,
        playerReachable=["Rowan_01", "rowan_01"],
        passed=[*CAMPAIGNS, "delivery", "conflict", "barriers", "rollback", "malformed"],
        planned=dict(posts=54, barriers=24, conflicts=1, lostReplies=3, malformed=52, races=3,
                     refusals=89, rollback=1),
        corrupt_sha256="0c3f9f84e32aaeb208d0865c65dde9a9a1af4ad59c1526dda1381cc5ef5f0e5f",
        reference_sha256="be8beaecd2daae6cfb98adbb2a5060bb7efc9c1a1fcd1fc288ecb3b3103bb142",
        saves_sha256="c445e1185e97b87611033784b3dd0ef7f344d562b98443d5d26dc66f43f5b2d1",
        synthetic="Other starts supply legacy saves, levels, patrol histories or completed objectives.",
        limits="Fixed clocks and draws. No arena or casino producers, browser or physical disk faults."),
}


def coverage_table():
    cases = EXPECTED["quest_replay"]
    calendar = EXPECTED["quest_calendar"]
    http = EXPECTED["quest_restart"]["planned"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original service](quest_replay.json) | {cases['rows']} commands, {cases['paidKinds']} quest types, "
        f"{cases['prefixes']} prefixes and {cases['rewardEndpoints']} reward endpoints |",
        f"| [Calendar](quest_calendar.json) | {calendar['commands']:,} commands, {calendar['visits']} visits, "
        f"{calendar['dailyClaims'] + calendar['weeklyClaims']:,} claims and {calendar['bonuses']} daily bonuses |",
        f"| [Saved campaigns](quest_restart.json) | {len(CAMPAIGNS)} groups, {http['posts']} accepted requests, "
        f"{http['refusals']} refusals, {http['barriers']} boundary checks and {http['malformed']} damaged files |",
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
