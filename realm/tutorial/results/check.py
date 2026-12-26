"""Write the coverage table of the first steps from the recorded results."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def coverage_table():
    rules, played, first = (read(name, HERE) for name in ("tutorial_replay", "tutorial_restart", "arrival_compare"))
    guided, counts = rules["guided"], played["counts"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Step requests](tutorial_replay.json) | {sum(rules['route'].values())} pairs of the current and the requested step, "
        f"and {rules['deed']} pairs of a step and an action |",
        f"| Requests from a form | {rules['form']:,} combinations with what the character shows |",
        f"| Guided explorations | {guided['won'] + guided['lost']} in every region, {guided['progress']} of them count as "
        f"exploration, and {rules['walk']} ordinary ones |",
        f"| Saved records | {rules['saved']:,} combinations of old step, new step, report and revision |",
        f"| Altered copies | {len(rules['negativeControls'])}, all noticed by the comparison itself |",
        f"| [Played over HTTP](tutorial_restart.json) | {counts['guided']} guided explorations: {counts['wins']} won, "
        f"{counts['defeats']} ended in a knockout, {counts['wounded']} in an escape with wounds and {counts['escapes']} in a "
        "clean one |",
        f"| Actions next to a twin without the guide | {counts['twins']}, both saves equal except for the step |",
        f"| Refused requests | {counts['STALE_FORM']} repeated or old forms, {counts['INVALID_STEP']} wrong steps |",
        f"| Damaged records | {counts['CHARACTER_UNAVAILABLE'] // 2}, each refused for a page and for a form |",
        f"| Numbers on the pages | {counts['rates']} rows of the Skills page and {counts['passes']} template costs |",
        f"| [Earlier character path](arrival_compare.json) | {first['games']} games, {first['restarts']} restarts and "
        f"{first['snapshots']} saved snapshots |",
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
