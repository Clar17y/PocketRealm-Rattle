"""Require exactly the failure mode recorded for each single-body edit."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject

FAULTS = {
    "foreign-target": ("matches", "if bit(x, 1) == 0", "if bit(x, 1) > 1"),
    "empty-hit": ("any_hit", "    }\n    0", "    }\n    1"),
    "named-negative": ("condition", "        named\n", "        debuff\n"),
    "multiply-first": ("compute_percentage", "fp(current) / fp(cap);\n        ratio * fp(100)",
                       "fp(current) * fp(100);\n        ratio / fp(cap)"),
    "shift-slot": ("compute_index", "(round - 1) % count", "round % count"),
    "potions-pay": ("compute_reason", "    } else if kind == 2 {\n        0\n", ""),
    "either-deficit": ("compute_reason", "if s < cs { 3 } else { 2 }", "2"),
    "ignore-pin": ("compute_why", "if 0 < pin", "if 1 < pin"),
    "no-alternate": ("compute_alternate", "if a == 0 { 1 } else { 0 }", "0"),
    "magic-always": ("compute_miss", "if 0 < magic { ward }", "if 0 < magic { 1 }"),
    "no-channel": ("compute_bonus", "fp(3) / fp(2)", "fp(1)"),
    "double-charge": ("compute_debit", " && paid == 0", ""),
    "no-regen": ("compute_restored", "post + regen", "post"),
}

ALTERNATE = [
    ("compute_debit", "if defined > 0 && exhausted == 0 && paid == 0 { 1 } else { 0 }",
     "if defined == 0 || exhausted > 0 || paid > 0 { 0 } else { 1 }"),
    ("compute_branch", "both(cond_kind, both(met, present))",
     "if cond_kind == 0 { 0 } else { both(met, present) }"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    if name == "ignore-pin":
        expected.append("returns-clause-pinned")
    examples = expected if name in ("double-charge", "magic-always", "no-alternate", "shift-slot") else []
    return expected, examples


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, "actions", "alternate", ALTERNATE, replay=True)
        modes = {n:n for n in ("choose", "condition", "pair", "cost")}
        prove_and_replay([Path("actions"), alt], "actions", modes)
        for name, edit in FAULTS.items():
            reject(parent, "actions", name, edit, *goals(name))


if __name__ == "__main__":
    main()
