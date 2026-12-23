"""Challenge admission, shape, color and award postconditions."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "short-wheel": ("spin","37u32","36u32"),
    "zero-red": ("color","if n == 0 {\n        0","if n == 0 {\n        1"),
    "color-switch": ("color","n < 19","n < 18"),
    "no-zero-three": ("check_pair","y < 4","y < 3"),
    "row-wrap": ("check_pair","x % 3 == 0","x % 3 == 2"),
    "corner-column": ("check_square","a % 3 == 0","a % 3 == 1"),
    "duplicate-middle": ("check_corner","i.min(j)","i.max(j)"),
    "invalid-group": ("check_band","a < 4","a < 3"),
    "max-exclusive": ("check_reason","1000 < amount","1000 <= amount"),
    "column-offset": ("check_includes","1 + (n - 1) % 3","1 + n % 3"),
    "net-payment": ("compute_factor","        36","        35"),
    "closing-tie": ("compute_gate","elapsed < 50000","elapsed <= 50000"),
    "reject-twelfth": ("compute_gate","count < 12","count < 11"),
    "no-debit": ("compute_remaining","balance - amount","balance"),
}

ALTERNATE = [
    ("check_band","if a == 0 {\n        err\n    } else if a < 4","if a >= 1 && a <= 3"),
    ("check_reason","if integer == 0 || amount == 0","if amount == 0 || integer == 0"),
    ("compute_remaining","balance - amount","balance.saturating_sub(amount)"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    if name == "no-debit":
        expected.append("returns-clause-accepted_debit")
    examples = {"zero-red","color-switch","duplicate-middle","net-payment","no-debit"}
    return expected,expected if name in examples else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"roulette","alternate",ALTERNATE,replay=True)
        modes = {x:x for x in ("bet","spin","ledger")}
        prove_and_replay([Path("roulette"),alt],"roulette",modes)
        for name,edit in FAULTS.items():
            reject(parent,"roulette",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/roulette/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
