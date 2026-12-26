"""Read the stored journeys evidence without running the game."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def comparison_rows():
    r = read("focus_replay", HERE)
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Pinned comparison](focus_replay.json) | {r['rows']:,} rows and {len(r['negativeControls'])} altered answers |",
        f"| Focus | {r['choices']:,} choices, including {r['unknownFamily']:,} unknown families, {r['otherZone']:,} resources elsewhere, "
        f"{r['dropped']} dropped targets and {r['paused']} lower tiers |",
        f"| Estimates | {r['outlooks']:,} explorations, {r['harvests']:,} harvests and {r['rests']:,} rests |",
        f"| Routes | {r['ways']} ordered pairs of zones checked against {r['maps']} possible maps |",
        f"| Lists | {r['lists']} lists, including {r['ties']} with tied times and {r['beyondEnd']} requests beyond the end |",
        f"| Draws | {r['rolls']} journeys, {r['ambushes']:,} ambushes, {r['sites']:,} sites and {r['places']:,} gathering places |",
    ]


def coverage_table():
    c = read("focus_restart", HERE)["counts"]
    return comparison_rows() + [
        f"| [HTTP journeys](focus_restart.json) | {c['tracked']} tracked and {c['prospected']} prospected solo, "
        f"{c['members']} simultaneous members and {c['season']} seasonal character |",
        f"| Travel | {c['arrived']} complete solo, {c['party_travel']} complete in a group, {c['partial']} short of turns, "
        f"{c['escape']} escapes and {c['knockout']} knockouts |",
        f"| Lists over HTTP | {c['pages']} site pages and {c['place_pages']} gathering pages |",
        f"| Recovery | {c['stale']} stale forms, {c['damaged']} damaged saves and {c['kills']} interrupted event writes and {c['route_kills']} interrupted trips |",
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
