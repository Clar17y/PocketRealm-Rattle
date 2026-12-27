"""Check template ambushes, exact trip histories and local journey costs."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import ambushes_bench as bench
from realm.field.results.check import require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.smith.results.check import EXPECTED as GEAR, SOURCES as GEAR_SOURCES
from realm.wilds.results.check import exact

PROBES = ("patrol_replay",)
GAMES = ("arrival_compare", "patrol_restart", "patrol_varied")
SOURCE_COUNT = 665
ADDED = (
    "realm/ambushes/CONTRACT.md", "realm/app/src/patrol.rt", "realm/app/src/patrol_log.rt",
    "realm/checks/patrol_replay.mjs", "realm/checks/patrol-plans.mjs",
    "realm/checks/patrol_restart.py", "realm/checks/patrol_varied.py", "realm/checks/ambushes_bench.py",
)
SOURCES = (*GEAR_SOURCES, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


EXPECTED = {
    "patrol_replay": dict(
        revision=REVISION, compared=True, rows=2520, foes=107, prefixes=11, intended=50, executed=50,
        consumed=[83,3,110,160,220,204,18,27,42,11,4,381,7,85], malformed=17,
        counts=dict(victories=2166, defeats=98, draws=256, rounds=43778, rngDraws=152490,
                    playerFirst=1592, enemyFirst=928, elite=1180, prefixedElite=1072,
                    mixedXp=1262, threeSkills=358, locked=1012, sick=3214, alternate=134,
                    paidAfterDeath=24, hot=9482, dot=1026, terminalTick=79, spell=12013,
                    fractionalStamina=990, fractionalMana=623, chains=7, continuations=16,
                    changedByFloor=2),
        input_sha256="7d8cc4d5116a643ca16ba9624252a43357b17ce8830052ca38e5bf53da888f97",
        output_sha256="7456109ab648188ebf78b943b106b1cd15b8d3385b18b4d05d8761441da78259"),
    "arrival_compare": dict(GEAR["arrival_compare"],
        replay_sha256="d1bcf0d98ac45a013f08f2dffd90f1ac46759623fddfa33893203782b4b1d9e1"),
    "patrol_restart": dict(
        revision=REVISION, referenceOnly=False, blocked=3, invalid=17,
        campaigns=["legacy", "named", "crafted", "road", "draw", "escape", "quiet", "passage", "automatic"],
        http=dict(INSUFFICIENT_TURNS=2, INVALID_SAVE=17, STALE_FORM=11, STOCK_LIMIT=1, WRONG_CHARACTER=1,
                  accepted=56, lost_reply=1, restarted=9),
        projected=dict(accepted=56, defeats=3, draws=1, drinks=6, elite=1, forest=6, fractional=9, idle=4,
                       locked=2, mixed=12, multiple=8, refunded=259, rounds=221, spent=1041, travel=4,
                       wins=16, world=5),
        input_sha256="b9a98d73a2f837bc01dce47830b099e13a8373ecd5727bb4b5543adb142e227c",
        reference_sha256="ea6188aea89b044071b23bbf4ccda072cccfa62c5aeb4f55fd2756068dd580e2",
        saves_sha256="420f58ef23181c3bd54c7bccd21532f6ca7f610cdaa9f647f26a260919296f03"),
    "patrol_varied": dict(
        counts=dict(battles=909, interleaved=84, journeys=400, longOffers=64, multiple=156,
                    named=80, reopened=400, rounds=6196, stale=400),
        input_sha256="5553cf5f8d1c9bebe525c5bc99d9d6b6abb4f2a9d79d217255b63b7ea4b5733e",
        largest=2757, saves_sha256="8762f6b71145e277a86b0a37ff25070f43ba65fef952093b6909cfb106bb486b"),
}


def coverage_table():
    fights = EXPECTED["patrol_replay"]
    trials = EXPECTED["patrol_restart"]
    sweep = EXPECTED["patrol_varied"]["counts"]
    c, p = fights["counts"], trials["projected"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original combat](patrol_replay.json) | {fights['rows']:,} fights, {fights['foes']} opponents, "
        f"{fights['executed']} actions, {c['rounds']:,} rounds, {c['rngDraws']:,} draws |",
        f"| [Encounter chains](patrol_replay.json) | {c['chains']} chains, {c['continuations']} continuations, "
        f"{c['changedByFloor']} cases where rounding down changed the decision |",
        f"| [Projected routes](patrol_restart.json) | {len(trials['campaigns'])} campaigns, "
        f"{trials['http']['accepted']} accepted actions, {p['rounds']} rounds and {p['refunded']} refunded turns |",
        f"| [Game-only variation](patrol_varied.json) | {sweep['journeys']} journeys, {sweep['battles']} battles, "
        f"{sweep['reopened']} restarts and {sweep['stale']} stale requests refused |",
        f"| [Character creation](arrival_compare.json) | {EXPECTED['arrival_compare']['snapshots']} saved snapshots |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


# These are the two trips recorded before focus selection and saved fight summaries.
MEASURED = {
    "patrol_restart": dict(EXPECTED["patrol_restart"],
        input_sha256="a6bf16a85f9a6657edf643911b678a0522f601f1f3c0be99559a193db9881bd8"),
    "patrol_varied": dict(EXPECTED["patrol_varied"],
        input_sha256="38a7e68c78e80684591cdea7fda6e43f22717a22e082c05b0059d2e5731f2720",
        largest=2344, saves_sha256="162986e42f293f4407d8f5a0cc2dc1b631ba7913eafea71959b25414e9457139"),
}


def observations(build):
    def measured(name, data):
        exact(data, MEASURED[name], name)

    for name, record in build["observations"].items():
        capture = {"observations": {name: record}}
        if name in MEASURED:
            recorded.observations(capture, REALM / "friends/results", measured)
            evidence(name, recorded.read(name, HERE))
        else:
            recorded.observations(capture, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
    recorded.check_table(report, coverage_table(), "coverage")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
