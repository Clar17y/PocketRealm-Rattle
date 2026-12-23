"""Verify both crates, replay the composed alternative and challenge the reason codes."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "measure"))
from numerals import controls as numbers
from diagnostics import challenge_logs
from mutations import BAZEL, package, prove_and_replay, reject

FAULTS = {
    "positive-infinity": ("stake", "raw < 0x7ff0", "raw <= 0x7ff0"),
    "skip-integer": ("stake", "if x == x.floor()", "if x == x"),
    "clamp-maximum": ("stake", "let cap: u32 = 1001", "let cap: u32 = 1000"),
    "prefix-base": ("digits", "10 * n + d", "9 * n + d"),
    "reject-negative-zero": ("prefix", "if n == 0 { 0 }", "if n == 0 { 37 }"),
    "keep-whitespace": ("straight", "xs.split_at(numerals::leading(xs))", "xs.split_at(0)"),
    "wrong-comma": ("comma", "*first == 44", "*first == 46"),
    "accept-extra": ("pair_shape", "|| n == 1", "|| n == 2"),
    "confuse-nan": ("pair_shape", "a == 38", "a == 37"),
    "first-pair-only": ("corner_shape", "pair_shape(c, d, k, l)", "1"),
    "wrong-dozen": ("dozen", "e == 54", "e == 53"),
    "wrong-column": ("column", "n < 52", "n < 51"),
    "unsupported-label": ("decode", "kind == 6", "kind == 5"),
    "error-order": ("validate", "if amount == 0", "if amount <= 1"),
    "reject-upper": ("validate", "if amount > 1000", "if amount >= 1000"),
}

ALTERNATE = [
    ("validate", "    if amount == 0 {\n        return 1;\n    }\n"
                 "    if amount > 1000 {\n        return 2;\n    }\n", ""),
    ("digits", "cap.min(raw)", "if raw < cap { raw } else { cap }"),
]


def goals(name):
    branches = {"error-order": "then-amount-le1-", "reject-upper": "then-amount-ge1000-"}
    expected = ["returns-" + branches.get(name, "") + "clause-exact"]
    return expected, expected if name in {"accept-extra", "confuse-nan", "first-pair-only"} else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "bets", "alternate", ALTERNATE, replay=True)
        number = package(folder, "numerals", "number_alt", numbers.ALTERNATE)
        for file in (alt / "BUILD.bazel", alt / "replay/BUILD.bazel"):
            text = file.read_text()
            if text.count("//numerals:numerals") != 1:
                raise ValueError(f"Unexpected dependency in {file}")
            file.write_text(text.replace("//numerals:numerals", f"//{number}:numerals"))
        subprocess.run([*BAZEL, "test", "--test_output=errors", "//numerals:numerals_test",
                        f"//{number}:numerals_test"], cwd=ROOT, check=True)
        prove_and_replay([Path("bets"), alt], "bets", {"value":"value", "token":"token"})
        for name, edit in FAULTS.items():
            reject(folder, "bets", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/bets/controls", FAULTS, goals)
        numbers.challenge(folder)


if __name__ == "__main__":
    main()
