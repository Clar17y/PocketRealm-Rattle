"""Require the exact proof failures, preserving eligibility and rounding clauses."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "omit-ranged": ("offense", "0x321 + 4096 * tail", "0x21 + 256 * tail"),
    "reorder-gloves": ("fixed", "0x81b7a", "0x81ba7"),
    "roll-empty": ("count", "if 0 < code { tier } else { 0 }", "tier"),
    "one-draw": ("used", "2 * n", "n"),
    "extra-pick": ("selected", "position < n", "position <= n"),
    "round-index": ("index", "FloatCast::cast(prod)", "FloatCast::cast(prod.round())"),
    "literal-span": ("scaled", "interpolate(frac(1, 10), frac(3, 10), u)", "frac(1, 10) + u * frac(1, 5)"),
    "floor-fixed": ("hundredths", "scaled_pct.round()", "scaled_pct.floor()"),
    "zero-minimum": ("scaled", "fp(1).max(raw.round())", "fp(0).max(raw.round())"),
    "overwrite": ("credit", "prior + value", "value"),
    "reverse": ("total", """    let t0: MaybeNan<f64> = credit(key, s0, v0, fp(0));
    let t1: MaybeNan<f64> = credit(key, s1, v1, t0);
    let t2: MaybeNan<f64> = credit(key, s2, v2, t1);
    credit(key, s3, v3, t2)""", """    let t0: MaybeNan<f64> = credit(key, s3, v3, fp(0));
    let t1: MaybeNan<f64> = credit(key, s2, v2, t0);
    let t2: MaybeNan<f64> = credit(key, s1, v1, t1);
    credit(key, s0, v0, t2)"""),
}

ALTERNATE = [
    ("credit", "if key == picked { prior + value } else { prior }",
     "if key < picked || picked < key { prior } else { prior + value }"),
    ("used", "if 0 < supplied { 0 } else { 2 * n }",
     "if supplied == 0 { n + n } else { 0 }"),
]


def goals(name):
    exact = ["returns-clause-exact"]
    return exact, exact if name in ("omit-ranged", "one-draw", "roll-empty") else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "bonuses", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("bonuses"), other], "bonuses", {"bonus": "bonus"})
        for name, edit in FAULTS.items():
            reject(parent, "bonuses", name, edit, *goals(name))


if __name__ == "__main__":
    main()
