"""Check recorded site rooms, the fights played by hand and their timings."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import siteplay_bench as bench
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures, fingerprint
from realm.field.results.check import digest, positive, read, require
from realm.pvp.results.check import SOURCES as PRIOR
from realm.results import recorded
from realm.wilds.results.check import exact

PROBES = ("siteplay_replay",)
# The sites got another button, so the pages of the first character's path are recorded again.
GAMES = ("arrival_compare", "siteplay_restart")
CONTRACT = "b9ddf05558334074ca4074bd8dfca49253bb261f"
ADDED = (
    *(f"realm/siteplay/{path}" for path in
      (*LIBRARY, "src/data.rt", "src/round.rt", "proofs/Invariants.antt", "probe/BUILD.bazel", "probe/src/main.rt",
       "probe/proofs/Lib.antt")),
    *(f"realm/app/src/site_{name}.rt" for name in ("fight", "log", "page")),
    *(f"realm/checks/{name}" for name in ("siteplay-reference.mjs", "siteplay_replay.mjs", "siteplay_restart.py", "siteplay_bench.py")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"first": "First page after a start", "page": "Same page again", "home": "Start page", "action": "Next round"}
AFTER = ("action", "report", "home")
# The comparison itself says what five requests about the lifetime of a fight and five about reserved words must give.
OWN = 10
# What the next start found after a kill.
KILLED = {"unfinished": "while the new file was written", "saved": "after it had replaced the old one"}
ENDS = {100: ("Room fought at once", "Its report of 100 rounds", "Start page after 100 rounds"),
        1000: ("Last round by hand", "Its report of 1,000 rounds", "Start page after 1,000 rounds")}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "fights", "ends"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact(run["repeats"], bench.REPEATS, "workload")
    saves = []
    for part, rounds, modes in (("fights", bench.ROUNDS, MODES), ("ends", ENDS, AFTER)):
        require(isinstance(run[part], list) and len(run[part]) == len(rounds), part)
        for fight, n in zip(run[part], rounds):
            require(isinstance(fight, dict) and set(fight) == {"rounds", "record_bytes", "saves_sha256", "samples_ns"}
                    and digest(fight["saves_sha256"]) and positive(fight["record_bytes"]), "fight shape")
            exact(fight["rounds"], n, "rounds")
            require(isinstance(fight["samples_ns"], dict) and set(fight["samples_ns"]) == set(modes), "samples")
            for mode, times in fight["samples_ns"].items():
                require(isinstance(times, list) and len(times) == bench.REPEATS
                        and all(positive(time) and time < 2**63 for time in times), mode)
            saves.append((n, fight["record_bytes"], fight["saves_sha256"]))
    return run["binary_sha256"], saves


def table(first, repeat):
    require(validate(first) == validate(repeat), "different binary or saves on repeat")
    rows = [(f"{label}, {a['rounds']} round{'s' * (a['rounds'] != 1)} before it", a["samples_ns"][mode], b["samples_ns"][mode])
            for mode, label in MODES.items() for a, b in zip(first["fights"], repeat["fights"])]
    rows += [(label, a["samples_ns"][mode], b["samples_ns"][mode]) for a, b in zip(first["ends"], repeat["ends"])
             for mode, label in zip(AFTER, ENDS[a["rounds"]])]
    require(all(a != b for _, a, b in rows), "duplicate timings")
    return [*recorded.HEADING, *(recorded.row(*row) for row in rows)]


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "site room contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "siteplay_replay": "83af088f7fc304a760d685a215b2637758516a45c569a91d7e3deaf60e88ac2b",
    "arrival_compare": "6adaf61c0aa0d27765904d9538199afc0b4e38dcee1583dae227ec2bb90910e6",
    "siteplay_restart": "b5063acc3cfccce49a4d06baa63f97aac904bdcfbbb0a8886df52ae178eb448d",
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, arrival, played = (read(name, HERE) for name in (*PROBES, *GAMES))
    counts, damaged = rules["counts"], played["damaged"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Equal answers](siteplay_replay.json) | {rules['requests'] - OWN:,}, and {rules['refused']} malformed requests that the "
        "native rules refuse |",
        f"| Rounds | {counts['rounds']:,}, each with action, target, hits, damage, effects, potions, exact pools and draws |",
        f"| Enemies | {rules['variants']:,} combinations of creature, trait and role |",
        f"| World events | {counts['underEvents']} rooms, {counts['underEvents'] - counts['eventForOthers']} of them with "
        "enemies that an event changes |",
        f"| Actions and enemy moves | all {rules['actions']} actions, {rules['moves']} enemy move labels, every condition met "
        "and unmet |",
        f"| Settled rooms | {counts['settled']:,}, with {counts['decayedDuringFight']} in which enemies left during the "
        "fight |",
        f"| Altered copies | {rules['controls']}, all noticed by the comparison itself |",
        f"| [Played over HTTP](siteplay_restart.json) | {played['fights']} fights by hand with {played['rounds']} rounds, "
        f"each of these rounds in a new process, and {played['starts']:,} counted starts of the game, including some that it refused. "
        "Further refused starts and those around a kill are not counted |",
        f"| Killed during a round | At least once {' and at least once '.join(KILLED[end] for end in played['killed'])} |",
        f"| Damaged saves | {damaged['refused']:,} cut or changed saves refused, {damaged['possible']} changes that describe "
        "another possible fight opened and played on |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, {arrival['restarts']} restarts "
        f"and {arrival['snapshots']} saved snapshots |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    ends = read("siteplay_restart", HERE)["ends"]
    return [f"In the first {sum(ends.values())} fights the character cleared {ends['Site cleared']} sites and was knocked out "
            f"in {ends['Knocked out in room 1']}."]


def observations(build):
    recorded.observations(build, HERE, evidence)
    recorded.check_report((HERE / "REPORT.md").read_text(encoding="utf8"), coverage_table(), statements() + figures(build))


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
