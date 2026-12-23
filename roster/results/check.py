"""Recompute the roster measurements, coverage and table entries without a compiler."""
import argparse
from hashlib import sha256
import re
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game projection", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("77166f23ae6a44ac805e48c5b281f2d17797b6d920f053049e8cd4c5881c3617",
                "610ce61afe112af56499cf49bb9327983d76cd84b13cf4834182c240bdf78ed4"),
    "shuffled": ("9a63be259cefc2a7766fdd0b82f7d56942819a0d736c7572f72b0db915902788",
                 "f4da4fcea9b10ab1902b9f3f05db5f5763f5bf912dfbf45201aa8d5f7e124b2b"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "spawns/game.mjs", "spawns/BUILD.bazel", "spawns/src/lib.rt", "spawns/specs/Lib.antt", "spawns/proofs/Lib.antt", "spawns/proofs/Invariants.antt", "roster/proofs/Invariants.antt"}
SOURCES.update("roster/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 50000, 178056738767569, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    counts = dict(trips=50000, edges=131118, retained=100201, empty=19527, firstFallback=2182,
                  missingHighest=8920, nonpositivePick=0, pairs=65536, changed=10923, checksum=data["checksum"])
    if any(summary[k] != value for k, value in counts.items()):
        raise ValueError("Unexpected travel coverage")
    for name, source in (("trips","trips"), ("edges","edges"), ("retained","retained"), ("empty","empty"),
                         ("fallback","firstFallback"), ("missing_top","missingHighest"), ("changed","changed")):
        if model[name] != summary[source]:
            raise ValueError(f"Independent model differs on {name}")
    if (model["no_unlocked"], model["mobs"], model["shortcut_mobs"]) != (9362, 300425, 55577):
        raise ValueError("Unexpected shortcut coverage")
    if (model["mismatches"], model["fallback_after_exclusion"], model["altered_by_promoting_lower"],
            model["negative_zero_weights"]) != (0, 1363, 3738, 15):
        raise ValueError("Changed weight or selection comparisons")
    if (summary["before"] != [21845,43691] or summary["after"] != [32768,32768]
            or summary["before"][1]-summary["after"][1] != summary["changed"]):
        raise ValueError("Unexpected paired distribution")
    examples = summary["examples"]
    before, after = examples["before"], examples["after"]
    if ([before["top"], before["chosen"], after["top"], after["chosen"]] != [2,2,3,1]
            or before["positions"] != after["positions"] or before["draw"] != after["draw"]
            or before["weightBits"] != [str(0x3ff0000000000000), str(0x4000000000000000)]
            or after["weightBits"] != [str(0x3ff0000000000000)]*2):
        raise ValueError("Missing-top example changed")
    fallback = examples["fallback"]
    if (fallback["positions"], fallback["hit"], fallback["chosen"], fallback["used"]) != ([2,3],0,2,0):
        raise ValueError("Wrong original fallback")
    if (examples["negativeZero"]["weightBits"] != [str(1 << 63)]*2
            or examples["zeroDraw"]["hit"] != 1 or examples["zeroDraw"]["used"] != 1):
        raise ValueError("Incorrect sign or exact-zero draw")


def compare(other, data, build, verify):
    check(other, ("numeric","rust","shortcut","rattle"), 50000, 178056738767569, GRIDS, SOURCES)
    for name in ("source_sha256", "compiler_sha256", "node", "rustc", "rust_flags", "cpu"):
        if other[name] != data[name]:
            raise ValueError(f"Different comparison setting {name}")
    if any(other["binary_sha256"][k] != data["binary_sha256"][k] for k in ("numeric","rust","rattle")):
        raise ValueError("Different shared executable")
    if any(other[k] != build[k] for k in ("shortcut_sha256", "proof_sha256")):
        raise ValueError("Different shortcut or proof")
    builders = other["builder_sha256"]
    if set(builders) != {"roster/contrast.py", "roster/shortcut.py", "roster/Shortcut.antt",
                         "measure/mutations.py", "measure/phase_benchmark.py"}:
        raise ValueError("Unexpected comparison builders")
    for name,digest in builders.items():
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Invalid builder digest")
        if verify and sha256((HERE.parents[1]/name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Different comparison source {name}")


def comparison_row(label, order, data):
    samples = data[order]["warm_ns"]
    def typical(rows, name):
        return median(s[name] for s in rows) / 1e6
    node,rust,full,fast = (typical(samples,k) for k in ("numeric","rust","rattle","shortcut"))
    groups = [samples[i:i+16] for i in range(0,128,16)]
    savings = [100*(1-typical(g,"shortcut")/typical(g,"rattle")) for g in groups]
    wins = sum(s["shortcut"] < s["numeric"] for s in samples)
    return (f"| {label} | {order} | {node:.3f} | {rust:.3f} | {full:.3f} | {fast:.3f} | "
            f"{100*(1-fast/full):.1f}% | {min(savings):.1f}–{max(savings):.1f}% | {wins}/128 |")


def audit_text(data, text):
    verify_tables(data, LABELS, text)
    for grid in GRIDS:
        values = data[grid]["warm_ns"]
        baseline = median(row["rattle"] for row in values)
        for engine in ("game", "numeric"):
            ratio = median(row[engine] for row in values) / baseline
            if f"{ratio:.2f}×" not in text:
                raise ValueError(f"Missing {grid} {engine} ratio")
        wins = sum(row["rust"] < row["rattle"] for row in values)
        if f"{wins} of {len(values)} {grid}" not in text:
            raise ValueError(f"Incorrect {grid} comparison count")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data, summary, model = [json.loads((args.directory / f"{name}.json").read_text(encoding="utf-8"))
                            for name in ("timing", "reference", "model")]
    validate(data, summary, model, args.verify_sources)
    build = json.loads((HERE / "build.json").read_bytes())
    contrast = json.loads((args.directory / "contrast.json").read_bytes())
    compare(contrast, data, build, args.verify_sources)
    report(data, tuple(LABELS))
    for order in GRIDS:
        print(comparison_row("First", order, contrast))
    if args.directory.resolve() == HERE:
        repeat = json.loads((HERE / "repeat.json").read_bytes())
        compare(repeat, data, build, args.verify_sources)
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        for label, panel in (("First",contrast), ("Repeat",repeat)):
            if panel["binary_sha256"]["shortcut"] != build["shortcut_binary_sha256"]:
                raise ValueError("Different shortcut executable")
            for order in GRIDS:
                if text.splitlines().count(comparison_row(label,order,panel)) != 1:
                    raise ValueError("Wrong shortcut comparison row")
        if build["replay_sha256"] != data["source_sha256"]["roster/replay/src/main.rt"]:
            raise ValueError("Different replay adapter")
        if (build["kernel_sha256"] != data["source_sha256"]["roster/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        samples = [s for panel in (contrast, repeat) for grid in GRIDS for s in panel[grid]["warm_ns"]]
        for key in ("numeric", "rattle"):
            wins = sum(s["shortcut"] < s[key] for s in samples)
            if f"{wins} " not in text or len(samples) != 512:
                raise ValueError(f"Wrong comparison wins for {key}")
        for key in ("shortcut_mobs", "no_unlocked", "fallback_after_exclusion", "changed"):
            if f"{model[key]:,}" not in text:
                raise ValueError(f"Missing {key} count")
        audit_text(data, text)
        print("PASS timing tables and selected summary counts")
