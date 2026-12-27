"""Generate the report table from the two records, without player data."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def coverage_table():
    rules = read("chat_replay", HERE)
    play = read("chat_restart", HERE)
    verbs = rules["verbs"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison](chat_replay.json) | {rules['rows']:,} rows, {len(rules['negativeControls'])} altered answers detected |",
        f"| Channels | {verbs['ACCESS']} access checks, {verbs['SEND']} sends, {verbs['HISTORY']} history requests |",
        f"| Activity | {verbs['ACTIVITY']} events, {verbs['REACT']} requests for a reaction |",
        f"| Dialogue | {verbs['LINES']} lists, {verbs['LOOK']:,} visits and reloads, {verbs['ACT']} answers |",
        f"| [HTTP](chat_restart.json) | {play['channels']} channels outside a guild and {play['departed']} members who left a guild |",
        f"| Townspeople | {play['solo_pages']} page visits alone and {play['group_pages']} in a group |",
        f"| Recovery | {play['retries']} interrupted sends, {play['interrupted']} interrupted disband, {play['damaged']} damaged files refused |",
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
