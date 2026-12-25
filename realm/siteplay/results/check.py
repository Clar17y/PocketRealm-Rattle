"""Write the coverage table of the site rooms from the recorded results."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def coverage_table():
    rules, played = (read(name, HERE) for name in ("siteplay_replay", "siteplay_restart"))
    counts, damaged = rules["counts"], played["damaged"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Requests](siteplay_replay.json) | {rules['requests']:,}, and {rules['refused']} malformed ones that the native rules "
        "refuse |",
        f"| Rounds | {counts['rounds']:,}, each with action, target, hits, damage, effects, potions, exact pools and draws |",
        f"| Enemies | {rules['variants']:,} combinations of creature, trait and role |",
        f"| World events | {counts['underEvents']} rooms, {counts['underEvents'] - counts['eventForOthers']} of them with "
        "enemies that an event changes |",
        f"| Actions and enemy moves | all {rules['actions']} actions, {rules['moves']} enemy move labels, every condition met "
        "and unmet |",
        f"| Settled rooms | {counts['settled']:,}, with {counts['decayedDuringFight']} in which enemies left during the "
        "fight |",
        f"| Altered copies | {rules['controls']}, all noticed by the comparison itself |",
        f"| [Played over HTTP](siteplay_restart.json) | {played['fights']} fights by hand with {played['rounds']} rounds, "
        f"each round in a new process, and {played['starts']:,} starts of the game in all |",
        f"| Damaged saves | {damaged['refused']:,} cut or changed saves refused, {damaged['possible']} changes that describe "
        "another possible fight opened and played on |",
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
