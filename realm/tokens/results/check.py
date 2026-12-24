"""Check token debits, weekly limits, active effects and Forge consumption."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import tokens_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.quests.results.check import EXPECTED as QUESTS, SOURCES as PRIOR
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("token_replay",)
GAMES = ("arrival_compare", "token_restart")
SOURCE_COUNT = 723
ADDED = (
    *(f"realm/tokens/{path}" for path in (*LIBRARY, "src/data.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    "realm/app/src/scrolls.rt", "realm/app/src/scroll_page.rt",
    *(f"realm/checks/{name}.mjs" for name in ("token_replay", "token_data", "token-reference", "token-plans")),
    "realm/checks/token_restart.py", "realm/checks/tokens_bench.py",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


CAMPAIGNS = ["exact", "Rowan_01", "rowan_01", "reset", "pair", "stock", "free", "guard"]
EXPECTED = {
    "token_replay": dict(
        revision=REVISION, compared=True, rows=868, negativeControls=13,
        verbs=dict(LIST=20, CHECK=578, BUY=131, USE=139),
        errors=dict(INSUFFICIENT_TOKENS=295, WEEKLY_LIMIT_REACHED=155, BUFF_ALREADY_ACTIVE=64,
                    LIFETIME_LIMIT_REACHED=24, SHOP_ITEM_NOT_FOUND=4, CLOCK_RANGE=4, INVALID_STATE=47),
        source_sha256="0e5c5d49ea6e03d830b97c0168509c04d81bc6c6a0ae8f0234b13ff08fd5b4d2",
        input_sha256="42f07a582ce115513545ea52a759164d360fc12d961ffced49729c5c55e381e9",
        output_sha256="eee929a08ec27abbf1000286972671efc8a209d6bcfdd975616a2f53c0c18d69",
        wrong_sha256="3f91090b951a6a1a45cf045aa4646ef9937f94395f30631d34448584d782cb9a",
        modeled="Synthetic player, earnings, histories, clock, consumption masks and transactions. No HTTP or Forge rolls."),
    "arrival_compare": QUESTS["arrival_compare"],
    "token_restart": dict(
        revision=REVISION, referenceOnly=False, campaigns=CAMPAIGNS,
        passed=[*CAMPAIGNS, "delivery", "conflicts", "barriers", "rollback", "malformed"],
        planned=dict(barriers=31, conflicts=2, lostReplies=2, malformed=25, posts=26, races=2, refusals=42, rollback=1),
        corrupt_sha256="00b7742fd7e6e57a1171d5b25354d2c9ad21e562e83148e3eca06576b7cea057",
        reference_sha256="7789f8733e6a66c1465efea85df2a9a141aadaf1a8cfe8cc0bb77c1bd9bd9e2f",
        saves_sha256="301903eb4cb18cdd6cfe6e84ed8aba37ac7f81f6d52b9adda8239e0ef4094f48",
        synthetic="Supplied levels, gear, histories, clocks, draws and objective progress. "
                  "Pinned quest claims and bonuses supply all tokens.",
        limits="Simulated services and local save replacement. No database, browser or physical disk faults."),
}


def coverage_table():
    cases = EXPECTED["token_replay"]
    v = cases["verbs"]
    http = EXPECTED["token_restart"]["planned"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original services](token_replay.json) | {cases['rows']} rows, {v['LIST']} lookups, "
        f"{v['CHECK']} admission checks, {v['BUY']} purchase cases and {v['USE']} charge cases |",
        f"| [Saved campaigns](token_restart.json) | {len(CAMPAIGNS)} groups, {http['posts']} writes, "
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
