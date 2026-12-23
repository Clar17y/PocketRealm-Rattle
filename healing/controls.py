"""Check an eager scan and reject faults in the ordered state update."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "initialize-at-cap": ("init_hp", "*slot = actor.0", "*slot = actor.1"),
    "ignore-last": ("manual_target", "req > all.len()", "req >= all.len()"),
    "accept-dead": ("manual_target", "0 < all[req - 1].0", "0 <= all[req - 1].0"),
    "skip-fallback": ("pick_destination", "support::lowest(caster, hp)", "0"),
    "skip-manual": ("pick_destination", "manual_target(all, actor.4)", "manual_target(all, 0)"),
    "ignore-category": ("pick_destination", "select(caster_hp, actor.2,", "select(caster_hp, 1,"),
    "stale-entry-hp": ("cast_step", "let before = hp[i]", "let before = all[i].0"),
    "target-scale": ("cast_step", "support::heal(actor.1,", "support::heal(cap,"),
    "caster-limit": ("cast_step", "let cap = all[i].1", "let cap = actor.1"),
    "no-write": ("cast_step", "hp[i] = h.after;", "hp[i] = before;"),
    "clear-self-target": ("cast_step", "who } else { actor.9 }", "who } else { 0 }"),
    "clear-skipped": ("cast_step", "actor.9, actor.10, actor.11", "actor.9, 0, 0"),
    "credit-missing": ("cast_step", "cap, actor.7, actor.8", "cap, 1, actor.8"),
    "discard-negative-threat": ("cast_step", "h.credited, h.below_zero", "h.credited, 0"),
    "skip-tail": ("run_phase", "run_phase(caster + 1, all, tail_actors, hp, tail_credits);", ""),
    "no-initialization": ("party", "init_hp(actors, hp);", ""),
}

# Eagerly compute both candidates even when one, or neither, will be used.
ALTERNATE = [("pick_destination", """    let (manual, fallback) = if caster_hp > 0 && actor.2 != 0 && actor.3 == 2 {
        let m = manual_target(all, actor.4);
        let f = if m == 0 {
            support::lowest(caster, hp)
        } else {
            0
        };
        (m, f)
    } else {
        (0, 0)
    };
""", """    let manual = manual_target(all, actor.4);
    let fallback = support::lowest(caster, hp);
""")]


def goals(name):
    return ["returns" if name == "no-initialization" else "returns-clause-exact"], []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        eager = package(folder, "healing", "eager", ALTERNATE, replay=True)
        prove_and_replay([Path("support")], "support", {"group": "group"})
        prove_and_replay([Path("healing"), eager], "healing", {"group": "group", "carry": "carry"})
        for name, edit in FAULTS.items():
            reject(folder, "healing", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/healing/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
