"""Check the XP record and regenerate both timing tables without a compiler."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {
    "linear": {"game": "Game calculators", "numeric": "Numeric Node", "rust": "Rust linear", "rattle": "Rattle linear"},
    "search": {"rust": "Rust linear", "rust_binary": "Rust binary", "rattle": "Rattle linear",
               "rattle_binary": "Rattle binary"},
}
GRIDS = {
    "ordered": ("21405422799d3013ff988d27a9106d9de48b35e845a0570b104a1e5bf6d12228",
                "a760aac28b527a1f926b090bac4737ef1b59a0359f036a5a3993cba38f188360"),
    "shuffled": ("9c1252fad227b57868c53c301d6c4fb9553853b5043c19aa3d3021c3bb755192",
                 "7bae5d24636217b4a08b7e402eb4e7534fbdec2bec6b692a1efb98613c2246d6"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/mutations.py", "inventory/pinned.mjs"}
SOURCES.update("progression/" + p for p in (
    "bench.rs", "bench.mjs", "game.mjs", "benchmark.py", "BUILD.bazel", "src/lib.rt", "specs/Lib.antt",
    "proofs/Lib.antt", "proofs/Invariants.antt", "replay/BUILD.bazel", "replay/src/main.rt",
    "replay/proofs/Lib.antt", "binary/Invariants.antt", "binary/lookup.rt", "alternate.py"))
FAULTS = {"charge-level-one", "reject-equal", "late-reset", "floor-gain", "boost-window",
          "clamp-window", "skip-relevel", "base-character"}


def validate(linear, search, reference, model, verify_sources):
    for data, panel in ((linear, "linear"), (search, "search")):
        if data["panel"] != panel:
            raise ValueError("Wrong benchmark panel")
        check(data, tuple(LABELS[panel]), 200000, 366720378835872, GRIDS, SOURCES, verify_files=verify_sources)
    for key in ("source_sha256", "compiler_sha256", "alternate_sha256", "cpu", "rustc", "rust_flags", "rust_build_ns"):
        if linear[key] != search[key]:
            raise ValueError(f"Different {key} between panels")
    a, b = linear["binary_sha256"], search["binary_sha256"]
    if (a["game"] != a["numeric"] or a["rust"] != b["rust"] or b["rust"] != b["rust_binary"]
            or a["rattle"] != b["rattle"]):
        raise ValueError("Inconsistent executable identities")
    if verify_sources:
        sys.path.insert(0, str(HERE.parent))
        from alternate import lookup
        generated = lookup((HERE.parent / "src/lib.rt").read_text(encoding="utf-8"))
        if hashlib.sha256(generated.encode()).hexdigest() != search["alternate_sha256"]:
            raise ValueError("Binary search source differs")
    for key, value in (("curve", 1000502), ("grants", 200000)):
        if model[key] != value or reference[key] != value:
            raise ValueError(f"Wrong {key} coverage")
    if (reference["directed"], reference["skills"], reference["windows"]) != (143282, 15, 2):
        raise ValueError("Unexpected reference parameters")
    if reference["distribution"] != dict(reset=44040, capped=56124, newlyOverCap=42376, boostOnlyLevel=2964,
                                         boostedWindowDifference=133400, multiLevel=50704,
                                         positiveRawRoundedToZero=12825, staleHighLevel=4738, boostClipped=37073):
        raise ValueError("Different grant distribution")
    if (model["mismatches"] or model["threshold_probes"] != 2 or set(model["witnesses"]) != FAULTS
            or any(w["expected"] == w["changed"] for w in model["witnesses"].values())):
        raise ValueError("Model mismatch or missing fault witness")
    if (model["exact_percent_changes"], model["skill_level_changes"], model["character_gain_changes"],
            model["lookups_at_most_10"], model["lookups_at_100"]) != (1832, 0, 838, 389635, 24164):
        raise ValueError("Unexpected lookup or percentage comparison")
    if model["first_change"] != dict(row=5, base=10000, guild=13, shop=0, actual=11299, ideal=11300):
        raise ValueError("Missing boost discrepancy")
    edge = reference["thresholdProbe"]
    if (edge["before"] != [1, 155, 2, 0, 100, 15, 0, 0, 1, 0, 0, 0, 0]
            or edge["first"][8:12] != [114, 269, 2, 0] or edge["second"][8:12] != [1, 270, 3, 1]
            or edge["after"] != [1, 269, 2, 100, 1, 0, 0, 34, 1, 0, 0, 1, 0]):
        raise ValueError("Unexpected threshold transition")


def recorded(linear, search):
    build = json.loads((HERE / "build.json").read_text())
    if (build["kernel_sha256"] != linear["source_sha256"]["progression/src/lib.rt"]
            or build["alternate_sha256"] != search["alternate_sha256"]
            or build["linear_binary_sha256"] != linear["binary_sha256"]["rattle"]
            or build["search_binary_sha256"] != search["binary_sha256"]["rattle_binary"]):
        raise ValueError("Build differs from the timed programs")
    text = (HERE / "REPORT.md").read_text(encoding="utf-8")
    for data in (linear, search):
        verify_tables(data, LABELS[data["panel"]], text)
    for data, a, b in ((linear, "game", "rattle"), (linear, "numeric", "rattle"),
                       (search, "rattle", "rattle_binary"), (search, "rust_binary", "rust")):
        ratios = []
        for order in GRIDS:
            rows = data[order]["warm_ns"]
            ratio = median(x[a] for x in rows) / median(x[b] for x in rows)
            ratios.append(f"**{ratio:.2f}×**")
        if " and ".join(ratios) not in text:
            raise ValueError(f"Missing ordered and shuffled comparison for {a} vs {b}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    panels = {name: json.loads((args.directory / f"{name}.json").read_text()) for name in LABELS}
    reference, model = [json.loads((args.directory / f"{name}.json").read_text()) for name in ("reference", "model")]
    validate(**panels, reference=reference, model=model, verify_sources=args.verify_sources)
    for name, data in panels.items():
        report(data, tuple(LABELS[name]))
    if args.directory.resolve() == HERE:
        recorded(**panels)
        print("PASS both panels, builds, counts and recorded timing tables")
