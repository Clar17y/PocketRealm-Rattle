"""Keep all postconditions unchanged while challenging the decision boundaries."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "no-deficit": ("compute_chance", "fp_u32(evasion) - fp_u32(level)", "fp_u32(evasion.saturating_sub(level))"),
    "escape-tie": ("compute_outcome", "if p <= draw", "if p < draw"),
    "product": ("compute_outcome", "frac_u32(4, 5) <= draw / p", "frac_u32(4, 5) * p <= draw"),
    "free-knockout": ("compute_cost", "if code < 1 { cap }", "if code < 1 { 0 }"),
    "minor-wound": ("compute_loss", "frac_u32(3, 20)", "frac_u32(1, 20)"),
    "always-debit": ("compute_trace", "if 0 < debit { 123 } else { 12 }", "123"),
    "truncate": ("compute_minutes", "fp_u64(elapsed) / fp_u64(60000)", "fp_u64(elapsed / 60000)"),
    "no-minimum": ("compute_gain", "if fp_u32(1) <= elapsed", "if fp_u32(2) <= elapsed"),
    "rearrange-gain": ("compute_gain", "(fp_u32(cap) * (elapsed * fp_u32(1))) / fp_u32(100)",
                       "fp_u32(cap) * (elapsed / fp_u32(100))"),
    "skip-tie": ("compute_status", "frac_u32(3, 10) < draw", "frac_u32(3, 10) <= draw"),
    "draw-on-delete": ("compute_used", "code < 2", "code < 1"),
    "full-absorb": ("score", "frac_u32(9, 10)", "frac_u32(10, 10)"),
}

ALTERNATE = [
    ("clamp_added", "saved.saturating_add(gained).min(cap)", """    let total = (saved as u64) + (gained as u64);
    total.min(cap as u64) as u32"""),
    ("compute_deleted", "if code == 1 { 1 } else { 0 }",
     "if code < 1 { 0 } else if code < 2 { 1 } else { 0 }"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    examples = expected if name in ("always-debit", "draw-on-delete", "free-knockout") else []
    return expected, examples


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "escape", "alternate", ALTERNATE, replay=True)
        modes = {"defeat": "defeat", "enemy": "enemy", "score": "score", "edge": "defeat", "healing": "enemy"}
        prove_and_replay([Path("escape"), other], "escape", modes)
        for name, edit in FAULTS.items():
            reject(parent, "escape", name, edit, *goals(name))


if __name__ == "__main__":
    main()
