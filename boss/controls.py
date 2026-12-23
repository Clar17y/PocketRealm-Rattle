"""Single-function proof challenges, including the first specification error."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "v1-waiver": ("family_of","if k == 11 { 0 } else { 1 }",
                  "if k == 11 { 0 } else if k == 13 { 2 } else { 1 }"),
    "short-taunt": ("taunt_of","if k == 8 { 2 }","if k == 8 { 1 }"),
    "hit-tie": ("hit_of","draw < frac(1, 2)","draw <= frac(1, 2)"),
    "roll-on-twenty": ("check_draw_of","if die == 20","if die == 21"),
    "critical-miss": ("critical_of","if success == 0 { 0 } else { recorded }","recorded"),
    "ignore-magic": ("armor_of","} else if magic == 1","} else if magic == 2"),
    "weak-rally": ("buffs","15 * rallies","14 * rallies"),
    "missing-area": ("area_of","code == 5","code == 8"),
    "wrong-stance": ("incoming_of","if action == 5","if action == 4"),
    "skip-defence-buff": ("defence_of","physical + added","physical"),
    "debuff-strike": ("reply_scale_of","code < 4","code < 5"),
    "defend-zero": ("taken_of","1u32.max(reduced)","reduced"),
    "all-absorbed": ("absorbed_of","if holder == 1 { damage } else { 0 }","damage"),
    "revive": ("close","if hp == 0 {\n        0","if hp == 0 {\n        500"),
}

ALTERNATE = [
    ("armor_of","if k == 2 {\n        50\n    } else if magic == 1","if k == 2 || magic == 1"),
    ("target_of","if boss_hp == 0 {\n        0\n    } else if hp == 0","if boss_hp == 0 || hp == 0"),
    ("close","if hp == 0 {\n        0\n    } else if code == 6","if hp > 0 && code == 6"),
]


def goals(name):
    extra = {"v1-waiver":"bound","roll-on-twenty":"natural_twenty","critical-miss":"miss_zero",
             "defend-zero":"defend_min_one","revive":"dead_never_revived"}
    expected = ["returns-clause-bonus" if name == "weak-rally" else "returns-clause-exact"]
    if name in extra:
        expected.append("returns-clause-"+extra[name])
    examples = {"short-taunt","critical-miss","skip-defence-buff","all-absorbed","revive"}
    return expected,expected if name in examples else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"boss","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("boss"),alt],"boss",{"round":"round","potion":"round","limits":"round"})
        for name,edit in FAULTS.items():
            reject(parent,"boss",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/boss/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
