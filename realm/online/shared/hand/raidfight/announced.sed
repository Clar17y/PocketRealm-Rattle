# Members react to what the enemies have announced and choose whom they hit. The rules are in announced.rt, these lines only
# call them. A potion that can't be drunk is settled there before the round, so nobody gets another move after it.
/^pub struct Member {$/,/^}$/s/^    pub slots: Vec<Slot>,$/&\
    pub wits: Wits,\
    \/\/\/ Whom a move on one enemy hits in this round.\
    pub aim: u32,/
/^pub struct Foe {$/,/^}$/s/^    linked: bool,$/&\
    \/\/ The deed that it has announced for this round.\
    tells: Option<u32>,/
s/linked: false }/linked: false, tells: None }/
/^fn choose(m: &Member) -> Pick {$/,/^}$/d
/^\/\/ One-based[.] The chosen enemy while it stands,/,/^}$/d
/^\/\/ Pays and recovers here, and once more with everyone else/,/^}$/d
/^fn met(slot: &Slot, m: &Member) -> u32 {$/,/^}$/d
/^    other: u32,$/d
s/action: DEFEND, other: COUNT, paid: false/action: DEFEND, paid: false/
/^        turn[.]other = pick[.]alternate;$/d
s/^fn open(who: u32, m: &mut Member, log: &mut Vec<Line>) -> Turn {$/fn open(who: u32, m: \&mut Member, foes: \&[Foe], log: \&mut Vec<Line>) -> Turn {/
s/^        let pick = choose(m);$/        let pick = choose(m, foes);/
s/open(small(who), m, &mut report[.]log)/open(small(who), m, foes, \&mut report.log)/
s/aim(foes, m[.]target)/aim(foes, m)/
s/^    let opposed = small(foes[.]len());$/&\
    for foe in foes.iter_mut() { foe.tells = announced(theme, foe, round)?; }/
/^    let mut refused: Vec<usize> = Vec::new();$/d
s/^        if !drink(small(who), m, t, &mut report[.]log) && t[.]other < COUNT { refused[.]push(who); }$/        drink(small(who), m, t, \&mut report.log);/
/^    for who in refused { replace(/d
/^        let step = pattern_of(theme, foe, round[.]saturating_add(1))?;$/d
s/^        if step[.]announced { report[.]log[.]push(line(WARNING, foe[.]id, step[.]deed)); }$/        if let Some(what) = announced(theme, foe, round.saturating_add(1))? {\
            report.log.push(warning(foe, what, party));\
        }/
s/^use rotations::{COUNT, Slot};$/use onlineplans::Wits;\
&/
# The blows of an enemy and what it announces need the same numbers.
/^    let enemy = foe[.]own;$/,/^    let (low, high) = reach(enemy[.]low, enemy[.]high, gain, copies);$/c\
    let enemy = foe.own;\
    let (low, high) = reached(foe);

# In tests.rt
s/fighter: hero, slots: Vec::new(), stock/fighter: hero, slots: Vec::new(), wits: onlineplans::simple(), aim: 0, stock/
