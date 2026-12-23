"""Require proof rejection across all six turnbridge operations and verify a valid alternative."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import BAZEL, confirm, package, reject

FAULTS = {
    "champion-rate": ("scaled_amount", "ticks * 110", "ticks * 100"),
    "backward-ticks": (
        "scaled_amount",
        "accrual::count_ticks(back, elapsed)",
        "accrual::count_ticks(0, elapsed)",
    ),
    "interval-drop-carry": (
        "interval",
        "accrual::split_signed(back, carry, scaled)",
        "accrual::split_signed(back, 0, scaled)",
    ),
    "accrued-swap-sign": ("accrued", "(credit, debt)", "(debt, credit)"),
    "progress-drop-carry": (
        "progress",
        "interval(back, elapsed, tier, carry)",
        "interval(back, elapsed, tier, 0)",
    ),
    "offset-no-cap": ("apply_offset", "if diff < cap_u64 { diff } else { cap_u64 }", "diff"),
    "offset-no-shortcut": ("apply_offset", "if pos < cap {", "if pos <= cap {"),
    "offset-drop-debt": ("apply_offset", "(0, low - high)", "(0, 0)"),
    "current-ignore-neg": (
        "current",
        "apply_offset(pos, neg, credit, debt, cap)",
        "apply_offset(pos, 0, credit, debt, cap)",
    ),
    "wait-floor-ceil": ("wait", "(need + 109) / 110", "need / 110"),
    "wait-over-ceil": ("wait", "(need + 99) / 100", "(need + 100) / 100"),
    "wait-full-zero": ("wait", "(1, 0, 0)", "(0, 0, 0)"),
    "spend-zero-null": ("spend", "(2, 0, 0)", "(1, 0, 0)"),
    "spend-allow-overdraft": ("spend", "None => (1, 0, 0)", "None => (0, 0, 0)"),
    "valid-swap-bounds": (
        "valid",
        "accrual::valid(amount, low, high)",
        "accrual::valid(amount, high, low)",
    ),
}

# Independent behaviour-preserving alternative in `wait`:
# inverts the saturation branch (`pos >= cap` first) and replaces the split per-tier
# `(need + r - 1) / r` formulas with a unified `(need - 1) / rate + 1` ceiling.
ALTERNATE = [
    (
        "wait",
        """    if pos < cap {
        let gap: u64 = (cap as u64) + (neg as u64) - (pos as u64);
        let need: u64 = gap * 100 - (carry as u64);
        let ms: u64 = if tier == 0 {
            ((need + 99) / 100) * 1000
        } else {
            ((need + 109) / 110) * 1000
        };
        (0, ms, 0)
    } else {
        (1, 0, 0)
    }""",
        """    if pos >= cap {
        (1, 0, 0)
    } else {
        let gap: u64 = (cap as u64) + (neg as u64) - (pos as u64);
        let need: u64 = gap * 100 - (carry as u64);
        let rate: u64 = if tier == 0 { 100 } else { 110 };
        let ticks: u64 = (need - 1) / rate + 1;
        (0, ticks * 1000, 0)
    }""",
    ),
]

GOALS = {
    "interval-drop-carry": ("exact", "balance"),
    "accrued-swap-sign": ("credit_exact", "debt_exact"),
    "offset-no-cap": ("exact", "capped"),
    "offset-no-shortcut": ("exact", "saturated_shortcut"),
    "wait-floor-ceil": ("exact", "present_earliest"),
    "wait-over-ceil": ("exact", "present_earliest"),
    "wait-full-zero": ("exact", "full_null"),
    "spend-zero-null": ("exact", "invalid_cost"),
    "spend-allow-overdraft": ("exact", "insufficient"),
}

# Rejected at the named Rattle theorem goals without solver counterexample witnesses.
MISSED_PROOF_ONLY = {"offset-no-cap", "wait-over-ceil", "valid-swap-bounds"}


def goals(name):
    expected = [f"returns-clause-{key}" for key in GOALS.get(name, ("exact",))]
    return expected, [] if name in MISSED_PROOF_ONLY else expected


def prove_and_test(packages):
    subprocess.run(
        [*BAZEL, "test", "--test_output=errors", *(f"//{p}:turnbridge_test" for p in packages)],
        cwd=ROOT,
        check=True,
    )
    for pkg in packages:
        for axioms in (ROOT / "bazel-bin" / pkg).glob("*.axioms"):
            raise RuntimeError(f"Unexpected axioms for {pkg}: {axioms.name}")
        print(f"PASS {pkg}:turnbridge_test")


def check_witness_polarity(folder):
    checked = 0
    for name, (function, _, _) in FAULTS.items():
        raw = (folder / f"{name}.log").read_text()
        expected, witnesses = goals(name)
        flipped = [] if witnesses else expected
        try:
            confirm(raw, function, expected, flipped)
        except ValueError:
            checked += 1
        else:
            raise ValueError(f"Accepted inverted witness expectation for {name}")
    print(f"PASS {checked} inverted witness-evidence checks refused")


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, "turnbridge", "alternate", ALTERNATE, replay=False)
        prove_and_test([Path("turnbridge"), alt])
        for name, edit in FAULTS.items():
            reject(parent, "turnbridge", name, edit, *goals(name))
        logs = ROOT / "ordered/turnbridge/controls"
        challenge_logs(logs, FAULTS, goals)
        check_witness_polarity(logs)
        witnessed = len(FAULTS) - len(MISSED_PROOF_ONLY)
        print(
            f"TOTAL PASS 1 alternate proved+tested, {len(FAULTS)} faults rejected "
            f"({witnessed} with counterexample witnesses, {len(MISSED_PROOF_ONLY)} missed-proof only)"
        )


if __name__ == "__main__":
    main()
