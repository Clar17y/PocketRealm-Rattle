"""Recompute the party tables and check the saved game, model and build records."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from check_series import check, report
from tables import verify_tables

LABELS = {"game": "Game projection", "numeric": "Numeric Node", "rust": "Rust", "rattle": "Rattle"}
GRIDS = {
    "ordered": ("5943b6609acf5e7098959f1dd6e4d9f4652c68421df5a979fb7b73f87137bbf4",
                "44ca5e3dc79afe63673d10e40f3eec965f49d9cd716c91dee6ba01692ddc200d"),
    "shuffled": ("b6d1e4268a73ceefc1e338c2fff5fedaccaa64cca8ba89d218caeb972d1c5bf1",
                 "860cfebce4cec9fee236c21c20118c77da6c432002977d7a061e3f255ed29dff"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py",
           "inventory/pinned.mjs", "measure/combat.mjs", "threat/game.mjs", "actions/game.mjs"}
for crate in ("participants", "actions"):
    SOURCES.update(crate + "/" + path for path in ("BUILD.bazel", "src/lib.rt", "specs/Lib.antt",
                   "proofs/Lib.antt", "proofs/Invariants.antt"))
SOURCES.update("participants/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "replay/BUILD.bazel", "replay/src/main.rt", "replay/proofs/Lib.antt"))
BUILDERS = {"participants/contrast.py", "participants/controls.py", "measure/mutations.py"}


def read(folder, name):
    return json.loads((folder / f"{name}.json").read_bytes())


def coverage(ref, model):
    counts = dict(groups=20000, actors=83804, live=70105, dead=13699, writes=490735,
                  forced=20944, exhausted=35810, alternate=4175, missingIntended=22709,
                  missingForced=6836, reordered=48077, reorderedId=14152, checksum=30074570903)
    if any(ref[k] != v for k, v in counts.items()):
        raise ValueError("Unexpected game counts")
    if (ref["live"] + ref["dead"] != ref["actors"] or ref["writes"] != 7 * ref["live"]
            or ref["conditions"] != [7784, 7743, 7883, 7687, 7729, 7759, 7852, 7786, 7882]
            or sum(ref["conditions"]) != ref["live"]
            or ref["reasons"] != [34295, 3967, 7873, 8097, 15873]
            or sum(ref["reasons"][1:]) != ref["exhausted"]
            or ref["missingIntended"] != ref["missingForced"] + ref["reasons"][4]):
        raise ValueError("Inconsistent coverage")
    if model != dict(groups=ref["groups"], actors=ref["actors"], mismatches=0, stale=ref["dead"],
                     missing_definition=ref["missingIntended"], sorted_changes=ref["reordered"],
                     sorted_action_changes=ref["reorderedId"], without_pin_changes=ref["forced"],
                     fallback_bytes=112):
        raise ValueError("Model comparison changed")
    examples = ref["examples"]
    missing = examples["missingPinnedDead"]
    if missing["result"] != [3, 1, 1, 1, 3, 1, 4, 0, 1, 0, 1, 3, 1, 0, 0, *missing["rows"][2]["old"]]:
        raise ValueError("Unexpected fallback, pin or dead result")
    order = examples["arrayOrder"]
    if (order["result"][1], order["sorted"][1]) != (2, 4):
        raise ValueError("Sorting example changed")
    if examples["named"]["result"][1::7] != [3, 3] or examples["rounded"]["result"][1] != 3:
        raise ValueError("Condition example changed")
    fallback = ref["fallback"]
    keys = ("id", "name", "description", "actionType", "category", "scalingStat")
    body = "".join(fallback[k] for k in keys).encode("ascii")
    if (len(body) != model["fallback_bytes"] or fallback["cost"] != {"stamina": 0, "mana": 0}
            or fallback["damageReductionPercent"] != 0.35
            or sha256(body).hexdigest() != "a4d7005b49b857e298e1d45652632f4e532a0cfd30e07be4d11af6b1a401e3af"):
        raise ValueError("Unexpected defend definition")


def comparison_row(order, data):
    samples = data[order]["warm_ns"]

    def times(rows):
        return [median(s[k] for s in rows) / 1e6 for k in ("initial", "rattle")]

    before, after = times(samples)
    blocks = (times(samples[i:i+16]) for i in range(0, 128, 16))
    gains = [100 * (1 - b/a) for a, b in blocks]
    wins = sum(s["rattle"] < s["initial"] for s in samples)
    return (f"| {order.title()} | {before:.3f} | {after:.3f} | {100*(1-after/before):.1f}% | "
            f"{min(gains):.1f}–{max(gains):.1f}% | {wins}/128 |")


def audit(folder, verify):
    data, other = (read(folder, name) for name in ("timing", "contrast"))
    check(data, tuple(LABELS), 20000, 30074570903, GRIDS, SOURCES, verify_files=verify)
    check(other, ("numeric", "rust", "initial", "rattle"), 20000, 30074570903, GRIDS, SOURCES)
    for key in ("source_sha256", "compiler_sha256", "cpu", "node", "rustc", "rust_flags"):
        if other[key] != data[key]:
            raise ValueError(f"Changed comparison setting {key}")
    shared = data["binary_sha256"]
    if (shared["numeric"] != shared["game"]
            or any(other["binary_sha256"][k] != shared[k] for k in ("numeric", "rust", "rattle"))):
        raise ValueError("Different shared executables")
    builders = other["builder_sha256"]
    if set(builders) != BUILDERS:
        raise ValueError("Unexpected comparison builders")
    for name, digest in builders.items():
        if not re.fullmatch("[0-9a-f]{64}", digest) or (verify and sha256((ROOT/name).read_bytes()).hexdigest() != digest):
            raise ValueError(f"Invalid or changed builder {name}")
    build = read(HERE, "build")
    if other["initial_sha256"] != build["initial_kernel_sha256"]:
        raise ValueError("Different original kernel")
    ref = read(folder, "reference")
    coverage(ref, read(folder, "model"))
    if folder.resolve() == HERE:
        if (build["kernel_sha256"] != data["source_sha256"]["participants/src/lib.rt"]
                or build["replay_sha256"] != data["source_sha256"]["participants/replay/src/main.rt"]
                or build["binary_sha256"] != shared["rattle"]
                or build["initial_binary_sha256"] != other["binary_sha256"]["initial"]):
            raise ValueError("Differs from the original builds")
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        verify_tables(data, LABELS, text)
        for order in GRIDS:
            if text.splitlines().count(comparison_row(order, other)) != 1:
                raise ValueError(f"Incorrect {order} comparison")
            samples = data[order]["warm_ns"]
            for key in ("game", "numeric"):
                ratio = median(s[key] for s in samples) / median(s["rattle"] for s in samples)
                if f"{ratio:.2f}×" not in text:
                    raise ValueError(f"Missing {order} {key} ratio")
            wins = sum(s["rust"] < s["rattle"] for s in samples)
            if f"{wins} of {len(samples)} {order}" not in text:
                raise ValueError(f"Incorrect {order} comparison count")
        for key in ("actors", "live", "dead", "writes", "reordered", "reorderedId", "missingIntended", "missingForced"):
            if f"{ref[key]:,}" not in text:
                raise ValueError(f"Missing sample count for {key}")
    return data, other


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    data, other = audit(args.directory, args.verify_sources)
    report(data, tuple(LABELS))
    for order in GRIDS:
        print(comparison_row(order, other))
    print("PASS party coverage, fallback and matched scan comparisons")
