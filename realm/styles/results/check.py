"""Check offline three-style evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import styles_bench
from realm.results import recorded
from realm.field.results.check import read, require
from realm.outfit.results.check import SOURCES as OUTFIT_SOURCES
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"claim": "Claim", "equip": "Equip", "equipment": "Equipment", "remove": "Remove", "discard": "Discard"}
METRICS = {"ready_ns": "Ready", "first_weapons_ns": "First weapons response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("styles_replay", "squad_replay")
GAMES = ("kessa_compare", "styles_restart")
SOURCE_COUNT = 539
# The equipment inputs already include the duels and formation probe entry points.
SOURCES = (
    *OUTFIT_SOURCES, "realm/app/src/discipline.rt", "realm/checks/controls.py",
    *(f"realm/styles/{path}" for path in ("CONTRACT.md", "BUILD.bazel", "src/lib.rt", "src/tests.rt",
                                         "proofs/Lib.antt", "specs/Lib.antt")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "styles-gear", "kessa-reference")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "styles_bench")),
)


def validate(run):
    return recorded.validate(run, styles_bench, MODES, METRICS, "first_weapons_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# Pin complete transcripts independently of the manifest's summary hashes.
ACCEPTED = {"deposit": 3, "discard": 6, "equip": 10, "fight": 12, "recover": 1,
            "starter-weapon": 14, "unequip": 6, "withdraw": 2}
REFUSED = dict(ALREADY_CLAIMED=9, INVALID_FORM=6, INVALID_STYLE=3, IS_RECOVERING=1,
               ITEM_EQUIPPED=3, NOT_FOUND=3, NOT_SELLABLE=3, STALE_FORM=17)
EXPECTED = {
    "styles_replay": dict(
        revision=REVISION, compared=True, smoke=False, rows=1093, kinds=39, masks=7,
        counts=dict(foes=107, weapons=15, hunts=370, trash=330, elite=393, melee=374, ranged=292,
                    magic=427, broken=45, unarmed=28, victories=1015, defeats=76, draws=2,
                    rounds=10067, rngDraws=57442, defends=191, criticals=118, physicalHits=3854, magicHits=1982),
        input_sha256="fe02b5dbcc173d74718ea4c1d8e7ddeded006d03ad61aa4db6d0f04331eb4f60",
        output_sha256="33596cd63e79d806ca5dbc8e62406f460b98025efd0264e203d76e06b9d0840e"),
    "squad_replay": dict(
        revision=REVISION, compared=True, smoke=False, rows=406, kinds=39, masks=7,
        counts=dict(foes=107, weapons=15, melee=146, ranged=105, magic=155, broken=30, unarmed=16,
                    clears=118, lethalClears=1, partialLosses=188, limit=3, rounds=4680, rngDraws=23941,
                    exhausted=165, criticals=67, cascadeHits=528, effectTicks=546, wither=128, magicHits=438),
        input_sha256="3e03ba912141570705b07c7900171be2dfb010a656f054bad6c72686ee561b3b",
        output_sha256="a2094476b51da2c3d997d34221e83678806791e6e54a5f47346989ffe37ec89a"),
    "kessa_compare": dict(
        revision=REVISION, replayed=True, games=11, restarts=33, accepted=ACCEPTED, refused=REFUSED,
        submissions=sum(ACCEPTED.values())+sum(REFUSED.values()), kills=dict(melee=4, ranged=4, magic=4),
        upgrades=dict(melee=1, ranged=1, magic=1),
        input_sha256="8ead30175815c4608798f20173db85085f17bd905b93210baf38269b92a54ff7",
        output_sha256="fc73242544db62a422b84ea4d7e2e330084831fc6848085308a7529c96d27bc0"),
    "styles_restart": dict(
        passed=["claims", "ownership", "resources", "knockout", "thresholds", "forest"], rejected=28, weapons=8),
}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    require(data.keys() == expected.keys(), f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")


def coverage_table():
    lines = ["| Recorded check | Coverage |", "|---|---|"]
    for name, label in zip(PROBES, ("Duels", "Squads")):
        probe = EXPECTED[name]
        counts = probe["counts"]
        lines.append(f"| [{label}]({name}.json) | {probe['rows']:,} battles, {counts['rounds']:,} rounds, "
                     f"{counts['rngDraws']:,} random draws, {counts['broken']} with broken weapons, "
                     f"{counts['unarmed']} unarmed |")
    game, restart = (EXPECTED[name] for name in GAMES)
    lines.append(f"| [Kessa](kessa_compare.json) | {game['games']} games, {game['restarts']} restarts, "
                 f"{game['submissions']} submissions ({sum(game['accepted'].values())} accepted, "
                 f"{sum(game['refused'].values())} refused) |")
    lines.append(f"| [Restart checks](styles_restart.json) | {len(restart['passed'])} scenarios passed, "
                 f"{restart['weapons']} skill-gated weapons, {restart['rejected']} invalid saves rejected |")
    return lines


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
    lines = coverage_table()
    require(report.count(lines[0]) == 1, "missing or duplicate coverage table")
    start = report.index(lines[0])
    require(report[start:start + len(lines)] == lines, "stale coverage")


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
