# A rule that only a later version has

The original at `49b2bb4e` sells three raid sets and promises bonuses for them, but no code gives any.
A later version of the TypeScript server does, by the same [ten rules](../../../realm/online/NUMBERS.md#bonuses-of-a-raid-set) as our server.
So here that later version is the yardstick. It played one raid, and other servers can play it again with the same clock and the same dice.

| Recording | Steps | Play |
| --- | --- | --- |
| [later-raid-sets](later-raid-sets.mjs) | 53 | Four heroes in raid sets conquer the five rooms of a raid: the first in 35 single rounds, the others with Auto-Resolve |

The later version is the commit [`6f1f06a3`](https://github.com/Clar17y/PocketRealm/commit/6f1f06a31dbf1476d23539ad28f830222d954085).
[lab.py](lab.py) is the [reference laboratory](../README.md) with the case and the recording of this folder, so it compares the same things:
answers, live messages and all changed rows. [environment.json](environment.json) names the commit and the images that made the recording.

## Run

First build the image of the [reference laboratory](../README.md#run-from-the-rattle-repository-root).
Then, from the root of this repository, with `GAME` as a repository that contains the original and for the first and the third
command also the later commit:

```
python -B -m online.reference.later.lab --game GAME replay later-raid-sets
python -B -m online.reference.later.lab --game GAME --server PROGRAM replay later-raid-sets
python -B -m online.reference.later.lab --game GAME record later-raid-sets
python -B -m unittest online.reference.later.test_lab
```

The first command lets the later version play its own recording again. The second one compares another program with it.
The third one records the raid anew. The image of the later version is built from the image of the original, without a network.
The [complete check of our server](../../server/REPORT.md) plays this recording too and accepts no difference.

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
