# Lets the enemies of a room announce their strong attacks. announced.rt has the new rules, and `Foe::start` switches them on.
# A fight that an earlier version has saved goes on without them.
/^pub const PINNED: u32 = 14;$/a\
/// The attacks of an ordinary enemy that announces its strong one.\
pub const LIGHT: u32 = 15;\
pub const STRONG: u32 = 16;\
/// Not a move either. The hero has blocked what this enemy had announced.\
pub const STAGGERED: u32 = 17;
s/^        ATTACK => if magic {/        ATTACK | LIGHT => if magic {/
s/^        _ => "Pinned",$/        STRONG => if magic { "Magic Burst" } else { "Heavy Blow" },\
        STAGGERED => "Staggered",\
&/

/^pub struct Foe {$/a\
    /// How many of its moves it skips before its first one.\
    pub start: Option<u32>,
s/effects: Vec::new(), accuracy: s.accuracy,/effects: Vec::new(), start: None, accuracy: s.accuracy,/
s/^    match super::phase(foe.role, round) {$/    let at = round.saturating_add(foe.start.unwrap_or(0));\
    if foe.role == 0 \&\& foe.start.is_some() { return if at % 3 == 0 { data::STRONG } else { data::LIGHT }; }\
    match super::phase(foe.role, at) {/

s/super::stance(foe.hp, has(&foe.effects, "pinned"), f.hp)/super::stance(foe.hp, hindrance(\&foe.effects).is_some(), f.hp)/
s/= if way == 1 { data::PINNED } else { planned(foe, round) };/= hindrance(\&foe.effects).unwrap_or(planned(foe, round));/
s/let spell = if kind == data::ATTACK || kind == data::FINISH { foe.magic } else { casts(kind) };/let spell = is_spell(foe, kind);/
s/^                if kind == data::ATTACK {$/                if is_plain(kind) {/
s/let (power, share) = super::force(kind, foe.role);/let (power, share) = force(kind, foe.role);/
s/^                reply.result = 1;$/&\
                if foe.start.is_some() \&\& announces(foe, kind) {\
                    \/\/ The rest of this round and the next one.\
                    foe.effects.push(data::lasting("Staggered", "staggered", 0, 0, 2));\
                }/

s/^    carries, casts, hero, open, played, resolve, round,$/    Warning, announces, carries, casts, decide, first, hero, made, open, played, resolve, round, warnings,/
