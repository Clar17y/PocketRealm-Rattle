"""Check recorded world events, the games that play them and their timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import event_bench as bench
from realm.accounts.results.check import SOURCES as PRIOR
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.wilds.results.check import exact

PROBES = ("event_replay", "event_effects")
GAMES = ("arrival_compare", "event_restart")
CONTRACT = "2eaae5df29e1c04faf43ec26f9a97e1d0d4559c1"
ADDED = (
    *(f"realm/worldevents/{path}" for path in
      (*LIBRARY, "src/data.rt", "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt", "probe/proofs/Lib.antt")),
    *(f"realm/app/src/{name}.rt" for name in ("calendar", "event_log", "event_page")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "event-plans", "event-reference", "event_data")),
    *(f"realm/checks/{name}.py" for name in ("controlled", "event_bench", "event_restart")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"page": "World Events page", "action": "Next action", "start": "Start of a party's game"}
SPANS = dict(zip(bench.DAYS, ("nothing missed", "30 days missed", "365 days missed")))
TRIPS = {"find": "Journey that finds an event", "trip": "Same journey without room for one"}


def samples(group, counts):
    require(digest(group["saves_sha256"]), "saves")
    require(isinstance(group["samples_ns"], dict) and set(group["samples_ns"]) == set(counts), "samples")
    for mode, times in group["samples_ns"].items():
        require(isinstance(times, list) and len(times) == counts[mode]
                and all(positive(time) and time < 2**63 for time in times), mode)
    return group["saves_sha256"]


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "pages", "away", "journeys"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact([run["repeats"], run["pages"]], [bench.REPEATS, bench.PAGES], "workload")
    require(isinstance(run["away"], list) and len(run["away"]) == len(SPANS), "times away")
    saves = []
    for group, days in zip(run["away"], SPANS):
        require(isinstance(group, dict) and set(group) == {"days", "saves_sha256", "samples_ns"}, "span shape")
        exact(group["days"], days, "days away")
        # After each return the page is opened several times and everything else happens once.
        saves.append(samples(group, dict(page=bench.REPEATS*bench.PAGES, action=bench.REPEATS, start=bench.REPEATS)))
    require(isinstance(run["journeys"], dict) and set(run["journeys"]) == {"saves_sha256", "samples_ns"}, "journeys")
    saves.append(samples(run["journeys"], dict.fromkeys(TRIPS, bench.REPEATS)))
    return run["binary_sha256"], saves


def table(first, repeat):
    require(validate(first) == validate(repeat), "different binary or saves on repeat")
    rows = [(f"{label}, {span}", a["samples_ns"][mode], b["samples_ns"][mode]) for mode, label in MODES.items()
            for span, a, b in zip(SPANS.values(), first["away"], repeat["away"])]
    rows += [(label, *(run["journeys"]["samples_ns"][mode] for run in (first, repeat))) for mode, label in TRIPS.items()]
    require(all(a != b for _, a, b in rows), "duplicate timings")
    return [*recorded.HEADING, *(recorded.row(*row) for row in rows)]


def verify_build(build, verify_sources=False):
    # One probe answers both comparisons. The areas released together add their files to the same record,
    # so it may hold more than these.
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "world event contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "event_replay": "41e0eb4cdf0e6f2549222329350fd69db01515031b02761d62543a6bfa5eb037",
    "event_effects": "e3e47e246038eef6e7c52ea986dcdb21bd31df0f82d51ba7340924b5572024ea",
    "arrival_compare": "1c8850f72461271690c470c5ef239f711217bcdb63c43fd1a5f6d9f904511554",
    "event_restart": "c60a736b44fdb5146b766c3ced48496807256227d2228e0c8bb0a33e6eaf5d58",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    clock, effects, arrival, played = (read(name, HERE) for name in (*PROBES, *GAMES))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Clock](event_replay.json) | {clock['minutes']:,} minutes with {clock['events']:,} events, all "
        f"{clock['templates']} templates, {clock['families']} enemy families and {clock['resources']} resources. Each visit "
        "compares the last check, the random word and every event with its zone, target and start |",
        f"| [Finds](event_replay.json) | {clock['finds']:,} accepted and "
        f"{clock['fullLand'] + clock['fullZone'] + clock['sameEffect']:,} refused, {clock['fullLand']:,} of them because four "
        f"events were active, {clock['fullZone']} in a full zone and {clock['sameEffect']} because of the same effect |",
        f"| [Factors and badges](event_replay.json) | {clock['effects']:,} comparisons with the exact bits of each factor. They take "
        f"{clock['effects'] // 3:,} lists of up to three events in a zone, some of them empty, each with three pairs of an enemy "
        "family and a resource |",
        f"| [Time on a card](event_replay.json) | {clock['cards']:,} moments, at and just before each change of a digit |",
        f"| [Exploring](event_effects.json) | {effects['rolls']} rolls for an encounter, {effects['ambushes']:,} ambushes and "
        f"{effects['sites']:,} encounter sites |",
        f"| [Enemies in rooms](event_effects.json) | {effects['warriors']:,}, with every prefix and role |",
        f"| [Gathering](event_effects.json) | {effects['deposits']:,} deposits. {effects['beyondNode']} handed out more than "
        "they held |",
        f"| [Private games](event_restart.json) | {played['journeys']} journeys with room for an event, without room and "
        f"without any events. {played['finds']} of the {played['journeys'] // 3} with room find one |",
        f"| [Gathering in a party](event_restart.json) | {played['gathered']} gatherings at 30, 40, 43 and 58 turns per action, "
        "half of them by a member who tracks achievements |",
        f"| [Interrupted finds](event_restart.json) | {played['kills']} kills, just before a file is replaced or right after it |",
        f"| [Damaged files](event_restart.json) | {played['damaged']} folders of a party, all refused |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, {arrival['restarts']} restarts "
        f"and {arrival['snapshots']} saved snapshots |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    clock, effects, played = (read(name, HERE) for name in (*PROBES, "event_restart"))
    controls = len(clock["negativeControls"]) + len(effects["negativeControls"])
    return [f"We replayed {clock['minutes']:,} minutes this way",
            f"Both comparisons noticed all {controls} answers that we changed on purpose.",
            f"We killed the game {played['kills']} times"]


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
