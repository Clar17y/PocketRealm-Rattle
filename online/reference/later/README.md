# Rules that only a later version has

The original at `49b2bb4e` sells three raid sets and promises bonuses for them, but no code gives any. And whoever wants to change
what an action costs or how much a trip finds has to change its code.
A later version of the TypeScript server gives the bonuses and reads those numbers from a table, by [the same rules](../../../realm/online/NUMBERS.md) as our server.
An even later one has [raids for one player](../../../realm/online/COMPANIONS.md).
So here those later versions are the yardstick. They played three cases, and other servers can play them again with the same clock and the same dice.

| Recording | Steps | Play |
| --- | --- | --- |
| [later-companions](later-companions.mjs) | 58 | An archer begins five raids. Companions help to win two of them, the first round by round and the second room by room, and the third is given up. Alone the archer loses the fourth and gives the fifth up |
| [later-costs](later-costs.mjs) | 42 | Everything that costs turns at other prices, two Arena fights with another K-factor, and four trips with other chances |
| [later-raid-sets](later-raid-sets.mjs) | 53 | Four heroes in raid sets conquer the five rooms of a raid: the first in 35 single rounds, the others with Auto-Resolve |

The later version is the commit [`e2cd7987`](https://github.com/Clar17y/PocketRealm/commit/e2cd7987a4bf57dd9d96787b65567ccd16eddcd4), and for
`later-companions` it is [`e2bb7535`](https://github.com/Clar17y/PocketRealm/commit/e2bb7535e678e36c16064f05d87127edbab73c94).
[lab.py](lab.py) is the [reference laboratory](../README.md) with the cases and the recordings of this folder and with three more tables: the
[shared numbers](../../../realm/online/numbers.sql), the companions and [their raids](../../../realm/online/companions.sql). So it compares the same things:
answers, live messages and all changed rows. Every case begins with empty tables. Without shared numbers the original's count, and the case adds the companions.
[environment.json](environment.json) names both commits and the images that made the recordings.

## Run

First build the image of the [reference laboratory](../README.md#run-from-the-rattle-repository-root).
Then, from the root of this repository, with `GAME` as a repository that contains the original and for all but the second
command also the later commits:

```
python -B -m online.reference.later.lab --game GAME replay later-costs later-raid-sets
python -B -m online.reference.later.lab --game GAME --server PROGRAM replay later-costs later-raid-sets later-companions
python -B -m online.reference.later.lab --game GAME record later-costs later-raid-sets
python -B -m unittest online.reference.later.test_lab
```

The first command lets the later version play its own recordings again. The second one compares another program with them.
The third one records both cases anew. `later-companions` needs calls of its own for both, because another version has recorded it.
The image of the later version is built from the image of the original, without a network. The one for `later-companions` has newer packages
and gets them from the registry, like the original's.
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

## What the raids for one player show

- Every refusal before a start: an unknown raid, an unknown companion, a level, a knock-out, a purse and a turn bank that are too small, and a raid that is under way.
- An order that arrives again, and orders for another room, another attempt and another raid, change nothing. Nobody gives up a raid that they don't see.
- The archer takes the hood off after two rounds and puts it on again after the room, and both count from the next round on. At the same time the numbers and the plan of a companion change in the table.
- Single rounds name an enemy and somebody to heal. Potions are drunk until the bag is empty.
- A room that is lost and then won, also with its tokens, and a last room with the reward for the whole raid.
- The raid that was won is closed for a week. The one that was lost three times without a won room can begin again at once.
- A raid without companions.
- The raid bestiary counts every monster that fell, also those that a boss called and that fell within the same order. Six of them have fallen often enough to show their strength and their moves.

The monsters of the last two rooms of the first raid have a third of their usual health, because the heroes of the original's world are weak.
[companions.py](../../../realm/online/trial/companions.py) tries what no recording can show, such as two orders in the same moment.
