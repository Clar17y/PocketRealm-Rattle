"""Check offline talent evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import talents_bench
from realm.arrival.results import check as arrival
from realm.results import recorded
from realm.field.results.check import require
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"tree": "Tree", "purchase": "Purchase", "replay": "Ownership replay", "reset": "Reset"}
METRICS = {"ready_ns": "Ready", "first_talents_ns": "First talents response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("lessons_replay",)
GAMES = ("arrival_compare", "talents_restart")
SOURCE_COUNT = 571
SOURCES = (
    *arrival.SOURCES,
    *(f"realm/talents/{path}" for path in (*arrival.LIBRARY, "src/data.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "lessons-reference", "talents")),
    "realm/checks/talents_restart.py", "realm/checks/talents_bench.py", "realm/app/src/study.rt",
)


def validate(run):
    return recorded.validate(run, talents_bench, MODES, METRICS, "first_talents_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# Pin the transcript bytes and outcomes independently of the build's JSON hashes.
LESSONS_OUTPUT = "34ac61191921d3123d9b9776c3964a10f633b024f87c8035fa7c643c28721709"
EXPECTED = {
    "lessons_replay": dict(
        revision=REVISION, compared=True, rows=742, uniqueRows=626, progressionRows=112, highLevelRows=630,
        roots=15, skills=15, purchases=68, edges=58, joins=5, gates=42, baseActions=12, unlockedActions=38,
        resets=4, injectedRollbacks=2,
        outcomes=dict(OK=510, NOTHING_TO_RESPEC=6, NODE_NOT_FOUND=2, ALREADY_ALLOCATED=83,
                      INSUFFICIENT_POINTS=31, PREREQUISITE_NOT_MET=61, SKILL_GATE_NOT_MET=45, INSUFFICIENT_TURNS=4),
        input_sha256="9bcbed219bd3c62f66fac1aab0a42c7271efe5f3fc6ee52037c0ec21dbd87f19",
        reference_sha256=LESSONS_OUTPUT, probe_sha256=LESSONS_OUTPUT),
    # Only the rendered replay changed when Character and Skills gained talent links.
    "arrival_compare": dict(
        arrival.EXPECTED["arrival_compare"],
        replay_sha256="00b9e5bf675d921f108b0d86eb60e653ed01f8a9e0b05250830b111c320b3515"),
    "talents_restart": dict(
        starters=15, corruptions=23, passed=["starters", "refusals", "races", "bank", "progression",
                                             "limits", "named", "tutorial", "corruptions"]),
}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    require(data.keys() == expected.keys(), f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")


def coverage_table():
    probe = EXPECTED["lessons_replay"]
    game, restart = (EXPECTED[name] for name in GAMES)
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Talent service](lessons_replay.json) | {probe['rows']} rows "
        f"({probe['progressionRows']} progression, {probe['highLevelRows']} high-level), "
        f"{probe['purchases']} nodes, {probe['joins']} joins, {probe['gates']} gates, "
        f"{probe['baseActions']} default actions, {probe['unlockedActions']} unlocked actions |",
        f"| [Creation and play](arrival_compare.json) | {game['games']} games, {game['restarts']} restarts, "
        f"{game['snapshots']} snapshots, {game['writes']} writes, {game['skills']} skills |",
        f"| [Talent restart checks](talents_restart.json) | {len(restart['passed'])} scenarios passed, "
        f"{restart['starters']} starters, {restart['corruptions']} invalid saves rejected |",
    ]


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
    lines = coverage_table()
    require(report.count(lines[0]) == 1, "missing or duplicate coverage table")
    start = report.index(lines[0])
    end = start + len(lines)
    require(report[start:end] == lines and (end == len(report) or not report[end].lstrip().startswith("|")),
            "stale coverage")


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
