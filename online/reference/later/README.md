# Rules that only a later version has

The original at `49b2bb4e` sells three raid sets and promises bonuses for them, but no code gives any. Whoever wants to change
what an action costs or how much a trip finds has to change its code. Most monsters strike without a warning, and no dungeon goes on
after its last room.
Later versions of the TypeScript server give the bonuses, read those numbers from a table, let monsters announce their strong attacks and have
a dungeon without a last floor, by the same rules as our server: [the numbers and the sets](../../../realm/online/NUMBERS.md),
[the announced attacks](../../../realm/online/ANNOUNCED.md), [the dungeon](../../../realm/online/parts/battle/CONTRACT.md#the-endless-dungeon).
So here those later versions are the yardstick. They played four cases, and other servers can play them again with the same clock and the same dice.

| Recording | Steps | Play |
| --- | --- | --- |
| [later-costs](later-costs.mjs) | 42 | Everything that costs turns at other prices, two Arena fights with another K-factor, and four trips with other chances |
| [later-raid-sets](later-raid-sets.mjs) | 53 | Four heroes in raid sets conquer the five rooms of a raid: the first in 35 single rounds, the others with Auto-Resolve |
| [later-announced](later-announced.mjs) | 146 | Four heroes react to announced attacks and choose whom they hit: in camps, against single monsters, on trips, in practice, in duels, in two raids and against a world boss |
| [later-dungeon](later-dungeon.mjs) | 121 | Three heroes in the endless dungeon: one goes down 33 floors with a plan, one fights by hand, and one is too weak |

The first two cases are by the commit [`e2cd7987`](https://github.com/Clar17y/PocketRealm/commit/e2cd7987a4bf57dd9d96787b65567ccd16eddcd4), the third one is by
[`11acde48`](https://github.com/Clar17y/PocketRealm/commit/11acde48c120cd06863487e961d810690eaa931a) and the fourth one by
[`14761c22`](https://github.com/Clar17y/PocketRealm/commit/14761c22441d278330aab14764efcbd8f86597b0).
[lab.py](lab.py) is the [reference laboratory](../README.md) with the cases and the recordings of this folder and with the tables that each
version has more: one for the [shared numbers](../../../realm/online/numbers.sql), two for [reactions and targets](../../../realm/online/template_parts.sql)
and three for the [dungeon](../../../realm/online/trial/dungeon.sql).
So it compares the same things: answers, live messages and all changed rows. Every case begins with these tables empty,
and then the original's numbers count. [environment.json](environment.json) names the commits and the images that made the recordings.

The second and the third version work an action out in memory and read the skills of a player before they change one. The original reads
them afterwards. None of them asks the database for an order, so in the cases by those two their order does not count.

Every server keeps a fight that is going on in the dungeon in a form of its own. So of that column the laboratory only compares whether
it holds a fight. The case itself makes sure that later answers show the same rounds as the earlier ones.

## Run

First build the image of the [reference laboratory](../README.md#run-from-the-rattle-repository-root).
Then, from the root of this repository, with `GAME` as a repository that contains the original and for the first and the third
command also the later commits:

```
python -B -m online.reference.later.lab --game GAME replay later-costs later-raid-sets later-announced later-dungeon
python -B -m online.reference.later.lab --game GAME --server PROGRAM replay later-costs later-raid-sets later-announced later-dungeon
python -B -m online.reference.later.lab --game GAME record later-costs later-raid-sets later-announced later-dungeon
python -B -m unittest online.reference.later.test_lab
```

The first command lets the later versions play their own recordings again. The second one compares another program with them.
The third one records the cases anew. The image of a later version is built from the image of the original, without a network.
Only if its packages are others, as in `11acde48` and `14761c22`, it is built like the original, from the package registry.
The [complete check of our server](../../server/REPORT.md) plays these recordings too. It accepts one [named difference](../../server/differences.json)
in each of the three duels: our server and still later versions also say [what the opponent wears](../../../realm/online/parts/people/CONTRACT.md#sparring-and-arena).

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

## What the announced attacks show

- A template is created with targets and reactions and then changed: another name, other steps, no reactions, and all as before.
  A reaction without its threshold, with an unknown move and with one that was not learned is refused and changes nothing.
- Two heroes play the three rooms of a camp round by round, two others with Auto-Resolve. The rooms have ordinary monsters with blows and
  with magic, one with a prefix, an elite and a mini-boss. In every third round by hand the player points at a monster.
- A counter or a ward costs a monster its next move 25 times in the camps and 30 times in the fights with one monster.
- One template drinks without having a potion. Its reaction then leaves the step alone, and if that is a potion too, its other move comes.
- Five fights with one monster, two trips with ambushes, two practice fights, a duel with a friend and one in the Arena. Nobody announces
  anything in the duels, but the reactions to health and to the number of enemies count.
- In the raid of one player the log says how hard an announced attack is going to strike. In the one with three it leaves that out.
- A world boss with three fighters, for four rounds.

The raids begin with a round for everybody in the first room and then jump to a room whose monsters announce something. All monsters of a raid begin with
fewer health points, because the parties are small. The log of a raid takes the names of all moves from the plan of the first member, so that
hero's plan names the moves of the whole party.

One case with one set of dice cannot show every limit. [announced.py](../../../realm/online/trial/announced.py) tries them, and the
[worked examples](../../../realm/online/shared/plans/CONTRACT.md#the-worked-examples) have a case for every rule.

## What the dungeon shows

- A hero with a plan clears 33 floors and falls on the next one. On the way the hero takes each of the twelve bonuses at least once, and meets
  three elites and three mini-bosses. The plan wards and counters hard blows, and hits everybody when there are three or more.
- A second hero has a higher level, so the same monsters are stronger. This one fights two floors by hand: with the plan, with a target, with
  moves and with a potion. In the middle of the first fight the same plan is saved again, which changes nothing. Then it is changed, and that
  counts like a move by hand. Before the first round of the second fight a change is free.
- A third hero is too weak, runs away with a bonus for the bag, comes back and falls. Of seven hides five are left the first time, and four
  the second time.
- A counter or a ward costs a monster its next move 11 times.
- Every request is refused outside of a run. Twelve more refusals come from a request at the wrong moment, an unknown name, a knock-out or
  too few turns.
- The price of a fight comes from the table, a task counts the kills, a guild makes its member learn faster, and an event of the world above
  changes nothing below. Loot without room in the bag waits.
- The ranking with the computer players, and the history of fights.

The TypeScript server saves only sixteen digits of a decimal in a column of JSON. After a round by hand it could go on with 109.2 stamina where
our server still has 109.19999999999999. So the heroes and the dice of this case are chosen in such a way that every number fits.

One visit with one set of dice cannot show every case. [dungeon.py](../../../realm/online/trial/dungeon.py) tries fights through two servers,
requests at the same moment, seasons and the places of the computer players. The [examples](../../../realm/online/parts/battle/src/dungeon/dungeonExamples.json)
have a case for every rule that only counts.
