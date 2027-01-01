# Members with `wits` react to what the enemies have announced and choose whom they hit. The rules are in announced.rt, and
# these lines only call them. Without `wits` a room goes on as before.
/^pub struct Member {$/,/^}$/s/^    pub slots: Vec<Slot>,$/&\
    pub wits: Option<Wits>,\
    \/\/\/ Whom a move on one enemy hits in this round.\
    pub aim: u32,/
/^pub struct Foe {$/,/^}$/s/^    linked: bool,$/&\
    \/\/ The deed that it has announced for this round.\
    tells: Option<u32>,/
s/linked: false }/linked: false, tells: None }/
s/^fn open(who: u32, m: &mut Member, log: &mut Vec<Line>) -> Turn {$/fn open(who: u32, m: \&mut Member, foes: \&[Foe], log: \&mut Vec<Line>) -> Turn {/
s/^        let pick = choose(m);$/        let pick = react(m, foes);/
s/open(small(who), m, &mut report[.]log)/open(small(who), m, foes, \&mut report.log)/
s/aim(foes, m[.]target)/aimed(foes, m)/
s/^    let opposed = small(foes[.]len());$/&\
    for foe in foes.iter_mut() { foe.tells = announced(theme, foe, round)?; }/
s/^        if step[.]announced { report[.]log[.]push(line(WARNING, foe[.]id, step[.]deed)); }$/        if let Some(entry) = warning(foe, \&step, party, \&turns) { report.log.push(entry); }/
s/^use rotations::{COUNT, Slot};$/use onlineplans::Wits;\
&/
# The blows of an enemy and what it announces need the same numbers.
/^    let enemy = foe[.]own;$/,/^    let (low, high) = reach(enemy[.]low, enemy[.]high, gain, copies);$/c\
    let enemy = foe.own;\
    let (low, high) = reached(foe);

# In tests.rt
s/fighter: hero, slots: Vec::new(), stock/fighter: hero, slots: Vec::new(), wits: None, aim: 0, stock/
