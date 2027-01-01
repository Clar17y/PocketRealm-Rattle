# Speed and Spirit belong into the fight itself, see "What attributes give" in NUMBERS.md. Their rules are in edge.rt and in
# onlinestats. These lines only call them. They work on what announced.sed has made.
/^pub struct Might {$/,/^}$/s/^    pub defence: MaybeNan<f64>,$/&\n    \/\/\/ What the later attributes of the hero give.\n    pub edge: onlinestats::Edge,/
s/^pub fn alone() -> Might { Might { iron: false, damage: fp(0), defence: fp(0) } }$/pub fn alone() -> Might { Might { iron: false, damage: fp(0), defence: fp(0), edge: onlinestats::plain() } }/
/^struct Limits {$/,/^}$/s/^    magic_regen: F,$/&\n    double: F,/
s/\(energy\|magic\)[.]maximum\([),]\)/\1.maximum.saturating_add(might.edge.pool)\2/g
s/^        energy_regen: energy[.]combat, magic_regen: magic[.]combat,$/        energy_regen: energy.combat + might.edge.regen, magic_regen: magic.combat + might.edge.regen,\n        double: might.edge.double,/
s/^    let first = flag(roll(1, 20, a)[.]saturating_add(hero[.]speed) >= /    let speed = hero.speed.saturating_add(might.edge.speed);\n    let first = flag(roll(1, 20, a).saturating_add(speed) >= /

# The strength of the first hit also counts for the second one.
/^fn player_turn(/,/^}$/{
s/^    let mut detail = None;$/&\n    let mut actor = base;/
s/^        let actor = effective(base, &state[.]active, false, rule[.]accuracy);$/        actor = boosted(effective(base, \&state.active, false, rule.accuracy), \&state.active, false);/
s/^        let (hit, end, used, checked) = strike(boosted(actor, &state[.]active, false), target,$/        let (hit, end, used, checked) = strike(actor, target,/
s/^    Ok(damage)$/    let more = twice(state, step, limits, actor, target, rule, mob, skill, damage, detail)?;\n    Ok(damage.saturating_add(more))/
}

# One more line for each round.
s/^    Fall, Harm, Cure, Warning,$/&\n    \/\/\/ The hit of the line before lands a second time.\n    Again,/
s/^pub const MAX_EVENTS: usize = 901;$/pub const MAX_EVENTS: usize = 1001;/
