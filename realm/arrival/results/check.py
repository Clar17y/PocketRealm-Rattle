"""Check offline arrival evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import arrival_bench
from realm.results import recorded
from realm.field.results.check import read, require
from realm.outfit.results.check import SOURCES as OUTFIT_SOURCES
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"create": "Create", "character": "Character", "allocate": "Allocate", "replay": "Character refresh"}
METRICS = {"ready_ns": "Ready", "first_characters_ns": "First characters response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("birth_replay",)
GAMES = ("arrival_compare", "arrival_restart")
SOURCE_COUNT = 556
# Keep the styles inputs even in checkouts without its results reader.
LIBRARY = ("CONTRACT.md", "BUILD.bazel", "src/lib.rt", "src/tests.rt", "proofs/Lib.antt", "specs/Lib.antt")
SOURCES = (
    *OUTFIT_SOURCES, "realm/app/src/discipline.rt", "realm/checks/controls.py",
    *(f"realm/styles/{path}" for path in LIBRARY),
    *(f"realm/checks/{name}.mjs" for name in ("styles_replay", "squad_replay", "styles-gear", "kessa-reference")),
    *(f"realm/checks/{name}.py" for name in ("kessa_compare", "styles_restart", "styles_bench")),
    *(f"realm/arrival/{path}" for path in LIBRARY),
    *(f"realm/arrival/probe/{path}" for path in ("BUILD.bazel", "src/main.rt", "proofs/Lib.antt")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "birth-reference", "arrival-reference")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "arrival_bench")),
    "realm/app/BUILD.bazel", "realm/app/src/characters.rt", "realm/app/src/origin.rt",
    "realm/save/probe/BUILD.bazel", "realm/save/probe/src/main.rt", "realm/save/test_localsave.py",
)


def validate(run):
    return recorded.validate(run, arrival_bench, MODES, METRICS, "first_characters_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# Pin complete comparisons independently of the build's hashes of the JSON files.
EXPECTED = {
    "birth_replay": dict(
        revision=REVISION, smoke=False, compared=True, rows=17310, profiles=462, bySpent=[1, 6, 21, 56, 126, 252],
        zeroVitality=252, finalZeroVitality=126, grants=1980, lastPoint=756, refused=5550,
        kits=21, combinations=9702, snapshots=9780, shields=dict(removed=3258, working=3264, broken=3258),
        styles=dict(melee=4218, ranged=2772, magic=2772), recovery=18, overCap=12,
        input_sha256="0dffa702504fc9220ffbd60bc3b1071ef055d9731ad758f9d560dacf70122449",
        output_sha256="c2a6f52fc6d34dc2ed2c090b107786bd3c33fabac445e7c298091b84246d9d04"),
    "arrival_compare": dict(
        revision=REVISION, replayed=True, games=2, projections=4, restarts=4, skills=15, snapshots=16, writes=8,
        initial_sha256="f34fce68233d51338b0ad19ba28c2ee1b5e41dd0b81c7fdc47dba7d2429e94c2",
        oracle_sha256="a69a62ac940f790bb562b4e9293746584a76c4794ca06bc12e41030c9b1208d4",
        output_sha256="b3315879c9b8e298f35a335d854aab55516baaecc469dc90420b256444081cb1",
        replay_sha256="e495a656a76231d47fcacdd94817a547d729c776e4ea77c20e4fb58e2575a02a"),
    "arrival_restart": dict(
        characters=4, corruptions=28, passed=["duplicate", "lost_create", "crossed_forms", "lost_allocation",
                                             "tutorial", "room", "abandon", "discard", "return", "expiry",
                                             "isolation", "legacy"]),
}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    require(data.keys() == expected.keys(), f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")


def coverage_table():
    probe = EXPECTED["birth_replay"]
    game, restart = (EXPECTED[name] for name in GAMES)
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Starting attributes and gear](birth_replay.json) | {probe['rows']:,} rows, {probe['profiles']} profiles, "
        f"{probe['grants']:,} allocations, {probe['refused']:,} refusals, {probe['snapshots']:,} snapshots |",
        f"| [Creation and play](arrival_compare.json) | {game['games']} games, {game['restarts']} restarts, "
        f"{game['snapshots']} snapshots, {game['writes']} writes, {game['skills']} skills |",
        f"| [Restart checks](arrival_restart.json) | {len(restart['passed'])} scenarios passed, "
        f"{restart['characters']} characters, {restart['corruptions']} invalid saves rejected |",
    ]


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
