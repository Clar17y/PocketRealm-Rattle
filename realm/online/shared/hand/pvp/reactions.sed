# Lets the template of a fighter react to what it sees of the other one. reactions.rt has the new choice.

# In fight.rt
s/^    pub slots: Vec<Slot>,$/&\
    pub wits: Wits,/
s/^    slots: Vec<Slot>,$/&\
    wits: Wits,/
s/^        slots: l[.]slots[.]clone(), book: l[.]book,$/        slots: l.slots.clone(), wits: l.wits.clone(), book: l.book,/
/^fn condition(/,/^}$/d
/^fn choose(/,/^}$/d
s/choose(pair\[0\], state, false, round)?, choose(pair\[1\], state, true, round)?/choose(pair, state, false, round)?, choose(pair, state, true, round)?/
s/^use rotations::{COUNT, Slot};$/use onlineplans::Wits;\
&/

# In fight_tests.rt
s/mask: 0, worn: \[0; 12\], slots, book: TALENTS,/mask: 0, worn: [0; 12], slots, wits: onlineplans::simple(), book: TALENTS,/
