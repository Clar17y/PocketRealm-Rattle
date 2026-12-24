"""Check player-controlled hunt replays, contribution splits and local timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import tactics_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import read, require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.rotations.results.check import SOURCES as EDITOR_SOURCES
from realm.talents.results.check import EXPECTED as TALENTS
from realm.wilds.results.check import exact

PROBES = ("tactics_replay", "shares_replay")
GAMES = ("arrival_compare", "tactics_restart")
SOURCE_COUNT = 612
ADDED = (
    *(f"realm/{area}/{name}" for area in ("tactics", "shares")
      for name in (*LIBRARY, "probe/BUILD.bazel", "probe/src/main.rt")
      if name != "CONTRACT.md" or area == "tactics"),
    "realm/tactics/src/data.rt", "realm/app/src/direct.rt",
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "hunt-plans", "tactics-reference", "tactics_data")),
    "realm/checks/tactics_restart.py", "realm/checks/tactics_bench.py",
)
SOURCES = (*EDITOR_SOURCES, *ADDED)


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, bench.FIRST)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


PLANS = dict(cases=["defeat", "draw", "injured", "locked", "mixed", "named", "rat", "wolf"],
             revision=REVISION, rounds=131)
EXPECTED = {
    "tactics_replay": dict(
        revision=REVISION, compared=True, rows=2936, foes=107, intended=50, executed=50,
        consumed=[89, 122, 19, 22, 125, 245, 62, 20, 52],
        counts=dict(victories=2367, defeats=420, draws=149, rounds=41252, rngDraws=175366,
                    playerFirst=1739, enemyFirst=1197, locked=3957, pinnedFoe=197, sick=1163,
                    alternate=494, potionDefend=4635, paidAfterDeath=141, threshold=2, spell=11714,
                    heal=7118, enemyHeal=58, hot=4442, dot=540, critical=1715, mixedXp=1124,
                    threeSkills=443, injured=561),
        input_sha256="d54d5e84f3618036d226209154a412acd2bfa41ef2fc534e3ae2cf8ceed75c70",
        output_sha256="164e7f8ff203bad2268eb5baf215a875f357eaa8444fc8abd29bc19dc6c5cf99"),
    "shares_replay": dict(
        revision=REVISION, compared=True, rows=30022, originalRows=30018, localRows=4, grid=25920,
        random=4096, fallback=15, single=495, mixed=29508, topTies=3361, zeroXp=5184,
        grants=41651, zeroGrants=102,
        service_sha256="190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed",
        input_sha256="55136415dae764b74882042f014f567f7850273c9073aaa2d0b5cd8fa3b677af",
        output_sha256="0a9f95ea5c9b872501bf562c7a5635bb24fc54fded88a6655fbddeae3df1baf5",
        grants_sha256="04f4188f041e1ac67a881b765249784988db446f72fb1ddb2565e143c0ddfbd7"),
    "arrival_compare": dict(TALENTS["arrival_compare"],
        replay_sha256="fceb1a804b2ecf582b3c147af64460647ca078ddb3479d8e214fa4ba310b9b12"),
    "tactics_restart": dict(
        invalid_saves=35, passed=["legacy", "mixed", "named", "zones", "results", "boundaries"],
        plans=len(PLANS["cases"]), refused=dict(CAMPAIGN_LIMIT=1, INSUFFICIENT_TURNS=1, INVALID_MOB=1,
            IS_RECOVERING=1, OVER_ENCUMBERED=1, STALE_FORM=8, STOCK_LIMIT=1, WRONG_CHARACTER=1)),
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def coverage_table():
    battle, split = (EXPECTED[k] for k in PROBES)
    arrival, games = (EXPECTED[k] for k in GAMES)
    c = battle["counts"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Hunts](tactics_replay.json) | {battle['rows']:,} fights, {battle['foes']} foes, "
        f"{battle['executed']} actions, {c['rounds']:,} rounds and {c['rngDraws']:,} random draws |",
        f"| [Outcomes](tactics_replay.json) | {c['victories']:,} victories, {c['defeats']} defeats, "
        f"{c['draws']} draws, {c['mixedXp']:,} wins paying multiple skills |",
        f"| [Contribution split](shares_replay.json) | {split['originalRows']:,} original requests, "
        f"{split['localRows']} local input checks, {split['topTies']:,} top ties |",
        f"| [Campaign reference](hunt-plans.json) | {len(PLANS['cases'])} cases and {PLANS['rounds']} rounds |",
        f"| [Restart checks](tactics_restart.json) | {len(games['passed'])} scenarios passed, "
        f"{games['invalid_saves']} malformed saves rejected |",
        f"| [First day](arrival_compare.json) | {arrival['games']} characters, "
        f"{arrival['restarts']} restarts and {arrival['snapshots']} snapshots |",
    ]


def observations(build):
    recorded.observations(build, HERE, evidence)
    exact(read("hunt-plans", HERE), PLANS, "reference plans")
    report = (HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
    lines = coverage_table()
    require(report.count(lines[0]) == 1, "missing or duplicate coverage table")
    start = report.index(lines[0])
    require(report[start:start + len(lines)] == lines, "stale coverage")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
