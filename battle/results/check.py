"""Check the saved battle results and both benchmark panels."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
sys.path.insert(0, str(HERE))
from chart import bands, chart
from check_phase import panels, read, show

GRIDS = {
    "ordered": ("c6f1c1102c583997a70aae39909e5f0175fdf2cec326aca5ebd47b2041b937fc",
                "cdeaaf570ba4a3fc040e844659b34753a2dfa634d277e6c67e57ac5bdaf6de45"),
    "shuffled": ("76572cd3550075198b309df98ee610615b63f0c2dff1922350004677dd17c6fb",
                 "3f155ffbb745264b0f361d165693a6bd4748b9745b1bda3bd51122979f068184"),
}
NAMES = {"rust": "Rust", "native": "Rattle step", "rattle": "Rattle loop"}
EXTRA = ["battle/proofs/Invariants.antt", "measure/combat.mjs", "threat/game.mjs", "actions/proofs/Invariants.antt", "damage/BUILD.bazel", "damage/src/lib.rt", "damage/specs/Lib.antt", "damage/proofs/Lib.antt", "actions/BUILD.bazel", "actions/src/lib.rt", "actions/specs/Lib.antt", "actions/proofs/Lib.antt"]


def coverage(ref, model):
    if any(d["rows"] != 24000 or d["rounds"] != 36946 or d["draws"] != 168648 for d in (ref, model)):
        raise ValueError("Different number of fights, rounds or draws")
    if model["mismatches"] != 0:
        raise ValueError("Simulator disagreed with the game")
    differences = [hi - lo for lo, hi in bands()]
    for action, cost, code, index, first_id in (("devastating_blow", 35, 6, 14, 1819),
                                                ("minor_heal", 20, 5, 16, 13819)):
        group = ref["byAction"][action]
        expected = model["byAction"][action]
        if any(group[k] != v for k, v in expected.items()):
            raise ValueError(f"Game and simulator disagree for {action}")
        if (group["byDamage"] != differences or sum(differences) != group["lostWithMore"]
                or [group[k] for k in ("pairs","bothWin","bothLose","wonWithMore")] != [6000,3270,1162,0]):
            raise ValueError(f"Incorrect threshold counts for {action}")
        example = group["example"]
        before, after = example["pair"]
        low, high = before["record"], after["record"]
        if ((example["hp"], example["damage"]) != (10, 10)
                or (before["id"], after["id"]) != (first_id, first_id + 1)
                or (before["resource"], after["resource"]) != (cost - 1, cost)
                or low[:10] != [1, 2, 8, 1, 0, 1, 1, 1, 0, 6]
                or high[:10] != [2, 1, 5, 0, code, 1, 0, 1, 0, 15]
                or (low[12], high[12], low[index], high[index]) != (4, 0, cost - 1, 0)):
            raise ValueError(f"Inconsistent paired witness for {action}")



def audit(folder, verify):
    ref, model = (read(folder, name) for name in ("reference", "model"))
    coverage(ref, model)
    if folder.resolve() == HERE:
        if (HERE / "threshold.svg").read_bytes() != chart().encode():
            raise ValueError("Opening-hit chart differs from the checked intervals")
        lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        for name, label in (("devastating_blow", "34 to 35 stamina"), ("minor_heal", "19 to 20 mana")):
            group = ref["byAction"][name]
            values = " | ".join(f"{group[k]:,}" for k in ("bothWin","lostWithMore","wonWithMore","bothLose"))
            if lines.count(f"| {label} | {values} |") != 1:
                raise ValueError(f"Wrong outcome counts for {name}")
    return panels(folder, HERE, "duel", "battle", GRIDS, 30044506, 2048, EXTRA, NAMES, verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    show(*audit(args.directory, args.verify_sources))
    print("PASS battle coverage and both panels")
