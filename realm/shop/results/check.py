"""The coverage rows come only from the two stored lab records."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def coverage_table():
    replay, http = (read(name, HERE) for name in ("shop_replay", "shop_restart"))
    counts = replay["coverage"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Original services](shop_replay.json) | {replay['rules']['cases']:,} cases including "
        f"{counts['BUY']} purchases and refusals, {counts['CHARGE']} uses and {counts['GRANT']} grants |",
        f"| Grants under XP Boost alone | {replay['raised']:,}, each found again from what it paid |",
        f"| Combat | {replay['combat']['cases']} fights with {replay['draws']:,} draws, "
        f"{replay['changed']} fights changed by Iron Skin |",
        f"| Altered replies | {len(replay['negativeControls'])} rejected by the comparison |",
        f"| [Private games](shop_restart.json) | {http['purchases']} purchases, "
        f"{http['kills']} interruptions and {http['simultaneousMembers']} members buying concurrently |",
        f"| Last shield charge | {http['shielded']} of {http['ambushes']} ambushes covered on one journey |",
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
