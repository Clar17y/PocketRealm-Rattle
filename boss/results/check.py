"""Recompute the boss measurements, coverage and table entries without a compiler."""
import argparse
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
    "ordered": ("9f34f3933205cbefeb445e807ef70a6b573c0bdb9d987a3b75ba6de8ec598ff1",
                "5de2e9e2feb4d9833bb1603134fb5a75b5d385b47082a1e82e15d2a8d7e84174"),
    "shuffled": ("d4d474511581627063c3b24da5c77ed3a4c2034eb7243dc626d7c8a0853a78c8",
                 "4c894cc4e341ef20b741fa91feba951a3f8ee97460c78e1153f8ad5f974dfb74"),
}
SOURCES = {"measure/compare.py", "measure/matched.py", "measure/kernel_benchmark.py", "inventory/pinned.mjs",
           "measure/combat.mjs", "threat/game.mjs", "actions/proofs/Invariants.antt",
           "support/proofs/Invariants.antt", "threat/proofs/Invariants.antt"}
for crate in ("actions","damage","support","threat"):
    SOURCES.update(crate + "/" + path for path in ("BUILD.bazel","src/lib.rt","specs/Lib.antt","proofs/Lib.antt"))
SOURCES.update("boss/" + path for path in ("bench.rs", "bench.mjs", "game.mjs", "benchmark.py",
               "BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "replay/BUILD.bazel",
               "replay/src/main.rt", "replay/proofs/Lib.antt"))


def validate(data, summary, model, verify_sources):
    check(data, tuple(LABELS), 24000, 661928085, GRIDS, SOURCES, verify_files=verify_sources)
    if data["binary_sha256"]["game"] != data["binary_sha256"]["numeric"]:
        raise ValueError("Mismatched Node runtimes")
    expected = dict(rounds=24000, checksum=data["checksum"], participants=98637, defeats=429, wipes=156,
                    overkill=428, lateHits=78, healsAfterDefeat=120, targetedNoDamage=1117, debuffDamage=11815,
                    extraCredit=284672, halfThreat=45141, series=5519, continuations=15449, potionRows=505,
                    draws=[14031,12447,6996,6996,34369])
    if any(summary[k]!=v for k,v in expected.items()):
        raise ValueError("Incorrect round coverage")
    if sum(summary["actions"])!=98637 or sum(summary["replies"])!=24000:
        raise ValueError("Actor or boss count mismatch")
    if (model["rounds"],model["participants"],model["mismatches"],model["linked"],model["excess"],
            model["potion_rows"],model["potion_v1_changes"])!=(24000,98637,0,15449,284672,505,25):
        raise ValueError("Unexpected model or potion comparison")
    if (model["limit_rows"],summary["limitRows"],model["max_threat_half"],summary["maxThreatHalf"])!=(
            4032,4032,1000006250,1000006250):
        raise ValueError("Boundary grid changed")
    v1 = json.loads((HERE / "v1.json").read_text(encoding="utf-8"))
    if (not v1["verified"] or (v1["input_sha256"],v1["expected_sha256"])!=GRIDS["ordered"]
            or v1["actual_sha256"]!=model["v1_sha256"] or v1["mismatches"]!=183
            or model["v1_mismatches"]!=183 or v1["first_mismatch"]!=2817):
        raise ValueError("Failed v1 replay was changed")
    first = model["v1_example"]
    if (first["id"]!=2817 or first["row"][5:9]!=[320,0,0,13] or first["old"][10:12]!=[13,0]
            or first["expected"][10:12]!=[0,1] or first["expected"][18:20]!=[304,10]
            or first["old"][18:20]!=[295,5]):
        raise ValueError("First failed round changed")
    example = summary["examples"]
    if (example["overkill"]["record"][14::18]!=[100,500,0,0] or example["exactKill"]["record"][1]!=0
            or example["survivingHeal"]["record"][1]!=501 or example["weaken"]["record"][16:19]!=[1,1,0]):
        raise ValueError("Unexpected defeat, healing or zero-power damage")


def check_routes(results):
    probes = results["cases"]
    if len(results["credit"])!=6:
        raise ValueError("Missing cumulative damage comparisons")
    for i,case in enumerate(results["credit"]):
        history = [{"playerId":"p1-low","totalDamage":35+i//2},{"playerId":"p2-high","totalDamage":0}]
        winner = ["p2-high","p2-high","p1-low","p2-high","p1-low","p1-low"][i]
        if (case["history"]!=history[::-1 if i%2 else 1] or case["damage"]!=[6,42] or case["killedBy"]!=winner):
            raise ValueError("Unexpected historical damage or tie order")
    expected = {"firstLethalFollowedByHigherDamage": (1,[6,42],"p2-high"),
                "reverseParticipantOrder": (1,[42,6],"p2-high"),
                "oneNoDamageControl": (1,[6,0],"p1-low"),
                "rescaledToZeroBeforeCombat": (0,[0,0],None)}
    if set(probes)!=set(expected):
        raise ValueError("Unexpected boss service cases")
    for key,(hp,damage,killer) in expected.items():
        case = probes[key]
        handoff,proposal,lock = case["engineHandoff"],case["proposal"],case["lock"]
        if (case["initial"]["currentHp"]!=1 or case["scaled"]["maxHp"]!=300 or case["scaled"]["currentHp"]!=hp
                or handoff["bossHpIn"]!=hp or [p["damageDealt"] for p in handoff["perPlayer"]]!=damage
                or proposal["killedBy"]!=killer or proposal["summary"]["totalPlayerDamage"]!=sum(damage)
                or proposal["status"]!="defeated" or (lock["acquired"],lock["released"],lock["held"])!=(1,1,False)):
            raise ValueError(f"Invalid service evidence for {key}")
    if probes["rescaledToZeroBeforeCombat"]["initial"]["maxHp"]!=10000:
        raise ValueError("Incorrect original scaling denominator")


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
    check_routes(json.loads((args.directory / "routes.json").read_text(encoding="utf-8")))
    report(data, tuple(LABELS))
    if args.directory.resolve() == HERE:
        build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
        if (build["kernel_sha256"] != data["source_sha256"]["boss/src/lib.rt"]
                or build["binary_sha256"] != data["binary_sha256"]["rattle"]):
            raise ValueError("Build record differs from timed candidate")
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        audit_text(data,text)
        repeat = json.loads((HERE / "repeat.json").read_text(encoding="utf-8"))
        validate(repeat, summary, model, args.verify_sources)
        for field in ("cpu","node","rustc","rust_flags","compiler_sha256","binary_sha256","source_sha256"):
            if repeat[field] != data[field]:
                raise ValueError(f"Repeat changed {field}")
        for order in GRIDS:
            rows = repeat[order]["warm_ns"]
            for label in ("rust","rattle"):
                mid = median(group[label] for group in rows)/1e6
                if f"{LABELS[label]} {order} {mid:.3f} ms" not in text:
                    raise ValueError(f"Repeat median mismatch for {label} {order}")
        print("PASS timing tables and selected summary counts")
