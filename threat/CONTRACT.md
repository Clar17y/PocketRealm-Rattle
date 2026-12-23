# Threat order and taunt lifetime, v1

Use [the pinned engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/threatSystem.ts) with stable row order. This is a model of the mutable table as pure reads and transitions. A replay step records the preferred live target before one action, immediately after the action, and after one end-of-round tick. The live set may change at each of the three reads. Keep the same table even when a player dies.

## Representation

Encode a nonempty player identifier by a positive unsigned 32-bit code. The engine can have repeated identifiers. Initialization preserves order and duplicates and sets both numbers in every entry to zero. Updates touch **only the first matching row**, if any, whether it is alive or not. A missing identifier changes nothing. A live set is by identifier, activating any duplicates together.

Use twice the threat as an exact nonnegative integer. Starting half-unit counts, timers, damage, healing and supplied duration are independently unsigned 32-bit values. This represents integral or half-integral game values, including threat from odd heals. Keep intermediate threat in unsigned 64-bit storage. One operation and one tick from this domain keep the result below 2^34 half units and all represented TypeScript half-unit arithmetic exact. Chaining to another bounded call requires the next input to fit. Do not saturate an accumulated sum at 32 bits.

## Update and tick

For a matched row receive one of four commands. For no command (0) retain both fields. Damage (1) adds twice the input amount to the stored half units. Healing (2) adds the input amount. Applying a taunt (3) replaces the remaining duration with the input amount and always adds 1,000 half units, even if a previous taunt is active or the requested duration is zero. Zero is a helper-only boundary. Current round resolvers apply only positive durations.

On a tick, decrease every positive timer by one, including on non-live entries. Exactly when the previous timer was one, remove 1,000 half units, flooring the result at zero. No bonus is removed from a timer that was already zero. Once refreshed, a timer has no memory of how many additions it should unwind. Preserve that behavior. Return both updated and ticked states.

## Selection

A live taunter outranks all other live candidates. Within either class choose the greatest threat. On a tie keep the **earliest** row. If none are live, return no target. Model this with score zero for a non-live row and one plus the half units for live rows, adding 2^34 when a live row has positive duration. Prove the priority partition as well as the exact score. Selection consumes these scores in table order. The first-match and best-score scans must accept arbitrary finite slices, use one-based indices and return zero if absent. Verify a slice invariant for each.

The [formal definitions](specs/Lib.antt) govern the pure steps. Test real table operations and ordered targets against an independent model. Exercise repeated taunts, zero and one duration, refresh before expiry, odd heals, a dead taunter, empty tables, duplicates, absent actors, stable ties and maximum values. Compare a linked multi-round trace retaining the whole table with one rebuilding from saved threat alone. Check caller source and the pinned boss resolver separately where feasible. Synthetic reconstruction is not a database round trip. No claim about transaction behavior, conversion to storage types, resource affordability or player intent follows from the table proof.
