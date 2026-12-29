"""Check recorded season rules, a played season and timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import season_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures, fingerprint
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded, release
from realm.siteplay.results.check import SOURCES as PRIOR
from realm.wilds.results.check import exact

PROBES, GAMES = ("season_replay",), ("season_restart",)
CONTRACT = "067fa910c7ded06a3fd59f627b2723d06a4a175e"
RELEASE = "6063bcb2c8559f91af93088563cf8856d88c4485e85523ecac804deb738ea64b"
ADDED = (
    *(f"realm/seasons/{path}" for path in (*LIBRARY, "src/table.rt", "probe/BUILD.bazel", "probe/src/main.rt", "probe/proofs/Lib.antt")),
    *(f"realm/app/src/{name}.rt" for name in
      ("crown_page", "front_page", "realms", "season_host", "season_log", "season_page", "season_store")),
    *(f"realm/checks/{name}" for name in ("probe.mjs", "season-reference.mjs", "season_replay.mjs", "season_restart.py", "season_bench.py")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"start": "Start of the game", "seasons": "Page with all seasons", "board": "One board", "switch": "Change of the character",
         "week": "First start in a new week", "merge": "Merge of the season"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["repeats"], bench.REPEATS, "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "group sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"members", "record_bytes", "saves_sha256", "samples_ns"}
                and digest(size["saves_sha256"]) and positive(size["record_bytes"]), "size shape")
        exact(size["members"], n, "members")
        require(isinstance(size["samples_ns"], dict) and set(size["samples_ns"]) == set(MODES), "samples")
        for mode, times in size["samples_ns"].items():
            require(isinstance(times, list) and len(times) == bench.REPEATS
                    and all(positive(time) and time < 2**63 for time in times), mode)
    return run["binary_sha256"], [{k: v for k, v in size.items() if k != "samples_ns"} for size in run["sizes"]]


def table(first, repeat):
    require(validate(first) == validate(repeat), "different binary or saves on repeat")
    rows = [(f"{label}, {a['members']} members", a["samples_ns"][mode], b["samples_ns"][mode])
            for mode, label in MODES.items() for a, b in zip(first["sizes"], repeat["sizes"])]
    require(all(a != b for _, a, b in rows), "duplicate timings")
    return [*recorded.HEADING, *(recorded.row(*row) for row in rows)]


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "season contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "season_replay": "a5f43a7623ba82f1f5e20274dc0030d364b40d7154551874f9c0555e8db4308f",
    "season_restart": "ac8d1dd0ec5569dffe67d2c213dff72b9b330788baad070c26723c7c666f5a11",
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, played = (read(name, HERE) for name in (*PROBES, *GAMES))
    seen = rules["coverage"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison with the original](season_replay.json) | {rules['cases']:,} cases, and {len(rules['negativeControls'])} altered "
        "answers that were refused |",
        f"| [Weekly crowns](season_replay.json) | {seen['winnerSets']} sets of gains, {seen['cutTies']} of them with a tie that the "
        f"limit of five cuts, and {seen['weeks']} times of a week |",
        f"| [Coming home](season_replay.json) | {seen['merges']} merges, and {seen['columnLimits'] + seen['nativeLimits']} at a limit |",
        f"| [Order and places](season_replay.json) | {seen['nameOrders']} pairs of names, {seen['collectorPages']} pages of collectors "
        f"and {seen['tiers']} rewards |",
        f"| [A season played over HTTP](season_restart.json) | {played['steps']} steps of the host with {played['crowns']} crowns, "
        f"{played['merged']} merged characters and {played['seasons']} seasons |",
        f"| [Interrupted steps](season_restart.json) | {played['stops']} stops, one after each file, all finished |",
        f"| [Refused steps](season_restart.json) | {played['refusedSteps']}, each without a changed file |",
        f"| [Refused starts](season_restart.json) | {played['damaged']} folders with a changed, missing or foreign file |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    played = read("season_restart", HERE)
    return [f"All {played['stops']} interrupted steps ended with the same game state as a step without a stop, and in "
            f"{played['lostNotices']} of them the notice about the week was lost. The same stops can lose the announcement of "
            "an achievement that was already saved."]


def observations(build):
    recorded.observations(build, HERE, evidence)
    report = (HERE / "REPORT.md").read_text(encoding="utf8")
    recorded.check_report(report, coverage_table(), statements() + figures(build))
    release.tie((HERE / "release.json").read_bytes(), RELEASE, build, report)


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
