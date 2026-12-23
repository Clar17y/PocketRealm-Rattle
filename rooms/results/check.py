"""Check the saved rooms results and both benchmark panels."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
sys.path.insert(0, str(HERE))
from check_phase import panels, read, show
from chart import svg

GRIDS = {
    "ordered": ("6c294739565d197727b20b723c9c97ee6c7fcde20c758343a03d333c25fa9def",
                "aece6a7e9e730c281b1ee2016af68d629fbb7ad990abf5e00b270497fc259f18"),
    "shuffled": ("4fecb176508ce802e9315a354e5cc505e6f82d4cdca38150217df04298628a44",
                 "60bfb32733b470f114011aaecec43bf9cb8fa9720b51cd13fdb4f294abbca836"),
}
NAMES = {"rust": "Rust", "native": "Rattle step", "rattle": "Rattle layout"}
EXTRA = ["rooms/proofs/Invariants.antt"]


def order_rows(ref, model):
    for game, computed in zip(ref["themeResults"], model["themes"], strict=True):
        name = game["name"].replace("_"," ").title()
        avg = computed["sum_hp"]//32768
        lo, hi = computed["totals"][0][0], computed["totals"][-1][0]
        yield (f"| {name} | {32768-game['unchanged']:,} | {game['largest']} | "
               f"{lo:,}–{hi:,} | {avg:,} |")


def coverage(ref, model):
    if (model["layout"], model["mismatches"], model["permutations"]) != (24000, 0, [24,120,5040]):
        raise ValueError("Incorrect original layout or shuffle coverage")
    if any(ref[k] != model[k] for k in ("full","invalid","long","orders")):
        raise ValueError("Reference and model differ")
    if (ref["full"], ref["invalid"], ref["long"], ref["orders"]) != (21357,329,280,131072):
        raise ValueError("Invalid full record or order coverage")
    if ref["permutations"] != [4*n for n in model["permutations"]]:
        raise ValueError("Not all combinations cross all four themes")
    if [g["name"] for g in ref["themeResults"]] != [
            "spider_nest","wolf_pack","bandit_camp","corrupted_grove"]:
        raise ValueError("Unexpected themes")
    for game,calc,hp in zip(ref["themeResults"],model["themes"],ref["health"],strict=True):
        totals = calc["totals"]
        if (len(hp)!=8 or calc["hp"] != hp or sum(n for v,n in totals)!=32768
                or sum(n*v for v,n in totals)!=calc["sum_hp"]
                or game["sumByPosition"] != [calc["sum_hp"]]*4
                or game["spread"] != calc["spread"] or sum(game["spread"].values())!=32768
                or game["unchanged"]!=game["spread"]["0"]
                or max(map(int, game["spread"]))!=game["largest"]):
            raise ValueError(f"Different distribution for {game['name']}")
        if game["largest"] and game["example"]!={"mask":7,"hp":calc["example"]}:
            raise ValueError("Different witness")
    if [g["largest"] for g in ref["themeResults"]] != [120,150,0,180]:
        raise ValueError("Different maximum spread")


def audit(folder, verify):
    ref, model = (read(folder, name) for name in ("reference", "model"))
    coverage(ref, model)
    if folder.resolve() == HERE:
        if (HERE / "order.svg").read_bytes() != svg(ref).encode():
            raise ValueError("The figure differs from the recorded game example")
        lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        for row in order_rows(ref, model):
            if lines.count(row) != 1:
                raise ValueError(f"Expected one row {row}")
    return panels(folder, HERE, "expedition", "rooms", GRIDS, 3328573, 24000, EXTRA, NAMES, verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    show(*audit(args.directory, args.verify_sources))
    print("PASS rooms coverage and both panels")
