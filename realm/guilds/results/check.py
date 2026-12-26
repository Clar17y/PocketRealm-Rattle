"""Check recorded guild rules, the private games of a guild and their timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import guild_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures, fingerprint
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.siteplay.results.check import SOURCES as PRIOR
from realm.wilds.results.check import exact

PROBES = ("guild_replay", "guildworks_replay", "guildhall_replay", "guild_fight_replay", "guild_gather_replay")
GAMES = ("guild_restart", "guild_stress")
CONTRACT = "56bb0e1309042c0b6a4dc3c0373355682dfddb78"
BUILD, CRATE, TESTS, PROOFS, SPECS = LIBRARY[1:]
PROBE = ("probe/BUILD.bazel", "probe/src/main.rt")
ADDED = (
    *(f"realm/guilds/{path}" for path in (*LIBRARY, *PROBE)),
    *(f"realm/guildworks/{path}" for path in (*LIBRARY[1:], *PROBE, "proofs/Invariants.antt", "probe/proofs/Lib.antt")),
    # The state of all guilds has no rules of its own to state.
    *(f"realm/guildhall/{path}" for path in (BUILD, CRATE, TESTS, PROOFS, *PROBE, "src/ledger.rt", "src/words.rt",
                                            "probe/proofs/Lib.antt")),
    *(f"realm/app/src/{name}.rt" for name in ("guild", "guild_log", "guild_page", "guild_store")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "guild-reference")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "guild_bench")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"page": "Guild page", "trip": "Gathering trip with tax", "plain_trip": "Same trip without a guild",
         "decision": "Promotion that stores everybody's trip", "start": "Start with a trip of every member",
         "plain_start": "Start without a guild"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["repeats"], bench.REPEATS, "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "guild sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"members", "saves_sha256", "counts", "samples_ns"}
                and digest(size["saves_sha256"]), "size shape")
        # In each repeat every member opens the page and makes both trips once. The rest happens once.
        counts = dict.fromkeys(MODES, bench.REPEATS) | dict.fromkeys(("page", "trip", "plain_trip"), bench.REPEATS * n)
        exact([size["members"], size["counts"]], [n, counts], "sample counts")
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
        recorded.row(f"{label}, {a['members']} members", a["samples_ns"][mode], b["samples_ns"][mode])
        for mode, label in MODES.items() for a, b in zip(first["sizes"], repeat["sizes"]))]


def verify_build(build, verify_sources=False):
    # The areas released together add their files to the same record, so it may hold more than these.
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "guild contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "guild_replay": "c42165464dfef0e80f1e3afcf5228ffe13b6d335aaa0a7d9ad24e7b50b7161aa",
    "guildworks_replay": "5a8b9cd9425bb5d2da48397f079ee24b906539aa5156527aeac348dc4a968652",
    "guildhall_replay": "4f32ced8935d609d29b0df1bf7a20513d2576c13b94ba1380fb5aa00426e3fa6",
    "guild_fight_replay": "384fd2b8ef50f96f00a7379b41a5da67493820caf27670a5845e3cf95fed4a8c",
    "guild_gather_replay": "781b6b48e70986cced32d1d6edef1ddef584eeedb64005b875d6d38fcddc89e1",
    "guild_restart": "94506a340289a69e11b0623796f8b40ded69e5e11ceb8f51d5881b5b4abf4623",
    "guild_stress": "a9516327f51574377916430f494ee99c67a6ac37c37073fbbc992efff9ea3922",
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def acts(coverage):
    """How many acts the original allowed and how many it refused."""
    done, refused = (sum(n for name, n in coverage.items() if name.removesuffix(" refused").isupper()
                         and name.endswith("refused") == no) for no in (False, True))
    return done, refused


def coverage_table():
    rules, money, whole, fights, trips, played, storms = (read(name, HERE) for name in (*PROBES, *GAMES))
    calls, groups = money["coverage"], whole["coverage"]
    done, refused = acts(groups)
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Members and rights](guild_replay.json) | {rules['rows']:,} calls for {len(rules['coverage'])} kinds of acts, "
        f"{rules['coverage']['FOUND']:,} of them to found a guild |",
        f"| [Tax and prices](guildworks_replay.json) | {calls['TAX'] + calls['RAISE'] + calls['LOWER']:,} results of the "
        "three formulas at every rate |",
        f"| [Levels, upgrades, contracts and projects](guildworks_replay.json) | {calls['NEED']:,} levels, "
        f"{calls['BUY']:,} orders of an upgrade, {calls['BONUS']:,} bonuses, {calls['WEEK']:,} weekly draws and "
        f"{calls['START'] + calls['FUND'] + calls['ENDOW'] + calls['SUPPLY']:,} steps of projects |",
        f"| [Whole groups](guildhall_replay.json) | {done:,} acts and {refused:,} refusals. After each one we compare all "
        "guilds, members, requests and new lines of the history |",
        f"| [Rankings](guildhall_replay.json) | {groups['lists']:,} lists for groups with up to 64 guilds, "
        f"{groups['tied lists']} of them with equal guilds and {groups['cut lists']} with more than 25 |",
        f"| [Fights with bonuses](guild_fight_replay.json) | {fights['rows']:,} fights against {fights['foes']} enemies with "
        f"{fights['shares']} strengths of bonus damage and defence |",
        f"| [Gathering with tax and bonuses](guild_gather_replay.json) | {trips['rows']:,} orders at {trips['nodes']} kinds "
        f"of places with {len(trips['taxes'])} tax rates and {trips['events']} zone events |",
        f"| [Private games](guild_restart.json) | {played['campaigns']} campaigns, most of them with a restart, {played['races']} race of "
        f"two decisions, {played['lostReplies']} lost reply and {played['conflicts']} files replaced by somebody else |",
        f"| [Refusals](guild_restart.json) | {played['refusals']} named ones, many of them for forms that no page "
        "offers, among them every reason of the guild pages |",
        f"| [Damaged files](guild_restart.json) | {played['damaged']} altered guild files, all refused |",
        f"| [Many at once](guild_stress.json) | {storms['storms']} storms of requests from {storms['members']} members and at "
        f"least {storms['kills_between_files']} forced stops between two files |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    rules, money, whole, played = (read(name, HERE) for name in (*PROBES[:3], "guild_restart"))
    controls = sum(len(report["negativeControls"]) for report in (rules, money, whole))
    groups = whole["coverage"]
    return [f"The game does not start with {played['parted']} combinations of files from different moments",
            f"In {controls} places we changed an expected answer on purpose, and the three comparisons of the guild rules reported each one.",
            f"including {groups['TEACH']} awards of a guild expedition",
            f"only {groups['DEMOTE']} demotion, {groups['CHANGE']} change of specialization, {groups['REMOVE']} removals and "
            f"{groups['HAND']} handovers were accepted"]


def observations(build):
    recorded.observations(build, HERE, evidence)
    recorded.check_report((HERE / "REPORT.md").read_text(encoding="utf8"), coverage_table(), statements() + figures(build))


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
