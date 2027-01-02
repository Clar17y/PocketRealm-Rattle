# Seasonal geography and encounter rewards

Call from the player's transaction. Look up IDs directly and names in the specified season, including NULL.
A missing exploration record starts at zero. A missing or nonpositive goal is already complete.

Read valid mob slots in stable slot order, accepting the legacy boss label. Four elapsed hours account for
one decayed slot. Already decayed slots count toward the target. Defeated slots never change. Delete sites
without survivors and select the next living mob by role then slot. Persistence is scoped to the player.

A starter site takes the zone's family with the highest discovery weight and puts the named monsters into one
room, in this order. If one of them doesn't live in the zone, there is no site.

Use the chests kernel with bonus rooms bounded by total rooms and promoted counts by 1,000 each.
Draw the material count, then process signature, ordinary and promoted rolls from live tables.
Prefer zone rows over global rows for each query, including the whole higher-rarity fallback query.
Every roll consumes a draw for [one of the beaten monsters](#who-fills-a-chest), a weighted pick and a quantity. Only try an advanced item if no
recipe was unlocked. It uses the recipe choice followed by the two singleton drop draws.
Chest rolls update or create carried stacks directly. Return overflow separately for the caller to store.
An overflowed nonstackable still contributes to reported loot, as in dropRollingService.

`carried` reads the ordinary drops of several monsters at once, for the [dungeon](../../parts/battle/CONTRACT.md#the-endless-dungeon).
Each draw consumes a weighted pick and a quantity, and nothing for a monster that carries nothing.

The decay target has a Rattle specification. SQL, JSON conversion and transaction effects are tested boundaries.

## Who fills a chest

The original rolls from everything that the family has in the chest. Here, as in its later versions, each roll first draws
one of the beaten monsters, in the order of the site and each with the same chance. Then only these rows count:

- the materials that this monster has in its own `drop_tables`, and
- what no monster of the family drops in the zone of the site: potions, and materials that recipes need.

If there is no material among them, all rows count. A signature roll prefers the known material of the family, if it is
among them. A roll without any row still takes the draw for the monster. If nobody was beaten there is no such draw, and
every row counts. Signature and promoted rolls are left out completely if the chest has no rows for them.

Recordings of earlier versions have no draw for the monster, so some of their chests hold something else. From then on the bag
holds other amounts, and in a later fight the hero can drink other potions.

The TypeScript server has the [same rules](https://github.com/Clar17y/PocketRealm/blob/main/docs/reference/encounter-site-chests.md).
The trial [chests.py](../../trial/chests.py) tries them, and a later version of the original has recorded [17 chests](../../../../online/reference/later/README.md#what-the-chests-show).
