# Shared numbers (`onlinenumbers`)

The Rattle server's side of [Numbers that change while the game runs](../../NUMBERS.md). That page names the keys, the
limits and what stands in for a missing number.

## Reading

`read(tx)` asks for the table in the caller's transaction and returns one `Numbers`. Read once per action and use that
value until its end. Nothing is kept for the next action, so a change counts at once. A `Numbers` can only hold values
that the page allows. For everything else, and in a database without the table, it holds the original's.

`numbers(rows)` also returns the keys for which the original's number stands in. `online check` prints them.

`Page` answers `GET /api/v1/game-numbers` for everybody, inside the common limit for each address. The original has no
such address. So [the application](../../app/src/entry.rt) asks for it after its route table has nothing.

## Rules

- `bar` turns a chance from 0 to 0.15 into a whole number: 2^32 times the chance, rounded up. A draw is a word of 32 bits
  divided by 2^32, so it is below the chance exactly when its word is below the bar. Both steps are exact in binary64.
- `whole` takes a whole number between two limits: a level from 1 to 95 or a percentage from 0 to 100.
- `road` draws one word for each turn, also after an ambush, and returns the turns with an ambush and the last word.
- `points` is the level of a piece times its share, as a product of two binary64 numbers, rounded down. No piece asks for
  more points than its level.
- `Numbers::asks` names the attribute and the points that a piece asks for, or nothing instead of 0 points. The kinds are
  those of [Gear that asks for an attribute](../../NUMBERS.md#gear-that-asks-for-an-attribute).
- `Numbers::percents` are the five percentages of the raid sets. [`onlinesets`](../sets/CONTRACT.md) says what they do.
- `Numbers::rules` are the 14 numbers for [attributes](../../NUMBERS.md#what-attributes-give). [`onlinestats`](../stats/CONTRACT.md) says what they do.
- `Numbers::jewellery` is what so many worn pieces of a [jewellery set](../../NUMBERS.md#jewellery-sets) add.
  [`onlinegear`](../gear/CONTRACT.md) knows which pieces belong to it and to which stats it adds.
- `Numbers::finds` are the four chances for a turn of [exploring](../../NUMBERS.md#what-exploring-finds), with the factors of
  the zone, the prospector, the Champion and the Perception of the hero. Each is a product of doubles from left to right.
- `Numbers::cost` is the price of an [action](../../NUMBERS.md#what-actions-cost).
- `unit_cost` is the price of one action of gathering during events: the base, or the base divided by a factor below 1 and
  rounded up. The [proved plan for gathering](../../../../events/src/lib.rt) has 30 turns built in. A server gives it the turns
  that buy as many actions at that price, so it plans the same actions as with the price of the table.
- `swing` is what an [Arena fight](../../NUMBERS.md#the-rating-of-the-arena) adds to the attacker's rating and what it takes
  away. At most one of the two is more than 0.

## Proved, for every bar, seed and length

- `road` returns the ambushes of [the rule](specs/Lib.antt) and its last word.
- The turns rise, begin after 0 and end with the road (`order`).
- At chance 0 there is no ambush (`quiet`).
- A lower chance only takes ambushes away. It moves none and adds none (`fewer`).
- A bar is never above the one for 0.15, and a whole number is never outside its limits.
- The points of a piece are never above its level.
- `unit_cost` and `swing` follow [their rules](specs/Lib.antt) for every price, factor and K-factor, and no fight moves a rating by more
  than the K-factor.

That a bar parts the draws at its chance is tested and not proved, at both words beside it for about 20,000 chances. At 0.04 the
decision is compared with the [original's rule](../../../../exploration/src/lib.rt), and whole roads with those of
[`land`](../../../land/src/lib.rt). The points are compared with the rounded product for every hundredth and all levels to 120.
At 30 turns the planned gathering and at 32 the points of a fight are compared with the original's rules in
[`events`](../../../../events/src/lib.rt) and [`pvp`](../../../pvp/src/lib.rt).
