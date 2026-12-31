# A database can hold other raid monsters than the program. So every foe carries the numbers that it has in its room, and
# a room knows those of the two kinds that a boss can call. The names and the patterns still belong to the program.
/^pub struct Foe {$/,/^}$/s/^    pub id: u32,$/&\n    pub own: Enemy,/
/^pub struct Room {$/,/^}$/s/^    pub hazard: bool,$/&\n    \/\/\/ The kinds 5 and 6.\n    pub calls: [Enemy; 2],/
/^fn known(theme: u32, id: u32)/,/^$/d
s/^pub fn foe(theme: u32, id: u32) -> Result<Foe, &'static str> {$/pub fn foe(id: u32, own: Enemy) -> Foe {/
s/^    Ok(Foe { id, hp: known(theme, id)?[.]cap, \(.*\) })$/    Foe { id, own, hp: own.cap, \1 }/
s/known(\(room[.]\)\{0,1\}theme, foe[.]id)?/foe.own/
s/^    theme: u32, who: /    who: /
s/^    theme: u32, foe: &Foe, /    foe: \&Foe, /
s/^    theme: u32, round: u32, foes: /    room: \&Room, round: u32, foes: /
s/^fn turn_boss(theme: u32, /fn turn_boss(/
s/^fn summon(theme: u32, /fn summon(calls: \&[Enemy; 2], /
s/\(assault\|turn_boss\|replace\|blows\)(theme, /\1(/
s/^    enemies(theme, /    enemies(room, /
s/pattern_of(theme, foe, round)/pattern_of(room.theme, foe, round)/
s/summon(theme, round, there/summon(\&room.calls, round, there/
s/^        called[.]push(foe(theme, id)?);$/        called.push(foe(id, *calls.get(code.saturating_sub(5) as usize).ok_or(LOST)?));/

# The tests of the original's numbers. Those for other numbers are in rows.rt.
s/^    Active, DEFEND, ELIXIR, Foe, /    Active, DEFEND, ELIXIR, Enemy, Foe, /
s/^    chance, fighter, foe, fp, /    chance, enemy, fighter, fp, /
s/turn_boss(0, /turn_boss(/
s/summon(1, 3, /summon(\&calls(1), 3, /
s/Room { theme: 0, hazard: \([a-z]*\) }/Room { theme: 0, hazard: \1, calls: calls(0) }/
s/Room { theme, hazard: false }/Room { theme, hazard: false, calls: calls(theme) }/
