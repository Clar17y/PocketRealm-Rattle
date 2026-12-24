"""Check achievement definitions, unlocks, private campaigns and gathering timings."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import badges_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import read, require
from realm.friends.results.check import EXPECTED as PRIOR_CASES, SOURCES as PRIOR
from realm.results import recorded, release
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("badge_replay",)
GAMES = ("arrival_compare", "badge_restart")
SOURCE_COUNT = 758
RELEASE = "dc3b8afbe21c54baf94da98009e1153d78199500f75c0a59945461f9c36a5b16"
GROUP = "30b5d8ef2fe3ecf8346030cd6829e3b048a7d892e6648f07d4f39b8daece04ac"
ADDED = (
    *(f"realm/badges/{p}" for p in (*LIBRARY, "src/data.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    "realm/app/src/badge_events.rt", "realm/app/src/badge_page.rt", "realm/app/src/honors.rt",
    *(f"realm/checks/{name}.mjs" for name in ("badge_data", "badge-reference", "badge_replay", "badge-plans")),
    "realm/checks/badge_restart.py", "realm/checks/badges_bench.py", "realm/rest/src/lib.rt",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


EXPECTED = {
    "badge_replay": dict(
        revision=REVISION, compared=True, rows=3526, negativeControls=28,
        verbs=dict(DEF=158, PROGRESS=922, CLAIM=468, TITLE=468, CHECK=954, CHAINS=556),
        errors=dict(NOT_UNLOCKED=262, NO_TITLE_REWARD=146, ALREADY_CLAIMED=155, NOT_FOUND=6),
        coverage=dict(definitions=155, metrics=55, thresholds=150, secrets=3, titles=107,
                      rewards=dict(rewardless=103, attribute_points=32, turns=1, item=19),
                      prestige=[dict(product=16, id=153, key="shop_title_questmaster"),
                                dict(product=17, id=154, key="shop_title_token_hoarder")]),
        source_sha256="984d7be06af297932380ae87a153e421ff29dd9bbb97786abfd941a72195c571",
        input_sha256="86958361c74d8b2338ceeadca1e03bc1ae22bcc8c5b0c92e2edc67cf17fd39e2",
        output_sha256="8afa1ff0ba1da750f632f8fd8452132cd66a5471506e2aa142c043f14cc48886",
        wrong_sha256="47ec3e3b60f7942048ba23f25a525bd7107290415618cee8044ccda50c55936d",
        modeled="Synthetic SQL aggregates, counters, player, claims and shop effects. Turn refund amounts only."),
    "arrival_compare": dict(PRIOR_CASES["arrival_compare"],
        replay_sha256="5d9e4815dbd2bc178550eb0169d0ab2c22ddf5d1261bfa2f24e7f9e312074de7"),
    "badge_restart": dict(
        revision=REVISION, created=["birth", "optin"], forecast_posts=32, http=True, negative_saves=32,
        supplied=["legacy", "potion", "hunt", "full", "clipped", "cap", "shop"], supplied_objectives=248,
        saves_sha256="861373d7325915a2ff671982ec29f142d9b390a3d9b44409d0198b7ef45248b8"),
}


def coverage_table():
    ref = EXPECTED["badge_replay"]
    c = ref["coverage"]
    http = EXPECTED["badge_restart"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original decisions](badge_replay.json) | {ref['rows']:,} comparisons, {c['definitions']} definitions, "
        f"{c['metrics']} metrics and {c['thresholds']} distinct metric thresholds |",
        f"| [Titles and prizes](badge_replay.json) | {c['titles']} titles, "
        f"{c['definitions'] - c['rewards']['rewardless']} reward definitions and {c['secrets']} secrets |",
        f"| [Saved campaigns](badge_restart.json) | {len(http['created'])} new characters and "
        f"{len(http['supplied'])} supplied starts, {http['forecast_posts']} writes and "
        f"{http['negative_saves']} damaged records |",
        f"| [Earlier character path](arrival_compare.json) | {EXPECTED['arrival_compare']['snapshots']} saved snapshots |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8")
    recorded.check_table(report.splitlines(), coverage_table(), "coverage")
    release.verify((HERE / "release.json").read_bytes(), RELEASE, build, report)
    require(sha256((HERE / "group.json").read_bytes()).hexdigest() == GROUP
            and read("group", HERE)["binary_sha256"] == read("release", HERE)["binary_sha256"], "group record")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
