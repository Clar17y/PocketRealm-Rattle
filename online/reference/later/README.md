# Rules that only a later version has

The original at `49b2bb4e` sells three raid sets and promises bonuses for them, but no code gives any. Whoever wants to change
what an action costs or how much a trip finds has to change its code. It knows six attributes, and the bonuses of its gear often
don't fit the piece.
Later versions of the TypeScript server give the bonuses of the sets, read those numbers from a table, have nine attributes and fairer
bonuses, by the same rules as our server: [the numbers and the sets](../../../realm/online/NUMBERS.md), [the bonuses of gear](../../../realm/online/GEAR.md).
So here those later versions are the yardstick. They played four cases, and other servers can play them again with the same clock and the same dice.

| Recording | Steps | Play |
| --- | --- | --- |
| [later-costs](later-costs.mjs) | 42 | Everything that costs turns at other prices, two Arena fights with another K-factor, and four trips with other chances |
| [later-raid-sets](later-raid-sets.mjs) | 53 | Four heroes in raid sets conquer the five rooms of a raid: the first in 35 single rounds, the others with Auto-Resolve |
| [later-attributes](later-attributes.mjs) | 115 | Four heroes with nine attributes at work: health and rest, fights, rooms, duels, two world bosses, trips, mining, the workshop and a raid |
| [later-bonuses](later-bonuses.mjs) | 46 | Every way to a piece of gear with bonuses: a monster's loot, caches, the workshop, the forge and a gift from the office |

The first two cases are by the commit [`e2cd7987`](https://github.com/Clar17y/PocketRealm/commit/e2cd7987a4bf57dd9d96787b65567ccd16eddcd4), the other two are by
[`57454bf0`](https://github.com/Clar17y/PocketRealm/commit/57454bf0dba20f8b2b9f43237ea98d0f1e4be5c4).
[lab.py](lab.py) is the [reference laboratory](../README.md) with the cases and the recordings of this folder and one more table for the
[shared numbers](../../../realm/online/numbers.sql), so it compares the same things: answers, live messages and all changed rows. Every case begins with an empty
table, and then the original's numbers count. [environment.json](environment.json) names the commits and the images that made the recordings.

Neither the original nor a later version asks the database for the order of a player's skills or gear. The later version works an
action out in memory and reads the skills before it changes one. So in its cases the order of these two lists does not count.

## Run

First build the image of the [reference laboratory](../README.md#run-from-the-rattle-repository-root).
Then, from the root of this repository, with `GAME` as a repository that contains the original and for the first and the third
command also the later commits:

```
python -B -m online.reference.later.lab --game GAME replay later-costs later-raid-sets later-attributes later-bonuses
python -B -m online.reference.later.lab --game GAME --server PROGRAM replay later-costs later-raid-sets later-attributes later-bonuses
python -B -m online.reference.later.lab --game GAME record later-costs later-raid-sets later-attributes later-bonuses
python -B -m unittest online.reference.later.test_lab
```

The first command lets the later versions play their own recordings again. The second one compares another program with them.
The third one records the cases anew. The image of a later version is built from the image of the original, without a network.
Only if its packages are others, as in `57454bf0`, it is built like the original, from the package registry.
The [complete check of our server](../../server/REPORT.md) plays these recordings too and accepts no difference.

## What the other prices and chances show

All thirteen numbers differ from the original's, and no two of them are equal.

- A fight, a room at once, a duel with a friend, a look at an opponent, a challenge, a revenge and the places at a boss and in a raid
  are each refused with one turn too few. With five turns more than the price, those five are left.
- A room that is fought by hand costs its two monsters at the end.
- Gathering is refused below the price. While an event lowers the yield, each action costs more.
- Two attackers lose their fights. A fight between equals moves 37 points at a K-factor of 75, and the next one moves 45.
- Two fighters sign up for each round of a boss. When the first round is over, only one of them can pay for the second.
- Four trips of a guild member find monsters, encounter sites, resource nodes and hidden caches: one as usual, one on the trail of a family, one
  in search of ore, and one by a Champion while an event brings more monsters. Before each trip the page with the estimate is asked.

One case with one set of dice cannot show every number. [shared_costs.py](../../../realm/online/trial/shared_costs.py) tries the limits of each
number, numbers that change between two actions, and the exact finds of thirteen more trips.

## What the raid shows

- The tank buys a fourth piece of its set and puts it on. One of its other pieces is broken and counts for nothing.
- One hero wears two pieces of one set and two of another one, and gets the small bonus of both.
- The tank takes its helm off after the first round. It keeps its bonuses until this room is won, and has fewer in the next one.
- 8 second hits after all four kinds of attack in the archer's plan. One shot hits 3 enemies twice.
- 20 splashes after both kinds of heals in the healer's plan.
- Counters that taunt, and one that does not, because the tank wears only three pieces.
- A return from a knock-out with 30% of the raised health.
- Drinks that are refused because nobody has any, with an attack, a heal or a counter in their place.

The log takes the names of all actions of a round from the plan of the first member. So that hero's plan names the actions of the whole party.
The monsters of the last three rooms begin with a third of their usual health, because four heroes are too few for them.

One raid with one set of dice cannot show every case. [raid_sets.py](../../../realm/online/trial/raid_sets.py) tries other percentages, half a set,
broken gear and gear that comes off or goes on during a raid. The [tests of the fight](../../../realm/online/shared/hand/raidfight/sets_tests.rt) try
Counter, the second hit and the splash each by itself.

## What the nine attributes show

All fourteen numbers have a value with which every attribute does something, and most are those of PocketRealm.
Only the limit of the finds is lower, because PocketRealm keeps the original's.

- A hero puts one point into each of the nine attributes and gets all nine back for a scroll. The office sets them too.
- Everybody's health, stamina and mana come back with a minute, with a short rest and with a long one. The estimates say the same as the rest.
- An archer, a dodger and a mage fight a beast that bites and a queen who casts spells. The archer falls once and gets up again.
- An elite and a mini-boss have blows that never miss. 6 of them glance off the heroes who dodge well, and do half the damage.
- The Arena, a friend, a training fight, and the look at an opponent. In the room, the duels and the raid some blows hit twice, and others are critical.
- Two world bosses play the four rounds that they repeat. Some of their attacks miss. A spell for everybody never does, but it can glance off.
- Three heroes make the same trip with the same dice. The one with 20 Perception finds four things, the one with 9 three, and the one with none two.
  A journey has nothing but ambushes, so Perception changes nothing there.
- Luck helps at the rock and in the workshop: without the points the same dice would have made a rare sword and three common ones.
- Four heroes conquer the first room of a raid in single rounds and the second one at once.

The trial [attributes.py](../../../realm/online/trial/attributes.py) tries the limits, numbers that change between two actions, and what happens without them.

## What the bonuses of gear show

- A monster leaves twelve pieces: once in a bag with room for them, and once outside of a full one.
- 31 hidden caches hold ten pieces of gear, five of them with bonuses that go by the level and the weight class of the piece.
- Three batches of five pieces from the workshop. All five are different, because nothing else could tell them apart.
- A sword, a satchel, a charm and a helm go through the forge until they are legendary, and then once more to draw all bonuses again.
  Two of them begin with a bonus that their slot no longer offers. They keep it until then.
- The office gives away 53 legendary pieces of 19 kinds. All twelve bonuses come up, and the piece that nobody can wear has none.
- Vex describes his two shields by their rows. The Arena counts only the strongest of the three kinds of power on a piece.
