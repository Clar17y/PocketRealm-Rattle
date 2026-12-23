"""Change one connection between previously checked steps at a time."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from batch import batch_options, reject_batch
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "reuse-initiative": ("initiative", "draw(tape, 1)", "draw(tape, 0)"),
    "ignore-exhaustion": ("resolve", "k, choice.exhausted", "k, 0"),
    "wrong-slot": ("prepare", "(turn - 1) % 2", "turn % 2"),
    "fast-mana": ("prepare", "turn, x.2, 5", "turn, x.2, 10"),
    "cancel-debit": ("act", "(paid, y, (p.0, 0, 0, 0), i)", "(x, y, (p.0, 0, 0, 0), i)"),
    "dead-executes": ("act", "(p.0, 0, 0, 0)", "(p.0, 1, 0, 0)"),
    "extra-draw": ("hit_check", "(probe.hit, i + 1)", "(probe.hit, i + 2)"),
    "reuse-damage": ("strike", "draw(tape, i + 1)", "draw(tape, i)"),
    "ignore-fortify": ("strike", "        q.1,", "        0,"),
    "unblocked": ("impact", "inter.miss == 1", "inter.miss == 2"),
    "refresh-reorders": ("self_effect", "duel::refresh(x.4, x.5, stamp)", "stamp"),
    "short-poison": ("target_effect", "3, venom,", "2, venom,"),
    "reuse-first-roll": ("ordered", "tape, first.3", "tape, i"),
    "tied-stamp": ("ordered", "stamp + 1", "stamp"),
    "swap-leader": ("exchange", "if lead == 0", "if lead != 0"),
    "healing-priority": ("periodic", "x.5 < x.8", "x.5 > x.8"),
    "omit-tick": ("side_row", " + (dealt as u64)", ""),
    "linger": ("age", "duel::age(x.6)", "x.6"),
    "wrong-credit": ("close", "side_row(e.2, t, u.1)", "side_row(e.2, t, t.1)"),
    "tick-on-death": ("round", "left.0 == 0 || right.0 == 0", "left.0 == 0 && right.0 == 0"),
    "stale-trace": ("battle_loop", "*first = row;", ""),
    "no-expiry": ("battle_loop", "age(r.0), age(r.1)", "r.0, r.1"),
    "lost-total": ("battle_loop", "(r.4, turn, r.2, sum)", "(r.4, turn, r.2, total)"),
}

COMMUTE = ("battle_loop", "total + row.0.2", "row.0.2 + total")
WRAPPED = ("battle_loop", "total + row.0.2", "add_damage(total, row.0.2)")


def with_postcondition(folder):
    alt = package(folder, "battle", "alternate", [WRAPPED], replay=True)
    source = ROOT / alt / "src/lib.rt"
    helper = (ROOT / "battle/commuted.rt").read_text()
    source.write_text(source.read_text() + "\n" + helper)
    return alt


def goals(name):
    expected = ["returns-clause-exact"]
    witnesses = {"fast-mana", "ignore-exhaustion", "linger", "omit-tick", "refresh-reorders",
                 "short-poison", "wrong-slot"}
    return expected, expected if name in witnesses else []


def main(argv=None):
    options = batch_options(argv)
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = with_postcondition(folder)
        modes = {g: "battle" for g in ("battle", "effect", "threshold")}
        prove_and_replay([Path("duel")], "duel", modes)
        prove_and_replay([Path("battle"), alt], "battle", modes)
        # This separate refusal is a proof limitation. It is not a fault.
        reject(folder, "battle", "bare-commutation", COMMUTE, ["returns-clause-exact"])
        reject_batch(folder, "battle", FAULTS, goals, **options)
        challenge_logs(ROOT / "ordered/battle/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
