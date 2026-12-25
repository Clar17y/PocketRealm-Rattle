"""Check recorded Arena rules, played challenges and timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import pvp_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures, fingerprint
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.vex.results.check import SOURCES as TRADES
from realm.wilds.results.check import exact
from realm.worldevents.results.check import SOURCES as EVENTS

PROBES, GAMES = ("pvp_replay",), ("pvp_restart",)
CONTRACT = "659e30774112f14a480203776fbc9896bf7dbf5e"
# Everything that the last release was built from.
PRIOR = tuple(dict.fromkeys((*TRADES, *EVENTS)))
ADDED = (
    *(f"realm/pvp/{path}" for path in
      (*LIBRARY, "src/fight.rt", "src/fight_tests.rt", "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt",
       "probe/proofs/Lib.antt")),
    *(f"realm/app/src/{name}.rt" for name in ("pvp_ledger", "pvp_log", "pvp_page", "pvp_store", "shared_files")),
    *(f"realm/checks/{name}" for name in ("pvp-reference.mjs", "pvp_replay.mjs", "pvp_restart.py", "pvp_bench.py")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"start": "Start of the game", "ladder": "Arena with its ladder", "history": "First page of the fight history",
         "replay": "Replay of one fight", "challenge": "Challenge"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["repeats"], bench.REPEATS, "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "group sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"members", "fights", "record_bytes", "saves_sha256", "samples_ns"}
                and digest(size["saves_sha256"]), "size shape")
        exact(size["members"], n, "members")
        # Everybody has as many fights as the record keeps for one side, and each fight has two sides.
        require(positive(size["fights"]) and size["fights"] * 2 >= bench.KEPT * n and positive(size["record_bytes"]), "a full record")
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
    # The site rooms are released together with the Arena and add their files to the same record.
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "Arena contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "pvp_replay": "7f444a3af9f9486534b84071754d0e259522845f0b19f7c2977683f45ae12819",
    "pvp_restart": "5f71b28fece71804969bfbe1a86fef1e324471c6b42bbdf14dfa21e30222d724",
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, played = (read(name, HERE) for name in (*PROBES, *GAMES))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison with the original](pvp_replay.json) | {rules['rows']:,} replies with {rules['fights']:,} fights and "
        f"{rules['rounds']:,} rounds, and {len(rules['negativeControls'])} altered replies that were refused |",
        f"| [Goods from Vex](pvp_replay.json) | {rules['traded']} of these fights, with both of his stones and both of his "
        "shields |",
        f"| [Refusals and prices](pvp_replay.json) | {rules['challenges']:,} challenges, {rules['scouts']} scoutings and "
        f"{rules['spars']} friendly fights, {rules['ladders']} ladders |",
        f"| [Private games](pvp_restart.json) | {played['decisions']} decisions, {played['fights']} of them in rounds of three "
        "challenges |",
        f"| [Interrupted saves](pvp_restart.json) | {played['stops']} states between two files, all finished |",
        f"| [Refused starts](pvp_restart.json) | {played['refusedStarts']} starts with a changed, missing or second unfinished "
        f"file, and {played['damaged']} altered folders |",
        f"| [Files replaced while the game runs](pvp_restart.json) | {played['conflicts']} cases, each of which stops the "
        "game |",
        f"| [An attack during a room](pvp_restart.json) | {played['roomRounds']} rounds by hand, with one scouting, one attack "
        "and one friendly fight in between |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    return [f"All {read('pvp_restart', HERE)['stops']} ended with the same files as an undisturbed game."]


def check_report(text, sentences):
    recorded.check_table(text.splitlines(), coverage_table(), "coverage")
    for sentence in sentences:
        require(text.count(sentence) == 1, f"stale figure: {sentence}")


def observations(build):
    recorded.observations(build, HERE, evidence)
    check_report((HERE / "REPORT.md").read_text(encoding="utf8"), statements() + figures(build))


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
