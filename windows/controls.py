"""Challenge reset timing, separate skills, shared stock and every grant amount."""
from pathlib import Path
import sys
import tempfile
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "one-window": ("per_day", "24 / 12", "24 / 24"),
    "wrong-category": ("limit", "category == 0", "category == 1"),
    "skip-final-use": ("compute_spent", "0 < uses", "1 < uses"),
    "fixed-clock": ("compute_anchor", "now } else", "previous } else"),
    "move-when-active": ("compute_anchor", "else { previous }", "else { now }"),
    "lose-gain": ("compute_earn", "(factor, base)", "(factor, 0)"),
    "wrong-efficiency": ("compute_earn", "current as u32, cap", "0, cap"),
    "no-reset": ("compute_credit", "compute_reset(window.0, now)", "compute_reset(now, now)"),
    "leave-balance": ("compute_credit", "if 0 < reset { 0 }", "if 0 < reset { window.1 }"),
    "credit-after-depletion": ("compute_credit", "if 0 < uses { shop } else { 0 }", "shop"),
    "charge-at-zero": ("compute_credit", "let used = compute_spent(uses);", "let used = 1u32;"),
    "save-use": ("compute_credit", "uses - 1", "uses"),
    "base-character": ("compute_credit", "compute_character(boosted)", "compute_character(base)"),
    "pre-credit-cap": ("compute_credit", "compute_capped(post, cap)", "compute_capped(current, cap)"),
    "wrong-skill": ("compute_step", "if first { c.0 } else { c.1 }", "if first { c.1 } else { c.0 }"),
    "overwrite-other": ("compute_step", "(next, state.1, row.8)", "(next, next, row.8)"),
    "ignore-first": ("grants", "grants(c, next_state, rest_events", "grants(c, state, rest_events"),
    "stale-output": ("grants", "*slot = row;", ""),
}

ALTERNATE = [
    ("limit", "daily / per_day()", "daily / 2"),
    ("compute_anchor", "if 0 < reset { now } else { previous }", "if reset == 0 { previous } else { now }"),
    ("compute_credit", "if 0 < uses { uses - 1 } else { 0 }", "uses.saturating_sub(1)"),
    ("compute_step", "let first = event.0 == 0;", "let first = event.0 < 1;"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    witnesses = {"one-window", "wrong-category", "skip-final-use", "fixed-clock", "move-when-active"}
    return expected, expected if name in witnesses else []


def malformed():
    binary = ROOT / "bazel-bin/windows/replay/replay"
    row = [1, 0, 1, 0, 10, 1, 0, 0, 0, 0, 1, 1, 100, 100]
    cases = [row[:-1], row+[0], row[:10]+[257]+row[11:]*257]
    for i, value in ((0, 2), (1, 4), (2, -1), (3, 101), (4, "+1"), (5, 4097),
                     (6, 31536001000), (7, 1000000001), (11, 2), (12, 31536001000), (13, 1000001)):
        changed = row.copy()
        changed[i] = value
        cases.append(changed)
    for i, fields in enumerate(cases):
        line = ("\t".join(map(str, fields)) + "\n").encode("ascii")
        result = subprocess.run([binary, "grants"], input=line, timeout=10, capture_output=True)
        if not result.returncode or result.stdout:
            raise ValueError(f"Malformed history {i} succeeded or produced output")
    print(f"PASS {len(cases)} malformed histories refused")


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "windows", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("windows"), alt], "windows", {"grants":"grants"})
        malformed()
        for name, edit in FAULTS.items():
            reject(folder, "windows", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/windows/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
