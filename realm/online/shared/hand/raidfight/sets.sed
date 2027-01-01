# Three bonuses of the raid sets belong into the fight itself, see "Bonuses of a raid set" in NUMBERS.md. Their rules are
# in sets.rt. These lines only call them. The chance of a second hit also has the part that Speed gives.
/^pub struct Fighter {$/,/^}$/s/^    pub magic: MaybeNan<f64>,$/&\n    \/\/\/ Counter works like Taunt.\n    pub taunts: bool,\n    \/\/\/ The chance that a hit lands twice.\n    pub double: MaybeNan<f64>,\n    \/\/\/ The part of a heal that a second member gets, in percent.\n    pub splash: u32,/
s/^        stats, stamina: energy[.]maximum, .* magic: magic[.]combat,$/& taunts: false, double: fp(0), splash: 0,/
s/^    if turn[.]action == TAUNT {$/    if turn.action == TAUNT || (turn.action == COUNTER \&\& m.fighter.taunts) {/
s/^        let (rolled, hit, mark, last) = strike(($/        let attack = (/
s/^        ), report[.]seed);$/        );\n        let (rolled, hit, mark, last) = strike(attack, report.seed);/
s/^        let effect = match tactics::effect(action) {$/        if hit > 0 { total = total.saturating_add(twice(who, action, m.fighter.double, attack, foe, report)); }\n&/
/^fn mend(/,/^}$/s/^    Ok(())$/    if alone { return Ok(()); }\n    splash(who, target, action, healed.requested, party, log)/

# Gear of a database can give more health than the healthiest gear of the program, and Vanguard adds to it.
s/^\/\/\/ but nobody has more health than 160 Vitality and the healthiest equipment give[.]$/\/\/\/ and gear can give more health than the program knows./
s/^    m[.]hp <= 900 + outfit::MAX_HEALTH && /    m.hp <= 1_000_000 \&\& /
s/fine(member(1037), /fine(member(1_000_000), /
s/fine(member(1038), /fine(member(1_000_001), /
