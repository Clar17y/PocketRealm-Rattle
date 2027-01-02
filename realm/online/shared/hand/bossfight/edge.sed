# The shared numbers decide how hard a world boss hits and whether somebody can dodge it, and Speed and Spirit belong into
# the fight itself, see "What attributes give" in NUMBERS.md. Their rules are in edge.rt and in onlinestats. These lines
# only call them.
/^pub struct Fighter {$/,/^}$/s/^    magic: F,$/&\n    double: F,/
s/^        energy: energy[.]combat, magic: magic[.]combat, slots,$/        energy: energy.combat, magic: magic.combat, double: fp(0), slots,/
s/^pub fn resolve(boss: &Boss, party: /pub fn resolve(boss: \&Boss, fury: Fury, party: /
s/^        let (hit, critical, end) = strike(($/        let attack = (/
s/^        ), seed);$/        );\n        let (hit, critical, end) = twice(m.fighter.double, attack, strike(attack, seed));/
s/^            let (hit, end) = blow(foe[.]low, foe[.]high, \(.*\), seed);$/            let (dodged, word) = evaded(fury, foe.accuracy, stats.dodge.saturating_add(stats.evasion), seed);\n            seed = word;\n            if dodged \&\& kind < WEAKEN { continue; }\n            let (hit, end) = blow(fury.low, fury.high, \1, seed);\n            let hit = if dodged { onlinestats::glancing(hit, fury.glancing) } else { hit };/

# The numbers and the gear of a database can give more than the program knows.
s/^\/\/\/ maximum[.] Recovery brings it back down[.] Nobody has more health than 160$/\/\/\/ maximum. Recovery brings it back down. The numbers of a database can give/
s/^\/\/\/ Vitality and the healthiest equipment give[.]$/\/\/\/ more than the program knows./
s/^    let limit = fp(1000);$/    let limit = fp(MOST);/
s/^    now[.]hp <= 900 + outfit::MAX_HEALTH && /    now.hp <= MOST \&\& /

# The tests of the original have its blows, see edge_tests.rt.
s/^use super::{ALPHA_WOLF, .*, pattern, resolve};$/use super::{ALPHA_WOLF, ANCIENT_SPIRIT, Boss, Carried, MOST, Member, fighter, fp, pattern};/
s/Carried { hp: 1037, /Carried { hp: MOST, /
s/Carried { hp: 1038, /Carried { hp: MOST + 1, /
s/Carried { stamina: fp(1001), /Carried { stamina: fp(MOST + 1), /
