"""Isolate failures in grammar, signed values, rounding and occupancy classification."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import reject

FAULTS = {
    "lose-bom": ("space", "x == 65279", "x == 65278"),
    "bad-hex": ("digit", "x < 71", "x < 70"),
    "radix-digit": ("based", "d < base", "d <= base"),
    "tiny-border": ("tiny", "d < 324", "d <= 324"),
    "integer-half": ("divisor", "q < 2", "q <= 2"),
    "discard-lower": ("quantize", "q == 0 || h < r", "q <= 1 || h < r"),
    "half-open": ("quantize", "if h < d - r", "if h <= d - r"),
    "underflow-equality": ("classify", "tiny(d) < n", "tiny(d) <= n"),
    "wrong-exponent": ("decimal_digit", "10 * s.4 + a", "9 * s.4 + a"),
    "bare-dot": ("decimal", "s.0 == 1 || s.0 == 3", "s.0 == 1 || s.0 == 2 || s.0 == 3"),
    "infinity-case": ("infinity", "at(xs, 0) == 73", "at(xs, 0) == 105"),
    "empty-as-nan": ("body", "[] => 0", "[] => 38"),
    "internal-space": ("number", "leading(right) == right.len()", "leading(right) <= right.len()"),
}

ALTERNATE = [
    ("based", "if raw < 37 { raw } else { 37 }", "raw.min(37)"),
    ("classify", "if up < down { down - up } else { 0 }", "down.saturating_sub(up)"),
    ("decimal_digit", "if raw_frac < 32 { raw_frac } else { 32 }", "raw_frac.min(32)"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    return expected, expected if name == "tiny-border" else []


def challenge(folder):
    for name, edit in FAULTS.items():
        reject(folder, "numerals", name, edit, *goals(name))
    challenge_logs(ROOT / "ordered/numerals/controls", FAULTS, goals)
