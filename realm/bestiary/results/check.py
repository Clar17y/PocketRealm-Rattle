"""Write the coverage table of the Bestiary from the recorded results and check its timings."""
from pathlib import Path
import argparse
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
from realm.field.results.check import digest, positive, read, require
from realm.results import recorded
from realm.wilds.results.check import exact

# The program of the release that was timed. The seasons keep the record of its build.
PROGRAM = "fbcb7869277f04492401cb9b67f5ce13bb296dce3b35aa33e4ca43bb91c7887f"
# The workload of checks/bestiary_bench.py, which only Linux can load.
SIZES, REPEATS = (2, 8, 32), 20
PAGES = {"list": "List of creatures", "creature": "One creature", "variants": "Variants"}


def coverage_table():
    rules, played = (read(name, HERE) for name in ("bestiary_replay", "bestiary_restart"))
    counts, shown, tiles = rules["counts"], rules["shown"], played["tiles"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Questions](bestiary_replay.json) | {rules['rows']:,} to the native rules, each with the answer of the pinned screen |",
        f"| Creatures | {counts['CREATURE']:,} questions about all 107, on both sides of every limit and of every tier |",
        f"| Boss moves | {shown['Move']} revealed, with up to nine survived rounds |",
        f"| Lists | {counts['LIST']} sets of victories with the order of all tiles and both numbers of the heading |",
        f"| Variants | {counts['VARIANT']} cards at every limit, with victories over one creature and over all |",
        f"| [Served pages](bestiary_restart.json) | {played['pages']:,} checked, including {played['opened']:,} creature pages compared line by line |",
        f"| Tiles | {tiles['beaten']:,} beaten, {tiles['unknown']:,} unknown and {tiles['locked']:,} locked creatures |",
        f"| Pages that must not exist | {played['hidden']:,} of unbeaten creatures, all answered like an unknown address |",
        f"| Real fights | {played['won']} hunts won, {played['lost']} lost and {played['ambushes']} ambushes. "
        "The campaign checks the book after hunts and journeys. |",
        f"| Interrupted play | {played['concurrent_members']} members, {played['stale']} stale requests refused, "
        f"{played['interrupted']} forced stop between hunts |",
        f"| Starts of the game | {played['starts']} |",
    ]


def validate(run):
    require(isinstance(run, dict) and set(run) == {"binary_sha256", "repeats", "sizes"} and digest(run["binary_sha256"]),
            "run shape or binary")
    exact(run["repeats"], REPEATS, "workload")
    require(isinstance(run["sizes"], list) and len(run["sizes"]) == len(SIZES), "group sizes")
    for size, n in zip(run["sizes"], SIZES):
        require(isinstance(size, dict) and set(size) == {"counts", "members", "samples_ns", "saves_sha256"}
                and digest(size["saves_sha256"]), "size shape")
        exact(size["members"], n, "members")
        exact(size["counts"], dict.fromkeys(PAGES, REPEATS * n), "counts")
        require(isinstance(size["samples_ns"], dict) and set(size["samples_ns"]) == set(PAGES), "samples")
        for page, times in size["samples_ns"].items():
            require(isinstance(times, list) and len(times) == size["counts"][page]
                    and all(positive(time) and time < 2**63 for time in times), page)
    return run["binary_sha256"], [size["saves_sha256"] for size in run["sizes"]]


def timing_table(first, repeat):
    require(validate(first) == validate(repeat), "different binary or saves on repeat")
    rows = [(f"{label}, {a['members']} members", a["samples_ns"][page], b["samples_ns"][page])
            for page, label in PAGES.items() for a, b in zip(first["sizes"], repeat["sizes"])]
    require(all(a != b for _, a, b in rows), "duplicate timings")
    return [*recorded.HEADING, *(recorded.row(*row) for row in rows)]


def check_timings(first, repeat, report):
    """The report has the table of both runs, and they timed the released program."""
    lines = timing_table(first, repeat)
    exact(first["binary_sha256"], PROGRAM, "recorded binary")
    recorded.check_table(report.splitlines(), lines, "timings")


def timings(directory=HERE):
    return [read(name, directory) for name in ("timing", "repeat")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timings", type=Path, default=HERE, help="Directory with timing.json and repeat.json")
    directory = parser.parse_args().timings.resolve()
    if directory == HERE:
        check_timings(*timings(), (HERE / "REPORT.md").read_text(encoding="utf8"))
    print(*coverage_table(), "", *timing_table(*timings(directory)), sep="\n")
