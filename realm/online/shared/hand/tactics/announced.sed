# Lets a single enemy announce its strong attacks, and a template react to them. announced.rt has the new rules.
# A fight that starts without `wits` goes on as before.
s/^    pub mob_attack: bool,$/&\
    pub mob_spell: bool,\
    \/\/\/ The enemy had announced this attack.\
    pub mob_strong: bool,/
s/mob_channel: false, mob_attack: false, cleansed:/mob_channel: false, mob_attack: false, mob_spell: false, mob_strong: false, cleansed:/
s/^    defend: bool,$/&\
    power: u32,\
    strong: bool,/
s/defend: pinned, heal: 0, effect: None,$/& power: 100, strong: false,/
s/^        rule[.]magic = mob[.]spell;$/&\
        rule.power = mob.power;/

/^struct Pattern {$/,/^}$/s/^    id: u32,$/    spells: [Option<roster::Spell>; 4],/
s/^    let mut rounds = \[0u32; 4\];$/&\
    let mut spells: [Option<roster::Spell>; 4] = [None; 4];/
s/{ rounds\[i\] = s[.]round; }/{\
            rounds[i] = s.round;\
            spells[i] = Some(s);\
        }/
s/^    Pattern { id, rounds,/    Pattern { spells, rounds,/
s/= roster::spell(p[.]id, (pick[.]index - 1) as u32) {/= p.spells[(pick.index - 1) as usize] {/

s/^    slot: &Slot, book: &talents::Book, stock: &\[u32; 17\],$/& tells: Option<\&Tells>,/
s/^    state[.]round = turn;$/&\
    let mob = planned(pattern, turn, state, tells);\
    let sight = watch(state, mob, limits, players[0], foe);/
s/^    let mut step = select(slot, book, state, limits, stock);$/    let mut step = match tells {\
        Some(t) => choose(t, turn, \&sight, book, state, limits, stock),\
        None => select(slot, book, state, limits, stock),\
    };/
/^    let mob = cast(pattern, turn, has(&state[.]active, true, "pinned"));$/d
s/^    step[.]mob_attack = mob[.]attack;$/&\
    step.mob_spell = mob.spell;\
    step.mob_strong = mob.strong;\
    stagger(state, \&step);/

s/might, true)?;$/might, true, None)?;/
s/^        m, prefix, \(.*\) might, record)/        m, prefix, \1 might, record, None)/
s/^    might: Might, record: bool,$/& wits: Option<\&onlineplans::Wits>,/
s/^    let rotation = pattern(m[.]id, prefix);$/&\
    let (tells, seed) = prepare(rotation, slots, wits, seed);/
s/seed: b, used: 2,/seed: b, used: 2 + flag(wits.is_some()),/
s/&players, hero[.]skill, foe, slot, book, stock)?;$/\&players, hero.skill, foe, slot, book, stock, tells.as_ref())?;/

# In journal.rt
s/^pub const MAX_EVENTS: usize = 801;$/pub const MAX_EVENTS: usize = 901;/
s/^    Fall, Harm, Cure,$/    Fall, Harm, Cure, Warning,/
