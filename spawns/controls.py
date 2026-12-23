"""Local edits must fail the corresponding proof and no unrelated goals."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject
from diagnostics import challenge_logs

FAULTS = {
    "unlock-tie": ("eligible","threshold <= progress","threshold < progress"),
    "cap-tie": ("advance","limit < k","limit <= k"),
    "same-tier": ("other","k == 0 || k == highest","k == 0"),
    "wrong-tier": ("weight","tier == highest","tier != highest"),
    "always-double": ("weight","if 0 < several","if 0 <= several"),
    "lower-overflow": ("displace","biased < low + 2 {\n        selected","biased < low + 2 {\n        low"),
    "upper-overflow": ("displace","high + 2 < biased {\n        high","high + 2 < biased {\n        selected"),
    "draw-on-empty": ("displace","if high == 0 { 0 } else { 1 }","1"),
    "tier-tie": ("shift","draw < b","draw <= b"),
    "direct-fallback": ("select_band","        current_match","        best"),
    "keep-negatives": ("positive","fp(0).max(x)","x"),
    "picker-tie": ("first_hit","roll <= fp(0)","roll < fp(0)"),
    "zero-roll": ("pick","draw * total","fp(0) * total"),
}

ALTERNATE = [
    ("advance","if limit < k {\n        best\n    } else {\n        best.max(k)",
     "if k <= limit {\n        best.max(k)\n    } else {\n        best"),
    ("other","if k == 0 || k == highest { 0 } else { 1 }",
     "if k != 0 && k != highest { 1 } else { 0 }"),
    ("first_hit","if roll <= fp(0)","if fp(0) >= roll"),
]


def goals(name):
    special = {"lower-overflow":"tier", "upper-overflow":"tier", "draw-on-empty":"used", "zero-roll":"index"}
    goal = "loop-x-preserved" if name == "picker-tie" else "returns-clause-" + special.get(name,"exact")
    return [goal], [goal] if name in ("cap-tie","same-tier") else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"spawns","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("spawns"),alt],"spawns",{x:x for x in ("pick","shift","pool")})
        for name,edit in FAULTS.items():
            reject(parent,"spawns",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/spawns/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
