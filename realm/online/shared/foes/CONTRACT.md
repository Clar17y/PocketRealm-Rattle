# Stored monsters and the journal of a fight

The world and the battles call this package with rows that they have read. It asks the database nothing.

- `stats` takes health, damage, defences, accuracy, evasion, level, damage type and XP
  from the row. It keeps the catalogue's kind, spells and boss fields. Health and damage
  are multiplied, at least by 0.1, rounded and at least 1. A result above 1,000,000, a negative other number or a lower
  bound above the upper one is a broken row and ends the action without a change. A negative reward gives no XP.
- `display` puts the prefix before the name and capitalizes an ASCII initial. If the first character
  takes several bytes, only that character remains of the prefix. An unknown prefix can still be shown.
- `kind` finds a carried potion among the kinds of the fight by its type and stored amount, see [the hand](../hand/CONTRACT.md#potions).
  `stock` counts them by kind and lists the stacks in the order of the bag. An unknown amount is a broken row.
  A potion and a season's copy of it have two templates. `dose` and `take` go through equal potions in the order of
  the bag, and `drunk` does so for each step of a fight. `known` also compares the other stored values of a buff or a cleansing potion.
- `render` writes one entry for each event of the fight, in its order. It never repeats a strike or draws a random
  number. `fighters::map_log` adds the fields that depend on the actor. A fight with [announced attacks](../../ANNOUNCED.md) also has an
  entry for each announcement, and names the monster's own moves (`named`).

One unit test checks fight statistics, log length and parts of the first, third and last
entries against the original recording. Another fills the bags of an older and of a new world, and
two check the order of equal potions and what `known` accepts. `negative_xp` in `trial/world.py`
and `trial/battle.py` tries a negative reward in both callers.
