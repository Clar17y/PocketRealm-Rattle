"""Isolate score setup, the native power call, chance clipping and draw use."""
from filecmp import cmp
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject
from diagnostics import challenge_logs
from native import native_inputs, run

FAULTS = {
    "negative-hit": ("safe_hit", "fp(1).max(x)", "x"),
    "positive-avoid": ("safe_avoid", "fp(0).max(x)", "fp(1).max(x)"),
    "inverted-clamp": ("clamp", "low.max(high.min(x))", "high.min(low.max(x))"),
    "unit-one": ("random_unit", "frac(999999999, 1000000000)", "fp(1)"),
    "always-draw": ("random_unit", "used: 0", "used: 1"),
    "boss-floor": ("mode_low", "frac(7, 20)", "frac(1, 4)"),
    "boss-ceiling": ("mode_high", "frac(49, 50)", "frac(19, 20)"),
    "pvp-bias": ("mode_bias", "fp(5)", "fp(4)"),
    "open-exponent": ("mode_exponent", "frac(3, 2)", "fp(2)"),
    "swap-power": ("native_power", "base.powf(exponent)", "exponent.powf(base)"),
    "reversed-ratio": ("prepare", "(safe_a + mode_bias(mode)) / safe_h", "safe_h / (safe_a + mode_bias(mode))"),
    "tie-lands": ("finish", "roll < chance", "roll <= chance"),
    "guaranteed-miss": ("guaranteed", "landed: 1", "landed: 0"),
}

ALTERNATE = [
    ("mode_bias", "if mode < 1 {\n        fp(5)\n    } else if mode < 3 {\n        fp(3)",
     "if mode == 1 || mode == 2 {\n        fp(3)\n    } else if mode == 0 {\n        fp(5)"),
    ("mode_high", "if mode < 3 {\n        frac(19, 20)\n    } else {\n        frac(49, 50)",
     "if mode >= 3 {\n        frac(49, 50)\n    } else {\n        frac(19, 20)"),
    ("finish", "if roll < chance", "if chance > roll"),
    ("random_unit", "if 0 < supplied", "if supplied != 0"),
]


def goals(name):
    expected = {
        "unit-one": "returns",
        "always-draw": "returns-clause-used",
        "reversed-ratio": "returns-clause-ratio",
        "tie-lands": "returns-clause-landed",
        "guaranteed-miss": "returns-clause-landed",
    }
    return [expected.get(name, "returns-clause-exact")], []


def main():
    data = ROOT / "ordered/accuracy"
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, "accuracy", "alternate", ALTERNATE, replay=True)
        packages = [Path("accuracy"), alt]
        prove_and_replay(packages, "accuracy", {x:x for x in ("hit", "recorded", "utility")})
        inputs = native_inputs()
        for pkg in packages:
            run(ROOT / "bazel-bin" / pkg / "replay/replay", inputs, data / f"{pkg.name}-native.actual")
        if not cmp(data / "accuracy-native.actual", data / "alternate-native.actual", shallow=False):
            raise ValueError("Native outputs differ between Rattle variants")
        for name, edit in FAULTS.items():
            reject(parent, "accuracy", name, edit, *goals(name))
        challenge_logs(data / "controls", FAULTS, goals)


if __name__ == "__main__":
    main()
