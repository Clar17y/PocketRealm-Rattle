# Speed and Spirit belong into the fight itself, see "What attributes give" in NUMBERS.md. Their rules are in edge.rt and in
# onlinestats. These lines only call them.
/^pub struct Fighter {$/,/^}$/s/^    magic: F,$/&\n    double: F,/
s/^        hero, energy: energy[.]combat, magic: magic[.]combat,$/        hero, energy: energy.combat, magic: magic.combat, double: fp(0),/
/^pub enum Kind {$/,/^}$/s/^    Cure,$/&\n    \/\/\/ The hit of the line before lands a second time.\n    Again,/
s/^pub use fight::{\(.*\), fighter};$/pub use fight::{\1, fighter, gifted};/
s/^use super::{F, \(.*\), fp, leads, /use super::{Attack, F, \1, fp, land, leads, /
s/^    let blow = strike(($/    let attack = (/
s/^    ), state[.]seed);$/    );\n    let blow = strike(attack, state.seed);/
s/^    let fallen = blow[.]damage > 0 && state[.]hp\[foe\] == 0;$/    if blow.damage > 0 { twice(state, f, own.rule.leech, attack, e); }\n&/
