"""Check individual rule violations and a behavior-preserving alternative."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "wrong-potion": ("compute_family", "k == 14", "k == 13"),
    "ignore-exhaustion": ("effective", "0 < exhausted", "1 < exhausted"),
    "early-regen": ("ready", "turn == 1", "turn == 0"),
    "initiative-tie": ("lead", "left < right", "left <= right"),
    "biased-die": ("die", "compute_offset(20", "compute_offset(19"),
    "draw-on-twenty": ("check", "roll == 20 {\n        0", "roll == 21 {\n        0"),
    "inclusive-hit": ("check", "draw < 500", "draw <= 500"),
    "add-channel": ("compute_scaled", "base * multiplier", "base + multiplier"),
    "ignore-piercing": ("compute_armour", "effective_physical / 2", "effective_physical"),
    "zero-defend": ("compute_final", "if reduced < 1 { 1 }", "if reduced < 1 { 0 }"),
    "double-leech": ("compute_heal", "damage / 4", "damage / 2"),
    "weak-poison": ("compute_poison", "5 + damage / 5", "4 + damage / 5"),
    "reorder-refresh": ("refresh", "remaining == 0", "remaining <= 1"),
    "halve-tick-room": ("compute_restored", "missing + extra", "missing + extra / 2"),
    "lose-double-death": ("outcome", "if b == 0 { 3 }", "if b == 0 { 2 }"),
    "late-timeout": ("outcome", "turn < 100", "turn <= 100"),
}

ALTERNATE = [
    ("effective", "if 0 < exhausted {\n        0\n    } else if 11 < wanted", "if exhausted > 0 || wanted > 11"),
    ("compute_channel", "if k == 5 {\n        1\n    } else if k == 6", "if k == 5 || k == 6"),
    ("refresh", "if remaining == 0 { stamp } else { previous }", "if remaining > 0 { previous } else { stamp }"),
]


def goals(name):
    clause = {"draw-on-twenty":"used","inclusive-hit":"hit"}.get(name,"exact")
    expected = ["returns-clause-"+clause]
    witnesses = {"initiative-tie","ignore-piercing","weak-poison","reorder-refresh",
                 "lose-double-death","late-timeout"}
    return expected,expected if name in witnesses else []


def malformed_inputs():
    binary = ROOT / "bazel-bin/duel/replay/replay"
    with (ROOT / "ordered/duel/battle.in").open() as stream:
        sample = stream.readline().rstrip().split("\t")
    cases = [sample[:-1],sample+["1"]]
    for column,value in ((0,"0"),(1,"0"),(4,"31"),(6,"101"),(7,"0"),(8,"2"),
                         (9,"15"),(11,"-1"),(21,"1000"),(820,"a"),(822,"")):
        row = sample.copy()
        row[column] = value
        cases.append(row)
    for i,row in enumerate(cases):
        run = subprocess.run([binary,"battle"],input=("\t".join(row)+"\n").encode(),capture_output=True)
        if run.returncode==0 or run.stdout:
            raise ValueError(f"Malformed battle {i} produced output or succeeded")
    print(f"PASS {len(cases)} malformed or out-of-range inputs refused")


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"duel","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("duel"),alt],"duel",{"battle":"battle","effect":"battle"})
        malformed_inputs()
        for name,edit in FAULTS.items():
            reject(parent,"duel",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/duel/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
