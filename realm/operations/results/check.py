"""Write the coverage table of the host's desk from the recorded results."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def coverage_table():
    rules, played, kept = (read(name, HERE) for name in ("operations_replay", "operations_restart", "desk_restart"))
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Who may act, and limits](operations_replay.json) | {rules['GATE']} answers of the original's guard and "
        f"{rules['ADMITS']} values on both sides of each limit |",
        f"| Levels and Champion time | {rules['POINTS'] + rules['XP']} changes of a level or of experience, "
        f"{rules['CHAMPION']} moments around the end and {rules['EXTEND']} grants of days |",
        f"| Reports | {rules['CLOSING'] + rules['CLOSED']} changes of a state, {rules['PAGE'] + rules['MORE'] + rules['LISTED']} "
        f"questions about lists and pages, {rules['TEXT'] + rules['WITHHELD']} texts and privacy marks |",
        f"| Texts for the export | {rules['REDACT']:,}, of which the original changes {rules['redactedTexts']:,} |",
        f"| Response times | {rules['CLASS'] + rules['BUCKET'] + rules['LIMIT'] + rules['PLACE']:,} status classes, limits of a "
        f"bucket and places of a percentile, {rules['SHARE']:,} percentiles of merged minutes, {rules['MEAN']:,} averages and "
        f"rates, all {rules['SPAN']} periods. {rules['averagesLeftOut']} averages exactly in the middle are left out |",
        f"| Health and notices | {rules['READY'] + rules['SWEEP'] + rules['TOLD']} combinations |",
        f"| Altered answers | {len(rules['negativeControls'])}, all noticed by the comparison itself |",
        f"| [Played over HTTP](operations_restart.json) | {played['outsiders']} requests without the host's session or from "
        f"a foreign page, all refused, and {played['decisions']} kinds of gifts, each taken back again |",
        f"| Interrupted decisions | {played['stops']} kills just before or right after a file was replaced. The next start "
        f"finished each decision or knew nothing of it |",
        f"| Damaged desks | {played['damaged']} folders, all refused |",
        f"| [Copies, orders and report numbers](desk_restart.json) | {kept['idle']} copy of an idle game, {kept['rotation']} dates "
        f"kept after an interrupted clean-up, {kept['confirm']} orders for a season of which only the confirmed ones changed a "
        f"file, and {kept['support']} reports told apart after an older folder was put back |",
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
