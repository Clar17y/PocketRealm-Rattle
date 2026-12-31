# Bonuses of the raid sets (`onlinesets`)

What a hero gets in a guild raid for wearing two or four pieces of one set. The rules are in
[Bonuses of a raid set](../../NUMBERS.md#bonuses-of-a-raid-set). This package has the parts of them that need no database.

- `Bonuses::of(worn, percents)` counts the pieces of each set and gives the bonuses, 0 and false for a set with fewer
  than two pieces. `worn` has one name for each unbroken piece. `percents` are those of the [table](../numbers/CONTRACT.md).
- `part(whole, percent)` is so many percent of a number, rounded down. The health of a Vanguard and the part of a heal
  that reaches somebody else come from it. The critical chance and the mana are fractions. The raid calculates them in
  binary64, in the order that the page names.
- `again(percent, seed)` decides whether a hit lands twice and returns the last word drawn. At 0 percent it draws none,
  so the fight of a hero without the set goes on like in the original.

[`raid_stats.rt`](../../parts/rounds/src/raid_stats.rt) reads the pieces, and
[`raidfight/sets.sed`](../hand/raidfight/sets.sed) puts the bonuses into the rules of the fight.

## Proved, for every number, percentage and seed

- `part` is the product divided by 100, as in [the rule](specs/Lib.antt), and never more than the number, also above
  100 percent.
- `again` draws exactly one word above 0 percent and none at 0, and compares it in binary64 with the hundredth part.

Counting the pieces is tested for every number of pieces of one set and of any two sets together, up to the five that a hero can wear.
