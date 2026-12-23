"""Recover the first verified version and challenge the complete party result."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FIRST_SHA256 = "b6b94f9ed33a66d55eab3a2886bf6410b9944dbb967a283618a6dbd8e973ce7a"
FAULTS = {
    "wrong-resource": ("current", "s.3", "s.5"),
    "wrong-cap": ("cap", "s.2", "s.4"),
    "absent-then": ("present", "0 < id", "0 <= id"),
    "ignore-alternate": ("other", "index == 2", "index == 3"),
    "fallback-handle": ("intended_def", "if kind == 0 { 1 }", "if kind == 0 { wanted }"),
    "lost-name": ("eval_slot", "slot.0 == 4 || slot.0 == 6", "slot.0 == 4"),
    "wrong-effect": ("eval_slot", "any_hit(2, effects)", "any_hit(1, effects)"),
    "ignore-pin": ("eval_slot", "let pin = actions::any_hit(4, effects);", "let pin = 0;"),
    "ignore-condition": ("eval_slot", "        met,", "        0,"),
    "drop-reason": ("eval_slot", "choice.reason, alt", "0, alt"),
    "replace-dead": ("update", "stats.1 == 0 || ", ""),
    "off-by-one": ("update", "(stats.0 - 1) % count_u32", "stats.0 % count_u32"),
    "skip-tail": ("party", "party(rest_rows, rest_states);", ""),
    "wrong-byte": ("fallback", "66, 114, 97, 99", "98, 114, 97, 99"),
    "stamina-cost": ("fallback", "stamina: 0", "stamina: 1"),
    "mana-cost": ("fallback", "mana: 0", "mana: 1"),
    "wrong-reduction": ("fallback", "cast(35u32)", "cast(34u32)"),
}

ALTERNATE = [
    ("eval_slot", """    // Consult only effect classes used by this condition. A pin is independent.
    let named = if slot.0 == 4 || slot.0 == 6 { actions::any_hit(0, effects) } else { 0 };
    let buff = if slot.0 == 3 || slot.0 == 5 { actions::any_hit(1, effects) } else { 0 };
    let debuff = if slot.0 == 7 { actions::any_hit(2, effects) } else { 0 };
    let dot = if slot.0 >= 7 { actions::any_hit(3, effects) } else { 0 };""", """    let named = actions::any_hit(0, effects);
    let buff = actions::any_hit(1, effects);
    let debuff = actions::any_hit(2, effects);
    let dot = actions::any_hit(3, effects);"""),
]


def original(folder):
    path = package(folder, "participants", "initial", ALTERNATE, replay=True)
    if sha256((ROOT / path / "src/lib.rt").read_bytes()).hexdigest() != FIRST_SHA256:
        raise ValueError("Original kernel was not reconstructed")
    return path


def goals(name):
    field = {"wrong-byte": "description", "stamina-cost": "stamina",
             "mana-cost": "mana", "wrong-reduction": "reduction"}.get(name, "exact")
    expected = ["returns-clause-" + field]
    witnesses = {"wrong-resource", "wrong-cap", "absent-then", "fallback-handle"}
    return expected, expected if name in witnesses else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        prove_and_replay([Path("participants"), original(folder)], "participants",
                         {"party": "party", "fallback": "fallback"})
        for name, edit in FAULTS.items():
            reject(folder, "participants", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/participants/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
