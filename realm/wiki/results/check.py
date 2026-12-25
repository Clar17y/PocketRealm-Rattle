"""Check the recorded comparison of the rule wiki, the games that show it and the report."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures
from realm.field.results.check import read, require
from realm.results import recorded
from realm.wilds.results.check import exact
from realm.worldevents.results.check import SOURCES as PRIOR

PROBES = ("wiki_replay",)
# The footer of every page leads to the wiki, so the earlier path is recorded again.
GAMES = ("arrival_compare", "wiki_read", "lore_read")
CONTRACT = "6a8ac3c53f9d671660c87ae11aef7290aff8a89c"
ADDED = (
    *(f"realm/wiki/{path}" for path in LIBRARY if path != "specs/Lib.antt"),
    *(f"realm/wiki/src/{name}.rt" for name in ("combat", "goods", "growth", "missing", "paper", "war", "wild")),
    *(f"realm/wiki/probe/{path}" for path in ("BUILD.bazel", "src/main.rt")),
    *(f"realm/app/src/{name}.rt" for name in ("lore", "wiki_page")),
    *(f"realm/checks/wiki-{name}.mjs" for name in ("original", "pages", "reference", "goods", "travels", "battles")),
    *(f"realm/checks/{name}" for name in ("wiki_replay.mjs", "wiki_read.py", "lore_compare.mjs", "lore_read.py")),
)
SOURCES = (*PRIOR, *ADDED)
PINNED = "https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/"
# One row for each wrong statement: its page, what it says, and what the code does.
STATEMENT = re.compile(rf"\| \[[^]]+\]\({PINNED}apps/web/src/app/wiki/[^)]+/page\.tsx#L\d+\).* \| [^|]+ \| "
                       rf"\[[^]]+\]\({PINNED}[^)]+#L\d+\)\.[^|]* \|")


def verify_build(build, verify_sources=False):
    # The areas released together add their files to the same record, so it may hold more than these.
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "wiki contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "wiki_replay": "9369deabcf2c4c7a6fcb46066aed124e265f9a8ab61e43e907620a2aaec8f0f3",
    "arrival_compare": "fdc37be70ea42c0abf42347e1d1eee60023354fcda07a21ad5a5fd3c76d1a058",
    "wiki_read": "59636af6bb1328a8d06c69a1f50b58c25509b7e9977efe728262dca37eeb495f",
    "lore_read": "",
}


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(name, data):
    require(name in EXPECTED, "unknown observation")
    require(fingerprint(data) == EXPECTED[name], name)


def coverage_table():
    pages, arrival, opened, told = (read(name, HERE) for name in (*PROBES, *GAMES))
    total = pages["total"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison with the original](wiki_replay.json) | The index and {len(pages['pages']) - 1} pages with "
        f"{total['tables']} tables of {total['rows']} rows and {total['lines']} lines of text that hold a number |",
        f"| [Changed numbers](wiki_replay.json) | {pages['changed_numbers_noticed']:,} pages with one number changed, all refused |",
        f"| [Reading in both kinds of games](wiki_read.json) | {opened['pages']} pages, alone and in a party, with a session and "
        f"without, and {opened['wrongAddresses']} wrong addresses |",
        f"| [Descriptions](lore_read.json) | {told['compared']['lines']} texts compared with the original, {told['items']} items, "
        f"{told['creatures']} creatures and {told['places']} places opened, and {told['damagedFiles']} damaged files |",
        f"| [Earlier character path](arrival_compare.json) | {arrival['games']} games, {arrival['restarts']} restarts "
        f"and {arrival['snapshots']} saved snapshots |",
    ]


def statements(text):
    """Recorded results that the report states in a sentence, and its own count of wrong statements."""
    pages, opened = read("wiki_replay", HERE), read("wiki_read", HERE)
    wrong = sum(map(bool, map(STATEMENT.fullmatch, text.splitlines())))
    return [f"# The original wiki contradicts its own game in {wrong} places\n",
            f"All {pages['total']['numbers']:,} numbers agree.",
            f"All pages together have {opened['bytes']:,} bytes, the largest {opened['largestPage']:,}."]


def check_report(text, sentences):
    recorded.check_table(text.splitlines(), coverage_table(), "coverage")
    for sentence in (*statements(text), *sentences):
        require(text.count(sentence) == 1, f"stale figure: {sentence}")


def observations(build):
    recorded.observations(build, HERE, evidence)
    check_report((HERE / "REPORT.md").read_text(encoding="utf8"), figures(build))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    build = read("build", HERE)
    verify_build(build, args.verify_sources)
    observations(build)
    print(*coverage_table(), sep="\n")
