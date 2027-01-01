# Speed, Spirit and a dodge that softens a sure blow belong into the fight itself, see "What attributes give" in NUMBERS.md.
# Their rules are in edge.rt and in onlinestats. These lines only call them. They work on what announced.sed has made.
/^pub struct Hero {$/,/^}$/s/^    magic: F,$/&\n    double: F,\n    glancing: F,/
s/^    Ok(Hero { stats, \(.*\), magic: magic[.]combat })$/    Ok(Hero { stats, \1, magic: magic.combat, double: fp(0), glancing: fp(1) })/
s/^            row[.]strikes[.]push(strike);$/&\n            if landed \&\& !jumped {\n                let (more, word) = twice(foe, \&f.hero, \&swing, strike, f.seed);\n                f.seed = word;\n                if let Some(second) = more {\n                    total = total.saturating_add(second.damage);\n                    f.player_hits = f.player_hits.saturating_add(1);\n                    row.strikes.push(second);\n                }\n            }/
s/^\/\/\/ Result 0 is a move without a blow, 1 blocked, 2 dodged and 3 a hit[.]$/\/\/\/ Result 0 is a move without a blow, 1 blocked, 2 dodged, 3 a hit and 4 a sure blow that only glances./
/^fn answer(/,/^}$/{
s/^                if is_plain(kind) {$/                if is_plain(kind) || f.hero.glancing < fp(1) {/
s/^                reply[.]result = if landed { 3 } else { 2 };$/                reply.result = if landed { 3 } else if is_plain(kind) { 2 } else { 4 };/
s/^                if landed {$/                if reply.result != 2 {/
s/^                    reply[.]damage = super::hurt(.*$/&\n                    if !landed { reply.damage = onlinestats::glancing(reply.damage, f.hero.glancing); }/
}
