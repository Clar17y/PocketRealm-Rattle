"""Build the fixed research index from local Git history."""
import argparse
import os
from pathlib import Path
import re
import subprocess


PAGE = Path(__file__).with_name("README.md")
BASE = "55136f72125d95e826c55b64fa9156f6edab2cd8"
REPO = "https://github.com/Clar17y/PocketRealm-Rattle"
REPORT = ("Report", "results/REPORT.md")
TIMING = ("Timings", "results/timing.json")
SAMPLES = ("Samples", "results/samples.json")

# In PR order, starting at #1. Each study introduced its own directory.
STUDIES = (
    ("regen", "Turn regeneration", REPORT, SAMPLES),
    ("raid", "Raid rounds", REPORT, SAMPLES),
    ("inventory", "Inventory capacity"),
    ("sales", "Sale prices and balances", REPORT, ("Prices", "results/prices.json")),
    ("bank", "Turn refunds and retries"),
    ("resources", "Rest, resources and tax"),
    ("progression", "XP and level thresholds", REPORT, ("Linear search", "results/linear.json")),
    ("rolls", "Gathering and crafting rolls"),
    ("rarity", "Equipment drops and forging"),
    ("bonuses", "Equipment bonuses"),
    ("migration", "Game engine coverage", ("Ledger check", "check.py"), ("Inventory", "engine.json")),
    ("escape", "Defeat and recovery"),
    ("events", "World events and gathering"),
    ("chests", "Chest rewards"),
    ("roles", "Elite and boss placement"),
    ("threat", "Threat and taunts"),
    ("actions", "Combat actions and costs"),
    ("damage", "Critical hits and armour"),
    ("accuracy", "Hit chances"),
    ("exploration", "Exploration previews"),
    ("spawns", "Enemy selection"),
    ("prefixes", "Monster prefixes"),
    ("templates", "Monster spells"),
    ("support", "Ally healing and potions"),
    ("roulette", "Wheel payouts"),
    ("accrual", "Clock changes and turn gains"),
    ("expedition", "Expedition generation"),
    ("boss", "World boss rounds"),
    ("duel", "Complete duels"),
    ("power", "Power calculations"),
    ("evidence", "28 workloads compared", ("Comparison", "comparison.md"), ("Series index", "series.json")),
    ("curves", "Hit decisions and exit estimates"),
    ("bridge", "Duel calls between processes"),
    ("craft", "Crafting and stored bonuses"),
    ("traversal", "Exploration and travel sequences"),
    ("participants", "Party action assignments"),
    ("healing", "Group healing order"),
    ("assignment", "Encounter role assignments"),
    ("roster", "Travel enemy selection"),
    ("windows", "Rolling XP and scroll use"),
    ("bets", "Wheel bet validation"),
    ("rooms", "Complete expedition layouts"),
)

INTRO = """# PocketRealm research index

Each row opens the files as they were when that pull request merged. Start with **Scope** for the rule and reproduction steps, **Evidence** for the findings or validation script, or **Data** for one primary dataset or inventory. Some reports cover additional datasets.

This snapshot covers PRs #1–42, newest first. See [all experiments](../README.md), the [migration ledger](../migration/README.md) and the [comparison of 28 workloads](../evidence/README.md).

| Experiment | PR | Scope | Evidence | Data |
|---|---|---|---|---|
"""

FOOTER = """
## Offline use

Open `reports/README.md` locally to browse the index. The table links open GitHub online. With local Git history, copy the part after `/blob/` and replace the first slash with a colon to read a file with `git show`. For example, run `git show {base}:rooms/results/REPORT.md` from the repository root.

The audit needs full Git history, Git with `--diff-merges=first-parent` support and Python 3.10 or later. Run `python -B reports/index.py` to check this page against local history. Run `python -B reports/index.py --write` to rebuild it with the [index script](index.py). Run the [tests](test_index.py) with `python -B -m unittest discover -s reports -p test_index.py`.
"""


def git(*args, data=""):
    env = dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "--no-replace-objects", *args], cwd=PAGE.parent.parent,
        env=env, input=data, capture_output=True, encoding="utf-8", errors="replace",
    )
    if result.returncode:
        raise ValueError(f"Cannot read local Git history. {result.stderr.strip()}")
    return result.stdout


def targets(evidence=REPORT, sample=TIMING):
    return ("Scope", "README.md"), evidence, sample


def render():
    if not re.fullmatch("[0-9a-f]{40}", BASE):
        raise ValueError("Expected a full snapshot commit ID")
    history = git("log", "--no-color", "--first-parent", "--merges", "--diff-merges=first-parent",
                  "--no-renames", "--diff-filter=A", "--raw", "--format=%x1e%H %P%x09%s", BASE, "--")
    merges = history.split("\x1e")[1:]
    if len(merges) != len(STUDIES):
        raise ValueError(f"Expected {len(STUDIES)} merges in local Git history, found {len(merges)}")

    rows = []
    objects = []
    for number, merge in zip(range(len(STUDIES), 0, -1), merges, strict=True):
        header, *changes = merge.splitlines()
        ids, _, subject = header.partition("\t")
        sha = ids.partition(" ")[0]
        if (not re.fullmatch(r"[0-9a-f]{40}(?: [0-9a-f]{40}){2}", ids)
                or not subject.endswith(f" (#{number})") or (not rows and sha != BASE)):
            raise ValueError(f"Expected original two-parent merge for PR #{number}")
        added = {line.partition("\t")[2] for line in changes
                 if line.startswith((":000000 100644 ", ":000000 100755 "))}
        area, title, *exceptions = STUDIES[number - 1]
        links = []
        for label, filename in targets(*exceptions):
            path = f"{area}/{filename}"
            if path not in added:
                raise ValueError(f"PR #{number} did not add regular file {path}")
            objects.append(f"{sha}:{path}")
            links.append(f"[{label}]({REPO}/blob/{sha}/{path})")
        rows.append(f"| {title} | [#{number}]({REPO}/pull/{number}) | " + " | ".join(links) + " |")

    types = git("cat-file", "--batch-check=%(objecttype)", data="".join(x + "\n" for x in objects))
    for name, kind in zip(objects, types.splitlines(), strict=True):
        if kind != "blob":
            raise ValueError(f"Missing or invalid local Git blob {name}")
    return (INTRO + "\n".join(rows) + "\n" + FOOTER.format(base=BASE)).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="rebuild reports/README.md")
    args = parser.parse_args()
    try:
        page = render()
        if args.write:
            PAGE.write_bytes(page)
        elif PAGE.read_bytes() != page:
            raise ValueError("Stale reports/README.md. Run python -B reports/index.py --write")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Index check failed. {error}\n")
    print(f"{len(STUDIES)} pull requests, {3 * len(STUDIES)} historical files verified")


if __name__ == "__main__":
    main()
