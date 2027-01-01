# What a hero fights with

## Worn gear

The original server sums the stats of working gear. Combat can reuse cached or preloaded sums.
The server checks a weapon's minimum skill level on equip (`equipmentService.ts:186`). Combat still uses
the player's level in that skill. The local rules check the minimum in each fight by catalogue number.
The catalogue cannot represent a family reward with forge bonuses or a new template added to the database.

- The rules stay as they are. Their fights take a mask and twelve numbers for the gear, and this service sends the sums
  through the same two values. `packed` fills them, with a mask that no catalogue has.
- The health among these sums is the whole maximum of the hero, because level, Vitality and gear make it by the
  [shared numbers](../../NUMBERS.md#what-attributes-give). The chance of a critical hit has the part of Luck in it. Sums with the masks of an
  earlier version, as in a room that it saved, have the health of the gear alone. Then the rules add the original's for Vitality.
- `chosen`, `awarded`, `rewarded_maximum` and `rewarded` replace the rules of the same name. With packed sums,
  combat uses the player's skill levels and skips the weapon's minimum level check. Rooms saved with
  catalogue numbers still use the catalogue rules.
- The build replaces `rewarded` and `awarded` in `tactics` for monster fights and all four functions in
  `pvp` for duels. Contracts, proofs and tests are the same. The build stops when a replaced text is gone.
- `../fighters` preserves the bits of critical chance and damage. It converts the other eight sums to `u32`.
  The HP check rejects fractional gear health. Duel targets skip this check and lose the fraction.
- `rewarded` rejects zero HP, HP above the maximum, combat skills outside 1 to 100 and excess attributes.
  Duels pass maximum HP to `rewarded`. Spars and challenges supply the attacker's current
  HP separately. Discord starts both fighters at full HP. A player outside recovery
  can start a friendly spar at zero HP. The Arena rejects challenges at zero HP.
- Duels reject attack, ranged power, magic power or accuracy above 1,000. `tactics` rejects them above 1,000,000.
  Rooms, bosses and expeditions cap these values at 1,000,000.
- The slots of a bag do not count in a fight and are not sent. Boss fights read
  gear sums directly. Expeditions reuse saved stats or load them through `onlinefighters`.

## Speed, Spirit and glancing blows

More initiative, a hit that lands twice, larger pools and a dodge that softens a [sure blow](../../NUMBERS.md#glancing-blows) belong into the fight itself.
`tactics`, `pvp`, `bossfight`, `raidfight` and the rooms in `../../parts/battle/siteplay` each have a file `edge.sed` that calls them in the rules of
the original. What it calls is in `edge.rt` and in [`onlinestats`](../stats/CONTRACT.md). Every hero comes with an `Edge`. With a plain one a
fight draws the same words and has the same end and log as before. All tests of the original rules still run and say so.

## Potions

A fight takes the stored amount of a potion (`potionService.ts:51`). The rules know the 14 potions of today's seed by number.
On 21 June 2026 the seed raised the stamina potions from 30, 60 and 100 to 75, 100 and 150, and no migration changed
the rows of a running world. `bottles.sed` therefore adds two kinds to the rules as this server builds them, for 30 and 60.
The build applies it to `tactics`, to the rooms in `../../parts/battle/siteplay` and to `raidfight`, with their proofs and tests.
`../foes` finds the kind by type and amount. The names in a log and the bottles to pay come from the bag.
An unknown amount refuses a fight and is left in the bag in an expedition. A buff or a cleansing potion counts by its
type, so a fight gives what the rules say. `online check` reports an unknown amount and other stored values.

## Monsters of a raid

The numbers of a raid monster come from its row ([the contract](../../NUMBERS.md)), and a room keeps those that it was made with.
The rules in `realm/raidfight` know the original's 32 monsters by number. `raidfight/rows.sed` therefore gives every foe its own numbers
and every room those of the two kinds that a boss can call. The names, the patterns and all formulas stay as they are, with their proofs.
A last boss with more than a million health is refused, as before.

## Bonuses of raid sets

The [bonuses](../../NUMBERS.md#bonuses-of-a-raid-set) for more health, critical hits and mana are numbers that every fighter has anyway, so
`../../parts/rounds` raises them before the fight. The other three belong into it: a Counter that taunts, a second hit and the
splash of a heal. `raidfight/sets.sed` calls them in the rules of `realm/raidfight`, and `raidfight/sets.rt` has the rules for the last two.
Without a set a fight draws the same words and has the same end and log as before. All tests of the original rules still run and say so.
A member can now begin a round with up to a million health in place of 1,037, because gear of a database and a set can give more.

## Tests

Unit tests cover packing, skill selection, an empty hand and invalid inputs. At skill level 100 the tests compare
fighters built from sums and catalogue IDs 5 through 162, including family rewards. The gear trial fights
with a blade above the skill, a reward with bonuses and a piece that the catalogue doesn't know. It does so in practice,
rooms, a zone and an ambush, and the people trials do so in a friendly duel and in the Arena.
