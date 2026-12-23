"""Require proof rejection at named tick, amount and predicate obligations."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "hundred": ("scale_rate","100u32","99u32"),
    "round-down": ("scale_rate","product.round()","product.floor()"),
    "truncate-backward": ("count_ticks","(elapsed + 999) / 1000","elapsed / 1000"),
    "round-forward": ("count_ticks","        elapsed / 1000","        (elapsed + 999) / 1000"),
    "lose-carry": ("split_signed","carry_u64 + amount","amount"),
    "ignore-debt": ("split_signed","(0, amount - carry_u64)","(0, 0)"),
    "discard-fraction": ("decompose_hundredths","(credit, debt, progress)","(credit, debt, 0)"),
    "no-debit": ("decompose_hundredths","(credit, debt, progress)","(credit, 0, progress)"),
    "accept-fraction": ("valid","amount == amount.floor()","amount >= amount.floor()"),
    "exclusive-low": ("valid","low <= amount","low < amount"),
    "exclusive-high": ("valid","amount <= high","amount < high"),
}

ALTERNATE = [
    ("count_ticks","if backward == 0 {\n        elapsed / 1000\n    } else {\n        (elapsed + 999) / 1000",
     "if backward > 0 {\n        (elapsed + 999) / 1000\n    } else {\n        elapsed / 1000"),
    ("split_signed","} else if amount <= carry_u64 {\n        (carry_u64 - amount, 0)\n    } else {\n        (0, amount - carry_u64)",
     "} else {\n        (carry_u64.saturating_sub(amount), amount.saturating_sub(carry_u64))"),
    ("valid","if low <= amount","if amount >= low"),
]


def goals(name):
    pairs = {"lose-carry":("pos_exact","forward_sum"),"ignore-debt":("neg_exact","backward_sum"),
             "discard-fraction":("progress_exact","signed_sum"),"no-debit":("debt_exact","signed_sum")}
    expected = ["returns-clause-"+key for key in pairs.get(name,("exact",))]
    witnessed = name in pairs or name in ("truncate-backward","round-forward")
    return expected, expected if witnessed else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"accrual","alternate",ALTERNATE,replay=True)
        modes = {name:name for name in ("time","valid","rate")}
        prove_and_replay([Path("accrual"),alt],"accrual",modes)
        for name,edit in FAULTS.items():
            reject(parent,"accrual",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/accrual/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
