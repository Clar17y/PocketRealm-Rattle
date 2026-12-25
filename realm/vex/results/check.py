"""Check recorded trades with Vex, boss pages, private games and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path[:0] = [str(REALM / "checks"), str(REALM.parent)]
import vex_bench as bench
# The accounts and the casino were joined first. All of them are measured as one game.
from realm.accounts.results.check import SOURCES as PRIOR, figures
from realm.arrival.results.check import LIBRARY
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.wilds.results.check import exact

PROBES = ("vex_replay", "vex_forge", "reward_replay", "bossfight_replay")
# The equipment comparison asks the same probe as the trades.
SECOND = "vex_outfit"
GAMES = ("vex_restart",)
CONTRACT = "7502c5b456b02f200d21f1dfb7631640d0d16615"
ADDED = (
    *(f"realm/vex/{path}" for path in
      (*LIBRARY, "src/bosses.rt", "src/offers.rt", "probe/BUILD.bazel", "probe/src/main.rt")),
    *(f"realm/{area}/src/vex_tests.rt" for area in ("outfit", "styles")),
    *(f"realm/app/src/{name}.rt" for name in ("boss_guide", "trades", "vex_page")),
    *(f"realm/checks/{name}" for name in ("vex-reference.mjs", "vex-world.mjs", "vex_forge.mjs", "vex_outfit.mjs",
                                         "vex_replay.mjs", "vex_bench.py", "vex_restart.py")),
)
SOURCES = (*PRIOR, *ADDED)
MODES = {"page": "Vex's six offers", "guide": "Boss pages", "ranking": "Boss Damage ranking", "trade": "Trade",
         "start": "Start after the trades"}


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "blades", "sizes"}
            and digest(run["binary_sha256"]), "run shape or binary")
    exact([run["repeats"], run["blades"]], [bench.REPEATS, bench.BLADES], "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(bench.SIZES), "group sizes")
    for size, n in zip(run["sizes"], bench.SIZES):
        require(isinstance(size, dict) and set(size) == {"members", "saves_sha256", "counts", "samples_ns"}
                and digest(size["saves_sha256"]), "size shape")
        # In each repeat every member opens the three pages and trades once. The game starts again once.
        counts = dict.fromkeys(MODES, bench.REPEATS * n) | dict(start=bench.REPEATS)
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
    require(isinstance(build, dict) and isinstance(build.get("observations"), dict), "build record")
    # The shared check wants a probe of its own for each comparison.
    rest = dict(build["observations"])
    second = rest.pop(SECOND, None)
    # The areas released together add their files to the same record, so it may hold more than these.
    recorded.verify_build(dict(build, observations=rest), verify_sources, None, SOURCES, PROBES, GAMES, separate=True)
    require(isinstance(second, dict) and set(second) == {"binary_sha256", "result_sha256"}
            and second["binary_sha256"] == build["probe_sha256"]["vex_replay"] and digest(second["result_sha256"]), SECOND)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "trade contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "vex_replay": "7a3aba5d2dd363449f5952907dcd37f84088e71c3280b222ab773261797830a5",
    "vex_outfit": "3495256dd995fcb8ad39d5b776142f78381814d0f66201ba29a2c22fbeabaf75",
    "vex_forge": "ac2a4aea19f6e299ac5b9e6e2a9451b8898b7ea4a09b0c580a68fa89fc10f65d",
    "reward_replay": "c78ccec63e9ad86e4da5d788fd9b2e3c71fb2c4b9023b78845daeaeb661049ac",
    "bossfight_replay": "43e419498472dfe15101ccf622b7beeef035336288bcf78ca46b7edbba17bd85",
    "vex_restart": "0a744378de3ad1312892dcff45c60145abc6a19af48c0efb1911c7b0444c8bd4",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    rules, worn, forge, health, rounds, played = (read(name, HERE) for name in (
        "vex_replay", "vex_outfit", "vex_forge", "reward_replay", "bossfight_replay", "vex_restart"))
    kinds, effects, pieces, attempts = rules["counts"], rules["effects"], worn["counts"], forge["counts"]
    wolf, spirit = played["bosses"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Trades](vex_replay.json) | {kinds['BUY']:,} decisions about a purchase with {len(rules['refused'])} "
        f"reasons to refuse it, and {kinds['LIST']} lists of offers |",
        f"| [Effects](vex_replay.json) | {effects['created']} new and {effects['transformed']} upgraded shields, "
        f"{effects['tempered']} temperings and {effects['stoned']} stones |",
        f"| [Durability](vex_replay.json) | {kinds['TEMPER']:,} maximum durabilities across the catalogue |",
        f"| [Boss pages and ranking](vex_replay.json) | {kinds['PAGE']} pages, {kinds['MOVES']} moves of the bosses and "
        f"{kinds['RANK']} rankings |",
        f"| [Worn equipment](vex_outfit.json) | {worn['rows']} totals with {pieces['stoned']} stones, "
        f"{pieces['shields']} shields and {pieces['broken']} broken pieces |",
        f"| [Forge](vex_forge.json) | {attempts['upgrade']} upgrades, {attempts['reroll']} rerolls and "
        f"{attempts['refused']} refusals with both shields |",
        f"| [Health and recovery](reward_replay.json) | {health['verbs']['LIFE']:,} states of a character, with up to 137 "
        "health from equipment |",
        f"| [Boss rounds](bossfight_replay.json) | {rounds['rows']} rounds with {rounds['members']:,} turns of members, "
        "who have up to 1,037 health |",
        f"| [Private games](vex_restart.json) | {played['trades']} trades, {sum(played['refused'].values())} refusals for "
        f"{len(played['refused'])} reasons, {played['lost_pairs']} failed upgrade that takes two shields, "
        f"{played['fights']} hunts, {played['starts']} starts and {played['pages']} pages |",
        f"| [Earned trophies](vex_restart.json) | {sum(wolf['trophies'])} fangs after {wolf['rounds']} rounds and "
        f"{sum(spirit['trophies'])} essences after {spirit['rounds']} rounds, each for {len(wolf['trophies'])} hunters |",
        f"| [Interrupted trade](vex_restart.json) | At least {played['kills']} kills while the new save file was being "
        "written, and others before and after the trade |",
        f"| [Damaged records](vex_restart.json) | {played['damaged']} altered saves, all refused at the start |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    worn, played = read("vex_outfit", HERE), read("vex_restart", HERE)
    wolf, spirit = ("{} rounds and left {}, {} and {}".format(b["rounds"], *b["trophies"]) for b in played["bosses"])
    return [f"The Alpha Wolf came by itself, fell after {wolf} fangs.", f"The Ancient Spirit fell after {spirit} essences.",
            f"at **{worn['largest']['health']}**", f"until at least {played['kills']} kills"]


def check_report(text, sentences):
    recorded.check_table(text.splitlines(), coverage_table(), "coverage")
    for sentence in sentences:
        require(text.count(sentence) == 1, f"stale figure: {sentence}")


def observations(build):
    recorded.observations(build, HERE, evidence)
    check_report((HERE / "REPORT.md").read_text(encoding="utf8"), statements() + figures(build))


if __name__ == "__main__":
    recorded.report(HERE, __doc__, table, verify_build, observations)
