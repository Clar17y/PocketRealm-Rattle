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
Every positive pool consumes a weighted pick and a quantity per roll. Only try an advanced item if no
recipe was unlocked. It uses the recipe choice followed by the two singleton drop draws.
Chest rolls update or create carried stacks directly. Return overflow separately for the caller to store.
An overflowed nonstackable still contributes to reported loot, as in dropRollingService.

`carried` reads the ordinary drops of several monsters at once, for the [dungeon](../../parts/battle/CONTRACT.md#the-endless-dungeon).
Each draw consumes a weighted pick and a quantity, and nothing for a monster that carries nothing.

The decay target has a Rattle specification. SQL, JSON conversion and transaction effects are tested boundaries.
