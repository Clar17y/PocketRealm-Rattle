"""Check Forge upgrades, rerolls, campaign integrity and local request timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import forge_bench as bench
from realm.ambushes.results.check import EXPECTED as PREVIOUS, SOURCES as PRIOR
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

PROBES = ("forge_replay",)
GAMES = ("arrival_compare", "forge_restart")
SOURCE_COUNT = 687
ADDED = (
    *(f"rarity/{path}" for path in LIBRARY),
    *(f"realm/forge/{path}" for path in (*LIBRARY, "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/app/src/{module}.rt" for module in ("smithy", "forge_store", "forge_page")),
    *(f"realm/checks/{name}.mjs" for name in ("forge_replay", "forge-reference", "forge-plans")),
    "realm/checks/forge_restart.py", "realm/checks/forge_bench.py",
)
SOURCES = (*PRIOR, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


SOURCE = "3d453451ffc62a6e6e785b16d7d8c9ae0ee5a27b5c134052ee6d49d44f7757e1"
CAMPAIGNS = ["miner", "blades", "free", "partial", "lucky", "broken", "retirement", "identical", "drops"]
EXPECTED = {
    "forge_replay": dict(
        revision=REVISION, referenceOnly=False, rows=4976, kinds=141, slots=12, pairs=1609,
        threePick=137, exact=8, free=16, nonRounded=82, high=1854, admissionChecks=32,
        counts=dict(upgrade=953, protected=251, destroyed=162, reroll=2199, refused=283, match=1128),
        source_sha256=SOURCE,
        gear_sha256="50dda2edef64d720ac01927a0141a553d39673033a7591b7d0265f22156aa6fb",
        observations_sha256="ca5673dabbc7dbf29ab6ea4634db1357baa3730a3a265dae31b56a5fad4d4be4",
        input_sha256="fec616b3630c191e31972ff4feb7da205d06ca3d20cc68ed8e5d4a3b4b25c5bd",
        output_sha256="c3f5fd122cbbf48eaa3d66bfad3e12afa39d63e7a43cef54c959f38a87701796",
        modeled="Synthetic items, luck, skill, buffs, bank and transaction. Local LCG and codes. No HTTP, DB, tax or locks."),
    "arrival_compare": dict(PREVIOUS["arrival_compare"],
        replay_sha256="714f83970338a65a88af909c750b34939195a2d1efec43eaafbbeca1c84283dc"),
    "forge_restart": dict(
        revision=REVISION, referenceOnly=False, source_sha256=SOURCE, limitBytes=65536,
        campaigns=CAMPAIGNS, playerReachable=["miner"], projections=66,
        passed=[*CAMPAIGNS, "races", "lostReplies", "barriers", "malformed"],
        planned=dict(actions=32, barriers=25, destroyed=2, free=1, lostReplies=2,
                     malformed=30, races=2, rerolls=6, upgrades=8),
        corrupt_sha256="914b1e8607560cecccd93269c1235b2443775f26ad55c888f89615780729d547",
        reference_sha256="cdc06c9ae3a4f0a6fbfc1cac480a33866ae455d16586016fb1c098105357877c",
        saves_sha256="0e664a039b30fae9f7e032a07e42470b59aa83984235200f20cbd583a5d883b0",
        synthetic="Other games supply starting crafts, drops, clocks, progress and seeds.",
        limits="Fixed clocks and selected histories. No browser, live game or disk fault injection."),
}


def coverage_table():
    rolls = EXPECTED["forge_replay"]
    trials = EXPECTED["forge_restart"]
    c, p = rolls["counts"], trials["planned"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Forge comparisons](forge_replay.json) | {rolls['rows']:,} rows, {rolls['kinds']} kinds, "
        f"{rolls['slots']} positions and {rolls['pairs']:,} possible stat amounts across templates |",
        f"| [Outcomes](forge_replay.json) | {c['upgrade']} successful upgrades, {c['protected']} protected failures, "
        f"{c['destroyed']} losses and {c['reroll']:,} rerolls |",
        f"| [Saved campaigns](forge_restart.json) | {len(CAMPAIGNS)} profiles, {p['actions']} actions, "
        f"{trials['projections']} projected saves, {p['barriers']} refusals and {p['malformed']} malformed files |",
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
