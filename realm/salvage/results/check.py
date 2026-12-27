"""Render only figures from the saved comparison and restart campaign."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from realm.field.results.check import read


def coverage_table():
    r = read("salvage_replay", HERE)
    campaign = read("salvage_restart", HERE) if (HERE / "salvage_restart.json").is_file() else None
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Comparison](salvage_replay.json) | {r['rows']:,} requests and {len(r['negativeControls'])} altered answers |",
        f"| Salvage | {r['gear']} kinds of gear, {r['recipes']} recipes, {r['singles']:,} singles and {r['batches']} batches |",
        f"| Repair | {r['repairs']:,} requests, {r['repairedPieces']:,} pieces repaired and {r['destroyed']:,} destroyed |",
        f"| Combat history | {r['lists']} lists with {r['listed']:,} entries |",
        f"| Additional inventory and text cases | {r.get('inventory', 'Open')} |",
        (f"| [HTTP restart](salvage_restart.json) | {campaign['members']} members, {campaign['damaged']} altered saves and "
         f"{campaign['interrupted']} interrupted replacements |" if campaign else "| HTTP restart | Open |"),
    ]


if __name__ == "__main__":
    print(*coverage_table(), sep="\n")
