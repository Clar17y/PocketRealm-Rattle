"""Check recorded expedition rules, the expeditions of private games and their timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import raid_bench as bench
import raid_campaign as campaign
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures, fingerprint
from realm.field.results.check import digest, positive, read, require
from realm.guilds.results.check import SOURCES as PRIOR
from realm.results import recorded
from realm.wilds.results.check import exact

PROBES, GAMES = ("raid_replay", "raidfight_replay"), ("raid_restart", "raid_campaign")
CONTRACT = "2c02fcd26f03537a8f288d82bb0bd4bfea1bb7d9"
CRATE = (*LIBRARY[1:], "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt", "probe/proofs/Lib.antt")
ADDED = (
    "realm/raids/CONTRACT.md", "realm/raidfight/src/data.rt",
    *(f"realm/{area}/{path}" for area in ("raids", "raidfight") for path in CRATE),
    *(f"realm/app/src/{name}.rt" for name in ("expeditions", "raid_hall", "raid_log", "raid_page", "raid_store")),
    *(f"realm/checks/{name}.mjs" for name in
      (*PROBES, "raid-reference", "raidfight-reference", "raidfight-themes", "raidfight_data", "raid-world", "raid_art")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "raid_bench")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"start": "Start of the game", "page": "Page of an expedition", "signup": "Paid sign-up", "round": "Next round",
         "log": "Ten rounds of an earlier attempt", "recall": "Calling everybody back"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["repeats"], bench.REPEATS, "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "party sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"members", "record_bytes", "saves_sha256", "counts", "samples_ns"}
                and digest(size["saves_sha256"]) and positive(size["record_bytes"]), "size shape")
        # In each repeat every member opens the page and signs up once. The rest happens once.
        counts = dict.fromkeys(MODES, bench.REPEATS) | dict.fromkeys(("page", "signup"), bench.REPEATS * n)
        exact([size["members"], size["counts"]], [n, counts], "sample counts")
        require(isinstance(size["samples_ns"], dict) and set(size["samples_ns"]) == set(MODES), "samples")
        for mode, times in size["samples_ns"].items():
            require(isinstance(times, list) and len(times) == counts[mode]
                    and all(positive(time) and time < 2**63 for time in times), mode)
    return run["binary_sha256"], [(size["record_bytes"], size["saves_sha256"]) for size in run["sizes"]]


def table(first, repeat):
    require(validate(first) == validate(repeat), "different binary or saves on repeat")
    rows = [(f"{label}, {a['members']} members", a["samples_ns"][mode], b["samples_ns"][mode])
            for mode, label in MODES.items() for a, b in zip(first["sizes"], repeat["sizes"])]
    require(all(a != b for _, a, b in rows), "duplicate timings")
    return [*recorded.HEADING, *(recorded.row(*row) for row in rows)]


def verify_build(build, verify_sources=False):
    # The guilds are released together with their expeditions and add their files to the same record.
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "expedition contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "raid_replay": "d2a46b4e3f60ca2889e0da531b2f8f7e0351f3af892e7dd5c9ce10bc0546510e",
    "raidfight_replay": "959f27ca749ed9257b2aef63eb6ec57a95955463b502fd019483fcab55ef3c6e",
    "raid_restart": "8dfab6cbd3dad615012cfc4a4f91bd5d2e11739c9168de43b03c21a5abedda0b",
    "raid_campaign": "0f0ba263b60c78056e6948645e504edf08702f12241edc6a40ee8ec379eb6f8d",
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def total(counts, kind):
    """How often something of this kind happened, and in how many different ways."""
    found = [n for name, n in counts.items() if name.startswith(kind + " ")]
    return sum(found), len(found)


def coverage_table():
    rules, rounds, game, whole = (read(name, HERE) for name in (*PROBES, *GAMES))
    (ended, _), (refused, reasons), (moves, _) = (total(whole, kind) for kind in ("ended", "refused", "guild"))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Decisions and rooms](raid_replay.json) | {rules['rows']:,} rows, of which {rules['REST']:,} are amounts regained at rest and "
        f"{rules['ROOMS']:,} are layouts. The others are launch, sign-up, orders, clocks, wipes, tokens and prices |",
        f"| [Rounds](raidfight_replay.json) | {rounds['cases']:,} cases with {rounds['rounds']:,} rounds, {rounds['members']:,} "
        f"members and {rounds['lines']:,} log lines |",
        f"| [Changed answers](raidfight_replay.json) | {rounds['changed_words']:,} single changed words, all noticed |",
        f"| [Whole expeditions](raid_campaign.json) | {whole['accepted launch']} expeditions of two guilds, {ended} of them until "
        f"their end, with {whole['rounds']} rounds in all, compared {whole['compared']} times with the tables of the original "
        "services |",
        f"| [Members on the move](raid_campaign.json) | {moves} times somebody left, joined or got another rank, or a guild was "
        "disbanded |",
        f"| [Refused orders](raid_campaign.json) | {refused} orders for {reasons} reasons, the same as in the original |",
        f"| [Interrupted orders](raid_campaign.json) | {whole['interruptions']} starts from before, between and after the files "
        "of a decision |",
        f"| [Changed records](raid_campaign.json) | {whole['changed bits']} single changed bits, all noticed |",
        f"| [Combat kits](raid_campaign.json) | {whole['kit controls']} invalid kit flags, all rejected |",
        f"| [Action names](raid_campaign.json) | {whole['keys']} action labels given their usual names before comparison |",
        f"| [Private games](raid_restart.json) | Pages, pictures, refusals and the shop, and {game['recoveries']} interrupted "
        "decisions, the last one a recall |",
        f"| [Locked orders](raid_restart.json) | {game['locked']} orders outside a running expedition, all refused to its members |",
        f"| [Damaged files](raid_restart.json) | {game['damaged']} sets of damaged or foreign files, all refused |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    whole = read("raid_campaign", HERE)
    ends = {name.removeprefix("ended by "): n for name, n in whole.items() if name.startswith("ended by ")}
    return [f"{ends['victory']} ended with a victory, {ends['third wipe']} with a third wipe, {ends['recall']} because an officer "
            f"called them back and {ends['too few members']} for lack of members."]


def observations(build):
    recorded.observations(build, HERE, evidence)
    recorded.check_report((HERE / "REPORT.md").read_text(encoding="utf8"), coverage_table(), statements() + figures(build))


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
