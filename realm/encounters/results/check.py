"""Check recorded world boss rules, party fights, stress runs and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import boss_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.standings.results.check import EXPECTED as PRIOR_CASES, SOURCES as PRIOR
from realm.wilds.results.check import exact

PROBES = ("encounter_replay", "bossfight_replay", "bossloot_replay")
GAMES = ("arrival_compare", "boss_restart", "boss_stress")
SOURCE_COUNT = 864
CONTRACT = "f9d4274147a8a63f0e5c958cfb019d038132fe1c"
ADDED = (
    "realm/encounters/CONTRACT.md",
    *(f"realm/{area}/{path}" for area in ("encounters", "bossfight", "bossloot")
      for path in (*LIBRARY[1:], "probe/BUILD.bazel", "probe/src/main.rt", "probe/proofs/Lib.antt")),
    *(f"realm/app/src/{name}.rt" for name in ("bosses", "boss_log", "boss_page", "boss_store", "reader")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "bossfight-reference", "bossloot-reference", "boss-world")),
    *(f"realm/checks/{name}.py" for name in ("boss_bench", "boss_restart", "boss_saves", "boss_stress")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"page": "Page with ten rounds", "signup": "Paid sign-up", "round": "Start that plays a round",
         "idle_start": "Start with nothing due"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "rounds_shown", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact([run["repeats"], run["rounds_shown"]], [bench.REPEATS, bench.SHOWN], "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "party sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"fighters", "saves_sha256", "counts", "samples_ns"}
                and digest(size["saves_sha256"]), "size shape")
        # In each repeat every fighter opens the page and signs up once, and the game starts twice.
        counts = dict.fromkeys(MODES, bench.REPEATS) | dict.fromkeys(("page", "signup"), bench.REPEATS * n)
        exact([size["fighters"], size["counts"]], [n, counts], "sample counts")
        require(isinstance(size["samples_ns"], dict) and set(size["samples_ns"]) == set(MODES), "samples")
        for mode, times in size["samples_ns"].items():
            require(isinstance(times, list) and len(times) == counts[mode]
                    and all(positive(time) and time < 2**63 for time in times), mode)
    return run["binary_sha256"], [size["saves_sha256"] for size in run["sizes"]]


def table(first, repeat):
    require(validate(first) == validate(repeat), "different binary or saves on repeat")
    require(all(a["samples_ns"][mode] != b["samples_ns"][mode]
                for a, b in zip(first["sizes"], repeat["sizes"]) for mode in MODES), "duplicate timings")
    return [*recorded.HEADING, *(
        recorded.row(f"{label}, {a['fighters']} fighter{'s' * (a['fighters'] > 1)}",
                     a["samples_ns"][mode], b["samples_ns"][mode])
        for mode, label in MODES.items() for a, b in zip(first["sizes"], repeat["sizes"]))]


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "world boss contract")
        exact(build["verification"]["binary_sha256"], build["binary_sha256"], "program of the full verification")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "encounter_replay": "87c7ea86a4c5cf0ab7dfd7129d2352d97008b3e5567c1a45893e737e2404afb9",
    "bossfight_replay": "875b06c8181147695f07325866537821afe5a4b84be372e533c17c5cb7777d5c",
    "bossloot_replay": "0d48d9f6e4305ca996a03d83fd4a7b8f1657dba7df110691cae40da8496a102e",
    "arrival_compare": "ecb46eef67e3745b20f3d124697dc605b37d1a958ed6d120cc4449c3e1a38d2f",
    "boss_restart": "956f6fb55321d22554e9c481adbca7d94239783e9c0133e2fa96e514dded3c05",
    "boss_stress": "989dccd7aa0c020141c9f8f228833790d6c35b1fb2f17c0f918aa71395396314",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, rounds, loot, fights, stress, arrival = (
        read(name, HERE) for name in (*PROBES, "boss_restart", "boss_stress", "arrival_compare"))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Clock, sign-up and outcome](encounter_replay.json) | {rules['rows']} rows including {rules['refused']} "
        f"refusals, {len(rules['negativeControls'])} negative controls |",
        f"| [Rounds](bossfight_replay.json) | {rounds['rows']} rounds with {rounds['members']:,} turns of members, all "
        f"{rounds['actionsExecuted']} template actions, {rounds['refusals']} refusals, {rounds['controls']} negative "
        "controls |",
        f"| [Rewards](bossloot_replay.json) | {loot['rows']:,} fights with {loot['members']:,} members, "
        f"{loot['lessons']} recipes learned, {loot['refusals']} refusals, {len(loot['controls'])} negative "
        "controls |",
        f"| [Private parties](boss_restart.json) | {fights['parties']} parties, {fights['decisions']} saved decisions "
        f"with {fights['rounds']} rounds and {fights['wins']} victories |",
        f"| [Interrupted saves](boss_restart.json) | {fights['interruptions']} stops before, between and after the "
        "files of a decision |",
        f"| [Damaged files](boss_restart.json) | {sum(fights['refused'].values()):,} sets of files in "
        f"{len(fights['refused'])} groups, all refused |",
        f"| [Many at once](boss_stress.json) | {stress['storms']} storms of requests from {stress['fighters']} players "
        f"and at least {stress['kills_between_files']} forced stops between two files |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, {arrival['restarts']} restarts "
        f"and {arrival['snapshots']} saved snapshots |",
    ]


def figures(build):
    """The recorded numbers that the report states in a sentence instead of a table."""
    trial, final, full = *build["successful_builds"][-2:], build["verification"]
    fights, stress = (read(name, HERE) for name in ("boss_restart", "boss_stress"))
    first, tree = fights["first_fight"], "https://github.com/Clar17y/PocketRealm-Rattle/tree/"
    return [
        f"Together they needed {first['rounds']} rounds to bring down the Alpha Wolf, and {first['minutes']} minutes "
        "passed between its arrival and the last blow.",
        f"fought in every round and paid {first['turns']:,} turns",
        f"{fights['interruptions']} times in all",
        f"at least {stress['kills_between_files']} kills",
        f"{sum(fights['refused'].values()):,} sets of damaged or mismatched files",
        f"{('No', 'One', 'Two', 'Three', 'Four', 'Five')[fights['private']]} pairs of games differ only in",
        f"All {build['added_faults']} new deliberate faults were refused, {build['added_witnesses']} of them with",
        f"Building the [game]({tree}{trial['revision']}) and its tests took {trial['wall_s']:,.2f} seconds with the "
        f"existing compiler and cache and reached {trial['peak_kib']:,} KiB.",
        f"Building the [measured revision]({tree}{final['revision']}) took {final['wall_s']:,.2f} seconds",
        f"All {build['native_tests']} tests across {build['native_targets']} targets passed, "
        f"including {build['app_tests']} application tests.",
        f"the {build['binary_bytes']:,}-byte binary",
        f"binds {build['source_count']} inputs",
        f"into {full['parts']} parts",
        f"They finished in {full['wall_s']:,.2f} seconds. Added together, the parts ran for {full['total_s']:,.2f} seconds. "
        f"The largest process reached {full['peak_kib']:,} KiB. Together they rejected all {full['faults_refused']} deliberate",
    ]


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8")
    recorded.check_table(report.splitlines(), coverage_table(), "coverage")
    for figure in figures(build):
        require(report.count(figure) == 1, f"stale figure: {figure}")


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
