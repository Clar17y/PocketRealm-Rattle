"""Check the recorded trades with Vex, the boss pages and the damage ranking."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read, require
from realm.results.recorded import check_table

# Fingerprints of whole results.
EXPECTED = {
    "vex_replay": "7a3aba5d2dd363449f5952907dcd37f84088e71c3280b222ab773261797830a5",
    "vex_outfit": "3495256dd995fcb8ad39d5b776142f78381814d0f66201ba29a2c22fbeabaf75",
    "vex_forge": "ac2a4aea19f6e299ac5b9e6e2a9451b8898b7ea4a09b0c580a68fa89fc10f65d",
    "reward_replay": "c78ccec63e9ad86e4da5d788fd9b2e3c71fb2c4b9023b78845daeaeb661049ac",
    "bossfight_replay": "43e419498472dfe15101ccf622b7beeef035336288bcf78ca46b7edbba17bd85",
    "vex_restart": "1c8747f5cd68bee40e77e58180ce4adf57ec1301ca3e87a2ed446bf52d47c672",
    "arrival_compare": "a4a75c421edf947c31fdb3e3df27d455d1a704f55a6f86083c4aea9a51b9674a",
}


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == EXPECTED[name], name)


def coverage_table():
    rules, worn, forge, health, rounds, play, start = (read(name, HERE) for name in EXPECTED)
    kinds, effects, pieces, attempts = rules["counts"], rules["effects"], worn["counts"], forge["counts"]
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
        f"| [Private games](vex_restart.json) | {play['trades']} trades, {sum(play['refused'].values())} refusals for "
        f"{len(play['refused'])} reasons, {play['lost_pairs']} failed upgrade that takes two shields, {play['fights']} hunts, "
        f"{play['starts']} starts and {play['pages']} pages |",
        f"| [Earned trophies](vex_restart.json) | One boss that fell after {play['rounds']} rounds and left "
        f"{sum(play['earned'])} trophies with {len(play['earned'])} hunters |",
        f"| [Damaged records](vex_restart.json) | {play['damaged']} altered saves, all refused at the start |",
        f"| [Earlier character path](arrival_compare.json) | {start['games']} games, {start['restarts']} restarts "
        f"and {start['snapshots']} saved snapshots |",
    ]


def main():
    for name in EXPECTED:
        evidence(name, read(name, HERE))
    report = (HERE / "REPORT.md").read_text(encoding="utf8").splitlines()
    check_table(report, coverage_table(), "coverage")


if __name__ == "__main__":
    main()
    print(*coverage_table(), sep="\n")
