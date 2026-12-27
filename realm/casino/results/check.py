"""Check recorded casino rules, goals, played rounds and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import casino_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.encounters.results.check import SOURCES as PRIOR
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.wilds.results.check import exact

PROBES = ("casino_replay", "casino_goals_replay")
# The casino added two kinds of quests, so the quests and the token shop are played again.
GAMES = ("casino_restart", "quest_restart", "token_restart")
CONTRACT = "3cc216f64da9c7f5342f89ce3454f1d8ce48f15d"
ADDED = (
    *(f"realm/casino/{path}" for path in
      (*LIBRARY, "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/app/src/casino_{name}.rt" for name in ("log", "page", "store")),
    *(f"realm/checks/{name}" for name in
      ("casino-reference.mjs", "casino_replay.mjs", "casino-goals-reference.mjs", "casino_goals_replay.mjs",
       "casino_restart.py", "casino_bench.py")),
    # The game uses the proved wheel for the first time.
    *(f"roulette/{path}" for path in (*LIBRARY, "game.mjs")),
)
SOURCES = (*PRIOR, *ADDED)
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
    # The areas released together add their files to the same record, so it may hold more than these.
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "casino contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "casino_replay": "f29066e7b67587359fc6b255c9bc0a1bbcf55d75b78677f2c3be31d0110c643c",
    "casino_goals_replay": "598cfc6bc37ce4cb7f3b55d87c869c634bfee1010a8d768f6699a41304389a60",
    "casino_restart": "cfc3d00055b697fab121a6f0f5885020969426fc80917919ce2071e12e544b27",
    "quest_restart": "b710de121c019d7a3dd3a4c51b66614758ad3972bdf0b3a9348634adf618ef82",
    "token_restart": "c0d179f8621d5ccba0e8c7c23e4931ecb19608246ada2a157947806d123caef0",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, goals, played, quests, tokens = (read(name, HERE) for name in (*PROBES, *GAMES))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison with the original](casino_replay.json) | {rules['rows']:,} replies, {rules['places']} places, "
        f"{rules['payments']:,} payments, {rules['rounds']} paid rounds and {len(rules['negativeControls'])} altered "
        "replies that were refused |",
        f"| [Goals and rankings](casino_goals_replay.json) | {goals['exchanges']} exchanges, {goals['bets']} bets, "
        f"{goals['payments'] + goals['emptyPayments']} payments, {goals['boards'] + goals['exactBoards']:,} reads of a ranking "
        f"and {len(goals['negativeControls'])} altered replies that were refused |",
        f"| [Every button](casino_restart.json) | {played['places']} places played over HTTP, with payment, history "
        "and balance as the button says |",
        f"| [Chips and waiting](casino_restart.json) | {played['tableViews']} pages of three players at 8 moments, with the chips of "
        "all saved bets and the time until the page loads again |",
        f"| [Before the wheel stops](casino_restart.json) | {played['comparedReplies']} replies compared between two "
        "games with different numbers |",
        f"| [Bets at the size limit](casino_restart.json) | {played['attemptsAtTheLimit']} refused attempts at a new round, and "
        "equal replies for a short and a long word |",
        f"| [Clock set back](casino_restart.json) | {played['clockSteps']} earlier times after the number was shown, "
        "no bet accepted |",
        f"| [Interrupted saves](casino_restart.json) | {played['interruptedPayments']} states of the payments and "
        f"{played['interruptedOpenings']} of an opened round, {played['lostReplies']} lost reply and "
        f"{played['races']} race |",
        f"| [Full save files](casino_restart.json) | {played['fullSaves']} files without room for the payment. One drops its "
        "empty sites, two wait for room |",
        f"| [Damaged files](casino_restart.json) | {played['damaged']} altered folders, all refused |",
        f"| [Real clock](casino_restart.json) | {played['liveRounds']} round that is paid without a request |",
        f"| [Goals and a quest in play](casino_restart.json) | {played['exchangeDays']} days of exchanges, 7 of the 10 goals, "
        "one quest and one goal that a payment unlocked |",
        f"| [Quests from the larger pool](quest_restart.json) | {len(quests['campaigns'])} campaigns, and "
        f"[{len(tokens['campaigns'])} of the token shop](token_restart.json) |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    rules, goals, played = (read(name, HERE) for name in (*PROBES, "casino_restart"))
    return [f"**All {played['comparedReplies']} replies were the same in both games**",
            f"The game refused {played['damaged']} altered folders",
            f"All {goals['rows']:,} replies agree. In {goals['exactBoards']} of them the sums are too large",
            f"The original never pays {rules['lostStakes']} of the bets in the first comparison",
            f"exchanges turns on {played['exchangeDays']} days",
            f"happened {rules['lateBets']} times in the comparison"]


def figures(build):
    """The numbers of the build record that the report states in a sentence."""
    trial, final, full = *build["successful_builds"][-2:], build["verification"]
    link = lambda name, run: f"[{name}](https://github.com/Clar17y/PocketRealm-Rattle/tree/{run['revision']})"
    same = trial["revision"] == final["revision"]
    shown = "each" if build["added_witnesses"] == build["added_faults"] else f"{build['added_witnesses']} of them"
    second = "A second build of the same revision" if same else f"Building the {link('measured revision', final)}"
    return [
        f"All {build['added_faults']} new deliberate faults were refused, {shown} with",
        f"Building the {link('measured revision' if same else 'game', trial)} and its tests took {trial['wall_s']:,.2f} seconds with the "
        f"existing compiler and cache and reached {trial['peak_kib']:,} KiB.",
        f"{second} took {final['wall_s']:,.2f} seconds",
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
