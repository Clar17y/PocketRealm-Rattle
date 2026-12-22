# Sale pricing and accounting, v1

The reference is the pinned [game calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/inventory/sellPrice.ts) and [sale service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts). These rules and their [formal definitions](specs/Lib.antt) are frozen before implementation. This is the pricing decision and one item transition. It has no access to storage.

## Domain and quote

All inputs are unsigned. Base price is 0 through 1,000,000 with zero representing either zero or null. Rarity ranks 0 through 4 mean common through legendary. Current durability is 0 through 65,535 with 65,536 also accepted as the absent value. Maximum durability is 0 through 65,535 with zero also representing an absent value. Include current values above maximum.

If base is zero, the unit quote is zero. Otherwise multiply by the rarity factor 1, 2, 4, 8 or 16. Apply the penalty only for present durability strictly below half of a positive maximum. Compute the binary64 ratio first, multiply the scaled price by that ratio, truncate to an unsigned 32-bit integer and apply a floor of one. This preserves the game's order of rounding. No discount at exactly one half. For whole inputs this threshold can be tested by doubling current durability.

## Item transition

The wire input after the row ID is `owned, equipped, stashed, bound, base, rank, current, maximum, stock, quantity, whole, gold`. Flags are 0 or 1. A missing item or another player's item has owned = 0. A present stack has 1 through 1,000,000 units. Quantity ranges from 0 through 1,000,001. If whole is 1, use stock in place of quantity, as for an omitted quantity or a bulk line. Initial gold is 0 through 1,000,000,000,000,000. This last bound accommodates intermediate bulk totals. It does not assert that all those values are valid database balances.

Apply the following tests in order and use the first applicable status.

| Code | Result |
|---|---|
| 1 | Missing or other owner |
| 2 | Equipped |
| 3 | Stashed |
| 4 | Soulbound |
| 5 | No positive sell price |
| 6 | Effective quantity zero or greater than stock |
| 0 | Eligible |

On rejection, leave units and gold unchanged, with zero sold and zero earned. On success, sell exactly the effective quantity and earn that quantity times the integer unit quote. Use action 0 for no write, 1 to update the remaining stack and 2 to delete it. No sale may create items. The proceeds must preserve the balance equation and all arithmetic must be safe. Return the modeled outcome in this order after the ID:

`status, sold, remaining, earned, gold_after, action, fits`

The fit flag is 1 exactly if the proposed final balance fits a nonnegative signed 32-bit database integer. Report the nominal result even if it would not fit. Do not clamp prices or silently discard sales. Distinguish the proposed ledger from a simulated rollback that rejects an out-of-range write.

## Bulk projection and boundaries

For a bulk call of 1 to 50 IDs, read in request order. Unavailable or ineligible lines are skipped. A sold ID is gone on a later lookup in the same call. The service totals units times price and counts sold rows, then issues one gold increment. Compare recorded line inputs, the resulting aggregates, duplicate handling and proposed removals to the actual service in a synthetic transaction. The single-line proof does not prove collection traversal, string identity, route validation, actual DB constraints, transaction isolation, idempotency, retries, error handling or emitted UI updates. Do not claim correctness of a live sale or change the application.
