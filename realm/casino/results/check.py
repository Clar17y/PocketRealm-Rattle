"""Check recorded casino rules, played rounds and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import casino_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
# The area that was released before this one.
from realm.standings.results.check import SOURCES as PRIOR
from realm.wilds.results.check import exact

PROBES = ("casino_replay",)
GAMES = ("arrival_compare", "casino_restart")
CONTRACT = "05d1b1a5777936a357c532ab4f938856de86edfe"
ADDED = (
    *(f"realm/casino/{path}" for path in
      (*LIBRARY, "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/app/src/casino_{name}.rt" for name in ("log", "page", "store")),
    *(f"realm/checks/{name}" for name in
      ("casino-reference.mjs", "casino_replay.mjs", "casino_restart.py", "casino_bench.py")),
    # The game uses the proved wheel for the first time.
    *(f"roulette/{path}" for path in (*LIBRARY, "game.mjs")),
)
SOURCES = (*PRIOR, *ADDED)
SOURCE_COUNT = len(SOURCES)
MODES = {"page": "Page of a full table", "bet": "Bet in a running round", "opening": "Bet that opens a round",
         "payment": "Start that pays everybody", "idle_start": "Start with nothing due"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["repeats"], bench.REPEATS, "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "group sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"players", "saves_sha256", "counts", "samples_ns"}
                and digest(size["saves_sha256"]), "size shape")
        # In each repeat every player opens the page and bets once. The rest happens once.
        counts = dict.fromkeys(MODES, bench.REPEATS) | dict.fromkeys(("page", "bet"), bench.REPEATS * n)
        exact([size["players"], size["counts"]], [n, counts], "sample counts")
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
        recorded.row(f"{label}, {a['players']} players", a["samples_ns"][mode], b["samples_ns"][mode])
        for mode, label in MODES.items() for a, b in zip(first["sizes"], repeat["sizes"]))]


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "casino contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "casino_replay": "f29066e7b67587359fc6b255c9bc0a1bbcf55d75b78677f2c3be31d0110c643c",
    "arrival_compare": "ecb46eef67e3745b20f3d124697dc605b37d1a958ed6d120cc4449c3e1a38d2f",
    "casino_restart": "5e68e69c5889925b726584fb8d094abb4c0a095685eb35cf3e0bdf7562fbea6a",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, played, arrival = (read(name, HERE) for name in ("casino_replay", "casino_restart", "arrival_compare"))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison with the original](casino_replay.json) | {rules['rows']:,} replies, {rules['places']} places, "
        f"{rules['payments']:,} payments, {rules['rounds']} paid rounds and {len(rules['negativeControls'])} altered "
        "replies that were refused |",
        f"| [Every button](casino_restart.json) | {played['places']} places played over HTTP, with payment, history "
        "and balance as the button says |",
        f"| [Before the wheel stops](casino_restart.json) | {played['comparedReplies']} replies compared between two "
        "games with different numbers |",
        f"| [Interrupted saves](casino_restart.json) | {played['interruptedPayments']} states of the payments and "
        f"{played['interruptedOpenings']} of an opened round, {played['lostReplies']} lost reply and "
        f"{played['races']} race |",
        f"| [Full save files](casino_restart.json) | {played['fullSaves']} files without room for the payment. One drops its "
        "empty sites, the other waits for room |",
        f"| [Damaged files](casino_restart.json) | {played['damaged']} altered folders, all refused |",
        f"| [Real clock](casino_restart.json) | {played['liveRounds']} round that is paid without a request |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, {arrival['restarts']} restarts "
        f"and {arrival['snapshots']} saved snapshots |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    played = read("casino_restart", HERE)
    return [f"**All {played['comparedReplies']} replies were the same in both games**",
            f"The game refused {played['damaged']} altered folders"]


def figures(build):
    """The numbers of the build record that the report states in a sentence."""
    trial, final, full = *build["successful_builds"][-2:], build["verification"]
    tree = "https://github.com/Clar17y/PocketRealm-Rattle/tree/"
    return [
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


def check_report(text, sentences):
    recorded.check_table(text.splitlines(), coverage_table(), "coverage")
    for sentence in sentences:
        require(text.count(sentence) == 1, f"stale figure: {sentence}")


def observations(build):
    recorded.observations(build, HERE, evidence)
    check_report((HERE / "REPORT.md").read_text(encoding="utf8"), statements() + figures(build))


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
