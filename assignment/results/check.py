"""Check the saved assignment results and all three benchmark panels."""
import argparse
from hashlib import sha256
import re
from statistics import median
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from check_phase import panels, read, show
from check_series import check
from tables import verify_tables

GRIDS = {
    "ordered": ("050baea956453ed26d81d8996a48312483bbb00e5b1ac4d3a80b5b129da42b78",
                "e0f6b063a5d026144c417903f502df57c154a3fb528f4e0d0bd600bd5eab0d67"),
    "shuffled": ("9f365d987c424b930ccb377bc4276458a91d5de866c4697df8f36a935fab558c",
                 "22bb93f5eb7d25051a05a5e0cb826e6e90ea803d1b462b785efc6f3cd8fd5e0d"),
}
NAMES = {"rust": "Rust", "native": "Rattle step", "rattle": "Rattle assignment"}
EXTRA = ["assignment/proofs/Invariants.antt"]


def rows(ref):
    names = ("pairs", "changed", "lost", "sameTotal", "fewer", "extra")
    counts = [[group[name] for name in names] for group in (ref["bySize"][str(i)] for i in range(1, 5))]
    counts.append([sum(column) for column in zip(*counts, strict=True)])
    return [f"| {size} | " + " | ".join(f"{v:,}" for v in row) + " |"
            for size, row in zip((1, 2, 3, 4, "All"), counts, strict=True)]


def coverage(ref, model):
    if any(ref[k] != model[k] for k in ("rows", "layouts", "draws", "bosses", "bySize")):
        raise ValueError("Game and model differ")
    if (ref["rows"], ref["layouts"], ref["draws"], ref["bosses"]) != (22287, 332, 308827, 7594):
        raise ValueError("Unexpected supplemental grid")
    if model["originals"] != {"site": 50000, "mask": 393226} or model["mismatches"] != 0:
        raise ValueError("Original inputs changed")
    if set(ref["bySize"]) != {"1", "2", "3", "4"} or len(ref["zeroChance"]) != 4:
        raise ValueError("Missing sizes")
    for n, layouts in enumerate((3, 9, 64, 256), 1):
        g = ref["bySize"][str(n)]
        elites = layouts * max(0, n-2)
        if (g["pairs"] != layouts*32 or ref["zeroChance"][n-1] != dict(
                rooms=n, layouts=layouts, elites=elites, elitesWithBoss=elites,
                bosses=layouts if n>=3 else 0)):
            raise ValueError(f"Unexpected zero-chance experiment for {n} rooms")
    if rows(ref)[-1] != "| All | 10,624 | 6,258 | 436 | 375 | 0 | 9,356 |":
        raise ValueError("Incorrect paired totals")
    if model["more_elites_but_lost_a_slot"] != 61:
        raise ValueError("Changed slot comparison")
    moved = ref["examples"]["moved"]
    if (moved["lengths"] != [2, 2, 2] or moved["rolls"] != [0.8]*4+[0.15, 0.8] or moved["promo"] != 0.35
            or moved["low"] != [7, 0, 1, 0, 0, 0, 0, 0, 0, 1]
            or moved["high"] != [7, 0, 1, 0, 0, 0, 0, 0, 1, 0]):
        raise ValueError("Different movement example")


def check_expanded(folder, game, verify):
    data = read(folder, "expanded")
    labels = {"game": "Game projection", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle assignment"}
    common = game["source_sha256"]
    check(data, tuple(labels), 50000, 378906151, GRIDS, set(common) | {"assignment/expanded.py"},
          verify_files=verify)
    if (any(game[k] != data[k] for k in ("cpu", "node", "rustc", "compiler_sha256", "rust_flags"))
            or any(data["source_sha256"][k] != digest for k, digest in common.items())):
        raise ValueError("Different source files or settings in expanded comparison")
    executables = data["binary_sha256"]
    if (executables["rattle"] != game["binary_sha256"]["rattle"]
            or executables["numeric"] != executables["game"]
            or executables["game"] != game["binary_sha256"]["game"]):
        raise ValueError("Different runtime or Rattle worker in expanded comparison")
    generated = data["generated_sha256"]
    if set(generated) != {"bench.rs", "bench.mjs"} or any(
            not re.fullmatch("[0-9a-f]{64}", digest) for digest in generated.values()):
        raise ValueError("Incomplete expanded source record")
    if verify:
        sys.path.insert(0, str(HERE.parent))
        from expanded import programs
        if {k: sha256(s.encode()).hexdigest() for k, s in programs().items()} != generated:
            raise ValueError("Different generated Rust or Node control")
    if folder.resolve() == HERE:
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        verify_tables(data, labels, text)
        for order in GRIDS:
            samples = data[order]["warm_ns"]
            for name in ("numeric", "rust"):
                ratio = median(s["rattle"] for s in samples) / median(s[name] for s in samples)
                if f"{ratio:.2f}×" not in text or any(s[name] >= s["rattle"] for s in samples):
                    raise ValueError(f"Wrong {order} expanded result for {name}")


def audit(folder, verify):
    ref, model = (read(folder, name) for name in ("reference", "model"))
    coverage(ref, model)
    if folder.resolve() == HERE:
        lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        for row in rows(ref):
            if lines.count(row) != 1:
                raise ValueError(f"Expected one comparison row {row}")
    result = panels(folder, HERE, "roles", "assignment", GRIDS, 378906151, 50000, EXTRA, NAMES, verify)
    check_expanded(folder, result[0], verify)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    show(*audit(args.directory, args.verify_sources))
    print("PASS assignment coverage and all three panels")
