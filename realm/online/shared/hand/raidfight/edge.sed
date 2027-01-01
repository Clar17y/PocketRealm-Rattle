# The shared numbers can make a move glance that always hits, see "What attributes give" in NUMBERS.md. These lines work on
# what rows.sed and sets.sed have made.
/^pub struct Room {$/,/^}$/s/\n    pub calls: \[Enemy; 2\],$/&\n    \/\/\/ What a dodge leaves of a blow that always hits. At 1 nobody dodges it.\n    pub glancing: MaybeNan<f64>,/
s/^pub const FELLED: u32 = 3;$/&\n\/\/\/ Added to the mark of somebody who dodged a move that always hits.\npub const GLANCED: u32 = 4;/
s/^    foe: &Foe, what: u32, deed: Deed, /    glancing: F, foe: \&Foe, what: u32, deed: Deed, /
s/^            blows(foe, /            blows(room.glancing, foe, /
s/^        if !deed[.]sure {$/        let mut glanced = false;\n        if !deed.sure || glancing < fp(1) {/
s/^            if !(draw(report[.]seed) < chance(enemy[.]accuracy, avoid)) {$/            glanced = !(draw(report.seed) < chance(enemy.accuracy, avoid));\n            if glanced \&\& !deed.sure {/
s/^        let (rolled, hit) = blow((.*), report[.]seed);$/&\n        let hit = if glanced { onlinestats::glancing(hit, glancing) } else { hit };/
s/^        if m[.]hp == 0 { entry[.]mark = FELLED; }$/&\n        if glanced { entry.mark = entry.mark.saturating_add(GLANCED); }/

# The numbers of a database can give larger pools than the program knows.
s/^    fp(0) <= pool && pool <= fp(1000)$/    fp(0) <= pool \&\& pool <= fp(100_000)/
s/m[.]stamina = fp(1001)/m.stamina = fp(100_001)/

# The tests of the original have its blows.
s/calls: calls(\([a-z0-9]*\)) }/calls: calls(\1), glancing: fp(1) }/
