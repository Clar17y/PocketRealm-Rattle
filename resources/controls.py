from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "round-level": ("compute_level", "(a + b + c) / 3", "(a + b + c + 2) / 3"),
    "floor-elapsed": ("compute_gain", "fp_u64(elapsed) / fp_u64(1000)", "fp_u64(elapsed / 1000)"),
    "all-recovering": ("compute_current", "kind == 0 && recovering == 1", "recovering == 1"),
    "fifth-hp": ("compute_exit_hp", "cap / 4", "cap / 5"),
    "floor-hp": ("compute_credit", "        amount\n", "        amount.floor()\n"),
    "free-full": ("compute_used", "if 0 < turns { 1 } else { 0 }", "0"),
    "cap-used": ("compute_used", "if needed < floor_used", "if needed > turns { turns } else if needed < floor_used"),
    "tax-down": ("compute_inflated", "quotient.ceil()", "quotient.floor()"),
}

ALTERNATE = [("clamp_added", """    let total: u64 = (stored as u64) + (gain as u64);
    let limit: u64 = cap as u64;
    let clamped: u64 = if total < limit { total } else { limit };
    clamped as u32""", """    stored.saturating_add(gain).min(cap)""")]


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "resources", "equivalent", ALTERNATE, replay=True)
        prove_and_replay([Path("resources"), other], "resources", {g: g for g in ("pools", "rest", "tax")})
        for name, change in FAULTS.items():
            goals = ["returns-clause-exact"]
            examples = goals if name in ("round-level", "fifth-hp") else []
            reject(parent, "resources", name, change, goals, examples)


if __name__ == "__main__":
    main()
