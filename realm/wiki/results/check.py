"""Check the recorded comparison of the rule wiki, the games that show it and the report."""
import argparse
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
from realm.arrival.results.check import LIBRARY
from realm.casino.results.check import figures, fingerprint
from realm.field.results.check import read, require
from realm.results import recorded
from realm.siteplay.results.check import SOURCES as PRIOR
from realm.wilds.results.check import exact

PROBES = ("wiki_replay",)
# The footer of every page leads to the wiki, so the earlier path is recorded again.
GAMES = ("arrival_compare", "wiki_read", "lore_read")
CONTRACT = "8f9aa578b60ed787ec5d965ef8ddbf973b8a85ec"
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
    "wiki_replay": "2c87cd3c4ac1e0bfb4d43043bff78466ef72d367cb42bfd2d6381fd8207a8034",
    "arrival_compare": "4aad75c67f172007607c6d3f1583230320d1fba3777520ac6435e7fa74fcf088",
    "wiki_read": "1bc911c1e296b20c892aa85d27507dc9df06856365436e52bd76492fbdc12935",
    "lore_read": "47da3cca992397023fc679f6cb123d23bfb62d99b1d397074e2c30bff760a70a",
}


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


def statements():
    """Recorded results that the report states in a sentence."""
    pages, opened = read("wiki_replay", HERE), read("wiki_read", HERE)
    return [f"All {pages['total']['numbers']:,} numbers agree.",
            f"All pages together have {opened['bytes']:,} bytes, the largest {opened['largestPage']:,}."]


def observations(build):
    recorded.observations(build, HERE, evidence)
    recorded.check_report((HERE / "REPORT.md").read_text(encoding="utf8"), coverage_table(), statements() + figures(build))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    build = read("build", HERE)
    verify_build(build, args.verify_sources)
    observations(build)
    print(*coverage_table(), sep="\n")
