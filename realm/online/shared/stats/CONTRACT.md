# What attributes give (`onlinestats`)

The rules of [What attributes give](../../NUMBERS.md#what-attributes-give) that need no database. Their numbers come from the
[table](../numbers/CONTRACT.md) and can change while the game runs.

- `Rules::of(numbers)` names the 14 numbers in the order of the page. `Rules::default()` has those of the original, and with
  them every function here gives what the original gives.
- `maximum`, `healing`, `critical`, `profession`, `finding` and `bossed` are one line of the page each. They calculate in
  binary64 and round where the page says so.
- `offers(attribute)` tells whether players can put points into an attribute. The original's six are always there.
- `Extra` has the points in Spirit, Speed and Perception.
- `edge(evasion, extra)` is what a fight does not know from the original's stats: more initiative, the chance that a hit
  lands twice, larger pools and what a round adds to them. An `Edge` goes into every kind of fight. `plain()` is that of a hero
  of the original.
- `again(chance, seed)` decides whether a hit lands twice. It draws one word if there is a chance, and none without one.
- `glancing(damage, share)` is what an attack that always hits does to somebody who dodges it.

The fights call `again` and `glancing` themselves. Files named `edge.sed` and `edge.rt` put the calls into the original's rules:
[monsters](../hand/tactics), [duels](../hand/pvp), [rooms](../../parts/battle/siteplay), [world bosses](../hand/bossfight)
and [raids](../hand/raidfight).

## Proved, for every chance, seed, damage and share

- `again` and `glancing` follow [their rules](specs/Lib.antt).
- A glancing blow takes at least one point.

Everything else is tested: with the original's numbers against the original's formulas, and with the numbers of the live game
against values worked out by hand.
