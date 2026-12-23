"""Check the ordering, targeting, draw and accounting obligations independently."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "burn-dead": ("burn_tick", "if 0 < hp", "if 0 < dot"),
    "ignore-root": ("resolve_player", "p.0 == 0 || 0 < p.9", "p.0 == 0"),
    "stale-hp": ("init_mob_hp", "*slot = m.0;", ""),
    "wrong-fallback": ("pick_mob", "support::lowest(0, hp)", "support::lowest(1, hp)"),
    "inclusive-player-hit": ("strike_mob", "r.0 < 500", "r.0 <= 500"),
    "no-critical": ("strike_mob", "armour(r.1, m.1, r.2)", "armour(r.1, m.1, 0)"),
    "wrong-target": ("run_attacks", "pick_mob(p.5,", "pick_mob(0,"),
    "no-offensive-update": ("run_attacks", "mob_hp[i] = mob_hp[i].saturating_sub(a.3 as u32);", ""),
    "ally-lost": ("build_actors", "d.heal, p.6, 0", "d.heal, 0, 0"),
    "early-expiry": ("standing_of", "step.updated + 2", "step.ticked + 2"),
    "ignore-gain": ("standing_of", " + (credit.1 as u64)", ""),
    "dead-priority": ("prepare_targets", "live_u32(hp[i])", "1"),
    "no-minimum": ("defend_damage", "if reduced < 1 { 1 }", "if reduced < 1 { 0 }"),
    "magic-armour": ("incoming_defence", "== 1 { 0 }", "== 1 { physical }"),
    "no-channel": ("incoming_damage", "(amount * 3) / 2", "amount"),
    "inclusive-mob-hit": ("attempt_mob", "r.0 < 500", "r.0 <= 500"),
    "no-pin": ("respond_mob", "(1, 0, 0)", "(2, 0, 0)"),
    "target-dead": ("receive_hit", "scores[i] = 0;", ""),
    "forget-earlier-hit": ("receive_hit", "taken[i] = taken[i] + r.2", "taken[i] = r.2"),
    "advance-on-block": ("run_replies", "3 < r.0", "2 < r.0"),
    "lose-mob-burn": ("run_replies", "burn_tick(before, m.4)", "burn_tick(before, 0)"),
    "lost-kill": ("run_replies", "live_u32(m.0) as usize", "0usize"),
    "lost-burn": ("build_player_row", " + (burn as u64)", ""),
    "stale-timer": ("build_player_row", "st.1.saturating_sub(1)", "st.1"),
    "lose-trace": ("run_finish", "*dst = row;", ""),
    "clear-is-wipe": ("round", "1 - (live_usize(live_players) as u32)", "clear"),
}

ALTERNATE = [
    ("armour", "if 1024 < defence { 1024 } else { defence }", "defence.min(1024)"),
    ("armour", "if 1 < critical { 1 } else { critical }", "critical.min(1)"),
    ("burn_tick", "if 0 < hp { dot } else { 0 }", "if hp == 0 { 0 } else { dot }"),
    ("defend_damage", "if reduced < 1 { 1 } else { reduced }", "reduced.max(1)"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    return expected, expected if name in {"burn-dead", "no-minimum", "magic-armour"} else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "raidround", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("raidround"), alt], "raidround", {"round": "round", "pin": "round"})
        for name, edit in FAULTS.items():
            reject(folder, "raidround", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/raidround/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
