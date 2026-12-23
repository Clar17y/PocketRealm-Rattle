"""Check specific failures at the connections between the five prior rule sets."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from batch import batch_options, reject_batch
from diagnostics import challenge_logs
from mutations import package, prove_and_replay

FAULTS = {
    "health-waiver": ("resolve", "act.family,", "if k == 13 { 2 } else { act.family },"),
    "dead-exhausted": ("resolve", "(0, 0)", "(0, 1)"),
    "swap-crit": ("damage_of", "recorded == 1", "recorded == 0"),
    "force-magic": ("attack_of", "boss::attack(k, magic,", "boss::attack(k, 1,"),
    "lose-crit": ("attack_of", "strike.scaled, strike.critical,", "strike.scaled, 0,"),
    "ignore-manual": ("healer_of", "kind, p.7, 0", "kind, 0, 0"),
    "attack-by-player": ("opening_pass", "all[ordinal]", "*a"),
    "missed-rally": ("opening_pass", "if k == 10", "if k == 9"),
    "constant-ordinal": ("opening_pass", "ordinal + (strike.0 as usize)", "ordinal"),
    "stop-on-lethal": ("opening_pass", "attack_of(k,", "attack_of(if boss_hp == 0 { 0 } else { k },"),
    "ignore-heal-threat": ("threat_of", "0 < act.heal", "2 < act.heal"),
    "early-expiry": ("threat_of", "(step.updated, step.duration)", "(step.ticked, step.left)"),
    "stale-credit": ("standings_pass", "*out, *hp, c.1", "*out, *hp, c.2"),
    "dead-can-tank": ("standings_pass", "r.2, r.3, alive", "r.2, r.3, 1"),
    "lose-boost": ("incoming_of", "r.5.min(150)", "0"),
    "wrong-absorption": ("incoming_of", "amount, holder", "amount, 0"),
    "short-regen": ("finish_of", "+ 10u64", "+ 9u64"),
    "permanent-taunt": ("finish_of", "r.3.saturating_sub(1)", "r.3"),
    "stale-result": ("closing_pass", "*row_slot = row;", ""),
    "drop-holder": ("complete", "threat::winner(&*scores)", "0usize"),
    "reply-before-hits": ("complete", "(turn, start.0, code, raw, holder)", "(turn, boss_hp, code, raw, holder)"),
}

ALTERNATE = [
    ("incoming_of", "let amount = damage_of(rep.scaled, 0, rep.defence);",
     "let amount = if rep.used == 0 { 0 } else { damage_of(rep.scaled, 0, rep.defence) };"),
    ("finish_of", "if hit.2 == 0 { 1 } else { 0 }", "if hit.2 > 0 { 0 } else { 1 }"),
]


def goals(_name):
    return ["returns-clause-exact"], []


def main(argv=None):
    options = batch_options(argv)
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "bossround", "alternate", ALTERNATE, replay=True)
        modes = {g: "round" for g in ("round", "potion", "limits", "order")}
        prove_and_replay([Path("boss")], "boss", modes)
        prove_and_replay([Path("bossround"), alt], "bossround", modes)
        reject_batch(folder, "bossround", FAULTS, goals, **options)
        challenge_logs(ROOT / "ordered/bossround/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
