"""Write the coverage table of the Bestiary from the recorded results."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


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


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
