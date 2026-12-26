"""Check the recorded training fights and write their coverage table."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(REALM.parent))
from realm.casino.results.check import figures
from realm.field.results.check import read
from realm.results import recorded
from realm.siteplay.results.check import SOURCES as ROOMS
from realm.wilds.results.check import exact

PROBES, GAMES = ("training_replay",), ("training_restart",)
# The rules are part of the site rooms, and so is their contract.
CONTRACT = "2355888fffa022090c59d038c2c96824654b94b2"
PRIOR = (
    *ROOMS,
    *(f"realm/app/src/{name}.rt" for name in ("expeditions", "guild", "guide_page", "realms", "season_log")),
    "realm/checks/season_restart.py",
)
ADDED = (
    *(f"realm/app/src/{name}.rt" for name in ("fighter", "training", "training_page")),
    *(f"realm/checks/{name}" for name in ("training_replay.mjs", "training_restart.py")),
)
SOURCES = (*PRIOR, *ADDED)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, None, SOURCES, PROBES, GAMES)
    if "contract_commit" in build:
        exact(build["contract_commit"], CONTRACT, "training contract")


# Fingerprints of whole results, independent of the capture hashes in the build record.
EXPECTED = {
    "training_replay": "6a41b50a12cd5c98df98ca14de42a5f3b9900301a9a1dde605b657ea29edebd2",
    "training_restart": "722a1f8b13f77caacfba49cd71140583f95e376302c057b49fe56b11e0f3777e",
}


evidence = recorded.fingerprints(EXPECTED)


def coverage_table():
    rules, played = (read(name, HERE) for name in (*PROBES, *GAMES))
    counts, damaged = rules["counts"], played["damaged"]
    fights = counts["victory"] + counts["defeat"] + counts["draw"]
    return [
        "| Recorded check | Coverage |",
        "|---|---|",
        f"| [Fights](training_replay.json) | {fights:,} with {counts['rounds']:,} rounds, each with actions, damage, healing, "
        "effects, exact pools and draws |",
        f"| Opponents and actions | All {rules['variants']:,} creature and variant pairs and all {rules['actions']} actions |",
        f"| Admission and waiting | {rules['requests'] - fights} cases of place, waiting time, bestiary and health, and {rules['refused']} "
        "malformed requests that the rules refuse |",
        f"| Original activity locks | {counts['lockedBySite']} site refusals and {counts['lockedByExpedition']} expedition refusals |",
        f"| Altered copies | {rules['controls']}, all noticed by the comparison itself |",
        f"| [Solo over HTTP](training_restart.json) | {played['training']} fights with {played['rounds']:,} rounds against "
        f"{played['creatures']} creatures in {played['variants']} variants, interleaved with {played['hunts']} real hunts |",
        f"| Interrupted saves | {played['kills']} stops during a solo write, with both the previous and new saves seen |",
        f"| Damaged saves | {damaged['refused']} cut or changed records refused, {damaged['possible']} accepted records, "
        "including the unchanged control and other possible fights |",
    ]


def statements():
    """Recorded results that the report states in a sentence."""
    counts = read("training_replay", HERE)["counts"]
    losses, wins, draws, longer = (counts["withoutHealth" + key] for key in ("_defeat", "_victory", "_draw", "Longer"))
    return [f"Of {losses + wins + draws + longer} such fights, {losses} ended in defeat, {wins} in victory and {draws} in "
            f"a draw after one round. In the other {longer}, the character healed in the first round."]


def observations(build):
    recorded.observations(build, HERE, evidence)
    recorded.check_report((HERE / "REPORT.md").read_text(encoding="utf8"), coverage_table(), statements() + figures(build))


if __name__ == "__main__":
    print(*coverage_table(), "", *statements(), sep="\n")
