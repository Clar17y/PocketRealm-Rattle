"""Check recorded account rules, private games with passwords and sign-in timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import account_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import SOURCES as CASINO
from realm.encounters.results.check import SOURCES as BOSSES
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.wilds.results.check import exact

PROBES = ("account_replay", "digest_replay")
GAMES = ("account_restart", "arrival_compare")
CONTRACT = "49489b10b164693cbded4521a47b7b3ccc8750b6"
# Both areas are part of the measured game, in whichever order they were released.
PRIOR = tuple(dict.fromkeys((*BOSSES, *CASINO)))
ADDED = (
    *(f"realm/{area}/{path}" for area in ("accounts", "digest") for path in
      (*LIBRARY[1:], "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt", "probe/proofs/Lib.antt")),
    "realm/accounts/CONTRACT.md", "realm/accounts/src/common.rt",
    "realm/digest/proofs/Blocks.antt", "realm/digest/proofs/Vectors.antt",
    *(f"realm/app/src/{name}.rt" for name in ("account_page", "account_store", "settings", "sign_in")),
    *(f"realm/checks/{name}" for name in ("account-reference.mjs", "account_replay.mjs", "digest_replay.mjs",
                                         "account_restart.py", "account_bench.py", "entrance.py")),
)
SOURCES = (*PRIOR, *ADDED)
SOURCE_COUNT = len(SOURCES)
MODES = {"create": "Create an account", "sign_in": "Sign in", "wrong": "Wrong password", "unknown": "Unknown name",
         "page": "Page of a signed-in player"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "rounds", "groups", "members", "samples_ns"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact([run["rounds"], run["groups"], run["members"]], [bench.ROUNDS, bench.GROUPS, len(bench.NAMES)], "workload")
    require(isinstance(run["samples_ns"], dict) and set(run["samples_ns"]) == set(MODES), "samples")
    for mode, times in run["samples_ns"].items():
        # Every member does everything once and opens the page several times.
        count = bench.GROUPS * len(bench.NAMES) * (bench.PAGES if mode == "page" else 1)
        require(isinstance(times, list) and len(times) == count
                and all(positive(time) and time < 2**63 for time in times), mode)
    return run["binary_sha256"]


def table(first, repeat):
    require(validate(first) == validate(repeat), "different binary on repeat")
    require(all(first["samples_ns"][mode] != repeat["samples_ns"][mode] for mode in MODES), "duplicate timings")
    return [*recorded.HEADING, *(recorded.row(label, first["samples_ns"][mode], repeat["samples_ns"][mode])
                                 for mode, label in MODES.items())]


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "account contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "account_replay": "62ce3e735531d31db08d479f9d50274b635fdd4967d641e3f2bb1fdc63cd6619",
    "digest_replay": "9acf05306761a565aa9304d630d7b2443cd7f06545d03b5090a0fe091d69e409",
    "account_restart": "eb4400c6250cf33ecfd3392e34bd9c0e7b399e8e75acefb53366bf051bea91e4",
    "arrival_compare": "cfe3c16199271b2ce8def0fea71eb09ae1677dfb89ca225d119d3f1422918422",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, hashes, played, arrival = (read(name, HERE) for name in (*PROBES, *GAMES))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Passwords](account_replay.json) | {rules['passwords']:,}, among them all 838 common ones in several "
        "spellings and both limits of the length |",
        f"| [Attempt windows](account_replay.json) | {rules['attemptWindows'] + rules['recoveryWindows']} sequences, "
        f"{rules['recoveryWindows']} of them through the original's own counter |",
        f"| [Sign-ins](account_replay.json) | {rules['signIns']} histories of 30 attempts and all {rules['entries']} "
        "combinations of account, lock and password |",
        f"| [Recovery codes](account_replay.json) | {rules['codes']} histories through the original's token code, with "
        "the last valid millisecond |",
        f"| [Sessions](account_replay.json) | {rules['sessions']} ages and pauses on both sides of the two limits |",
        f"| [Settings](account_replay.json) | {rules['settings']:,} values through the original's settings route, and "
        "its database defaults |",
        f"| [Warnings](account_replay.json) | All {rules['rarities']} pairs of rarity and threshold, and "
        f"{rules['health']:,} pairs of current and maximum health up to 1,037 |",
        f"| [Quick rest](account_replay.json) | {rules['rests']:,} calls of the original's button |",
        f"| [Hash functions](digest_replay.json) | {hashes['rows']:,} rows against OpenSSL, among them "
        f"{hashes['published']} published vectors and one password with a million rounds |",
        f"| [Private games](account_restart.json) | At least {played['replies']} replies and {played['saves']} copies "
        "of save files searched for every password, code and cookie |",
        f"| [Damaged files](account_restart.json) | {played['damagedFiles']} altered account files, all refused |",
        f"| [Interrupted writes](account_restart.json) | {played['crashMoments']} moments, before and after the new "
        "account file replaced the old one |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, {arrival['restarts']} restarts "
        f"and {arrival['snapshots']} saved snapshots |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    rules, hashes = (read(name, HERE) for name in PROBES)
    return [f"In {rules['signIns']} generated sign-in histories, {rules['hiddenGuesses']:,} wrong guesses fell into a lock",
            f"also refused {len(rules['negativeControls'])} altered answers to the account rules and "
            f"{len(hashes['negativeControls'])} to the hash functions"]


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
