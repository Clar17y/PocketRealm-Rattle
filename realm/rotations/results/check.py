"""Check pinned template decisions, save lifecycle and editor timings offline."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import rotations_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import require
from realm.results import recorded
from realm.rooms.results.check import REVISION
from realm.talents.results.check import SOURCES as TALENT_SOURCES
from realm.wilds.results.check import exact

PROBES = ("choice_replay",)
GAMES = ("rotations_restart",)
SOURCE_COUNT = 588
ADDED = (
    *(f"realm/rotations/{path}" for path in (*LIBRARY, "src/data.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "choice-reference", "rotations")),
    "realm/checks/rotations_restart.py", "realm/checks/rotations_bench.py",
    *(f"realm/app/src/{name}.rt" for name in ("playbook", "template_form", "templates_page")),
)
SOURCES = (*TALENT_SOURCES, *ADDED)


# The forms of the measured game did not name the prices yet.
EARLIER = {
    "c89df48a1b1413b985675849ed2fb62dff758086a78107a26eae64f8364347e1":
        dict(requests_sha256="9d9e4e2dee23b8c0af67a27f878308fbc47e4e1a3a2fbd651a2a8ac21f737c0e")}


def validate(run):
    return recorded.validate(run, bench, bench.MODES, bench.METRICS, "first_templates_ns", EARLIER)


def table(first, repeat):
    return recorded.table(first, repeat, validate, bench.MODES, bench.METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


EXPECTED = {
    "choice_replay": dict(
        revision=REVISION, compared=True, rows=2749,
        operations=dict(choose=2312, validate=401, create=33, remove=3),
        errors=dict(EMPTY_TEMPLATE=2, UNKNOWN_ACTION=3, ACTION_UNAVAILABLE=156, NOT_FOUND=1,
                    ACTIVE_TEMPLATE=1, TEMPLATE_LIMIT=9),
        actions=50, defaults=12, potions=6, unlocks=38,
        branches=dict(resource_below=[593, 587], resource_above=[99, 45],
                      has_buff=[48, 12], has_debuff=[20, 40], no_buff=[12, 48], no_debuff=[40, 20],
                      any_debuff=[36, 24], any_magic_dot=[48, 12]),
        exhaustion=dict(stamina=267, invalid_action=398, mana=160, stamina_and_mana=14),
        pinned=149, alternates=632, wrapped=438,
        input_sha256="ec9df17b24895eb4465edb67e65cca85b223106105457c3acc94da5a621113e0",
        output_sha256="ef46e901adfc0b83138163ef858bd7411f2282b9e3b21fe2c953e2102dc21fe1"),
    "rotations_restart": dict(
        passed=["journey", "refusals", "boundaries", "limits", "races", "named", "tutorial", "integrity"],
        root_corruptions=39, named_corruptions=39),
}


def coverage_table():
    probe, campaigns = EXPECTED["choice_replay"], EXPECTED["rotations_restart"]
    op = probe["operations"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original service and resolver](choice_replay.json) | {probe['rows']:,} rows, "
        f"{op['choose']:,} choices, {op['validate']} validations, {op['create']} creation requests, {op['remove']} deletion requests |",
        f"| [Choice branches](choice_replay.json) | {probe['actions']} actions, {len(probe['branches'])} conditions, "
        f"{probe['pinned']} pinned, {probe['alternates']} affordable alternatives, {probe['wrapped']} wrapped indexes |",
        f"| [Restart checks](rotations_restart.json) | {len(campaigns['passed'])} scenarios passed, "
        f"{campaigns['root_corruptions']} original and {campaigns['named_corruptions']} named corruptions rejected |",
    ]


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    exact(data, EXPECTED[name], name)


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
    lines = coverage_table()
    require(report.count(lines[0]) == 1, "missing or duplicate coverage table")
    start = report.index(lines[0])
    require(report[start:start + len(lines)] == lines, "stale coverage")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
