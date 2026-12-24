# Make and use individual equipment

Connect the remaining 137 recipes in the [workshop catalogue](../artisan/CONTRACT.md) to production and the existing equipment slots. A player who has earned the skill and ingredients can make a specific item, inspect the result, equip it, use it, store it and continue after a restart. Preserve earlier saved games and all 59 stackable recipes.

## One order, one charge

Use the [original crafting service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts) for access, station, training, recipe knowledge, input order, output count, award and pricing. Reserve a free slot per individual output before taking the ingredients. Check turn balance against the complete order. Use equipment luck and the production skill before the award. Preserve independent skill windows, level credits and character XP. An unlearned recipe, insufficient resources, expired entitlement, stale revision, full bag, exhausted local identifier space or failed save must never create half an order.

For each individual output run the original [critical roll](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/crafting/craftingCrit.ts) and [rarity bonus calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/items/itemRarity.ts) in order. The first successful bonus consumes draws even though the service discards its value. The second calculation samples with replacement and retains repeated picks. Preserve the service's floating-point order. Use the existing local draw stream. Only a successful order moves the saved cursor. Use the actual active Champion multiplier in the absence of guild and shop buffs.

Apply the original five percent bonus to maximum durability per full ten production levels above the requirement, using the same binary64 expression and floor. Store one distinct identity for each result. Keep quantity, rarity, exact bonuses, current and maximum durability, position and stash ownership consistent throughout its lifetime. Backpacks have zero base durability. Use the actual backpack tier, rarity and belt bonus for capacity, even when no combat bonus applies.

## What changes when worn

Apply original equipment eligibility and working stats across health, combat, gathering, crafting and inventory decisions. Preserve the original behavior of broken weapons and worn items in storage. Handle unwearable, irreplaceable and zero-priced pieces, repair, sale, destruction and backpack swaps that leave a player over capacity. Preserve existing authorization and pending loot checks. Do not silently cap a reachable roll or grant materials, unlocks, training or a discount the player did not earn.

An old fight must keep the actual equipment effects from its departure, including duplicate rolls after the item is sold, broken or destroyed. Retain the earlier campaign size guard. Reject unknown, malformed or impossible item and report records. A decoded item must not allow illegal availability, wraparound or reuse of a retired identity.

## Evidence

Exercise all 137 individual outputs with the pinned functions and identical draws. Compare actual items, draw counts, repeated bonuses, equipment slots and durability at level boundaries. Cover ordinary and Champion cases, shared-stream batches, mixed stash orders, exact payment, capacity before consumption, later gear changes, a lost response, a last-unit race, malformed saves and earlier campaign restarts. Report which cases use synthetic supplies and which a player can reach. Time a local production and equipment journey and distinguish proof obligations from the empirical tests.

This release concerns production of individual gear. Separate systems include forge enhancements, player trading, shared economy, bosses and the supply of trophies outside existing local drops. The original service and production data remain untouched.
