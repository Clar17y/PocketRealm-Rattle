"""Target individual event clauses and the ordered accumulation invariant."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "everyone": ("applies", "if family == who { 1 } else { 0 }", "1"),
    "ignore-order": ("fold", "update(channel, state, code)", "update(channel, fp(1), code)"),
    "no-floor": ("update", "floor_factor.max(diff)", "diff"),
    "false-identity": ("identity_flag", "hp_multiplier == one && damage_multiplier == one", "hp_multiplier == one"),
    "floor-mob": ("apply_multiplier", "scaled.round()", "scaled.floor()"),
    "floor-price": ("cost", "ratio.ceil()", "ratio.floor()"),
    "whole-actions": ("compute_actions", "needed_ratio.ceil()", "needed_ratio.floor()"),
    "round-batch": ("compute_unclamped", "FloatCast::cast(prod)", "FloatCast::cast(prod.round())"),
    "post-cap": ("gather", "compute_quantity(actions, raw, event)", "compute_quantity(actions, raw, event).min(capacity)"),
    "exclude-equal": ("compute_depleted", "if quantity < capacity", "if quantity <= capacity"),
    "lost-excess": ("gather", "quantity.saturating_sub(capacity)", "0"),
}

ALTERNATE = [
    ("gather", """    let remaining = capacity.saturating_sub(quantity);
    let excess = quantity.saturating_sub(capacity);""", """    let (remaining, excess) = if quantity > capacity {
        (0, quantity - capacity)
    } else {
        (capacity - quantity, 0)
    };"""),
    ("compute_actions", "affordable.min(needed)", "if affordable < needed { affordable } else { needed }"),
]


def goals(name):
    goal = {"ignore-order": "loop-code-preserved", "lost-excess": "returns-clause-excess",
            "post-cap": "returns-clause-quantity"}.get(name, "returns-clause-exact")
    return [goal], [goal] if name == "exclude-equal" else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        other = package(parent, "events", "alternate", ALTERNATE, replay=True)
        modes = {k: k for k in ("target", "effects", "mob", "gather")}
        prove_and_replay([Path("events"), other], "events", modes)
        for name, edit in FAULTS.items():
            reject(parent, "events", name, edit, *goals(name))


if __name__ == "__main__":
    main()
