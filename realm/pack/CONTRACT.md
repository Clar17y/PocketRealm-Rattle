# Backpack, stash and overflow

Keep all existing possessions. Use the original [inventory service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/inventoryService.ts), [stash service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/stashService.ts), [pending loot service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pendingLootService.ts) and their callers at the pinned revision. Keep the existing solo game, no guilds, equipment slot bonuses or paid memberships. Recognize the stored Champion expiry.

## Carried items

Count one slot for each distinct carried stackable template and for each unequipped, unstashed gear instance, including broken pieces. The limit is 24, plus eight while Champion is active. Only a count strictly above the limit is over capacity. Never discard goods automatically when capacity drops. Each accepted mutation is committed exactly once with a new revision. Leave the save intact on stale, malformed, unaffordable or unrepresentable operations. Reads do not spend turns, consume randomness, update revisions or migrate saves.

* Travel including a return, direct combat, room combat, exploration and crafting reject over capacity. At equality allow them subject to the other action rules. A new craft output needs a slot before consuming any materials. Carried output stacks can grow at equality.
* Gathering into an existing carried stack can proceed even over capacity. A new resource requires a free slot. A bonus gem may push the count above the limit. Keep original yield, XP and draw order.
* Keep equipment, potion, rest, recovery and sale conditions independent of general capacity guards. Removing gear can take the player over the limit. Offer confirmed discard of unequipped possessions in the wilderness as well as town. Removing a partial quantity preserves the rest. Do not renumber, duplicate or reuse equipment IDs.
* Stash transfers require a town. Preserve item identity and wear, reject equipped deposits, split or merge stacks and consume crafting materials in first-acquired order across stash and backpack. The first location of a legacy carried stack predates any new stash split. Merging preserves the destination age. A single withdrawal needs an open slot even for a merge. In a batch, deduplicate in request order, skip ineligible entries, allow merges with zero slots and stop on the first new item that does not fit. Switching between Backpack and Stash clears every unsubmitted transfer selection.

## Overflow

Process eligible rewards in original grant order. A carried stack or one granted earlier in the same settlement can merge without a slot. Each new stack or gear piece needs one. Do not grant rolled but pending rewards to the inventory. Keep loot rolls and XP independent of how much fits. Direct wins and each victorious ambush settle separately. Deferred caches share remaining capacity and one overflow session. Process a final chest in the original order, independently of learning a recipe.

Each session belongs to this local adventurer and expires after 600 seconds without refresh on read. Use a stable local ID independent of combat RNG. Merge pending materials by template and rarity at first position. Keep individual gear separate. Preserve sessions over restart. Claim once in selection order, ignoring duplicate and invalid indices. Each accepted entry costs a provisional free slot even for a merge. The action discards every unselected or non-fitting entry, including on an empty selection. Make this consequence clear before confirming. Missing, expired, stale or already consumed sessions cannot grant items. An uncommitted local write must leave the original session and stock intact.

## Evidence

Exercise full, over and one-free states, Champion expiry, failed and successful actions in combination, FIFO across locations, partial transfers, lost replies, duplicates, restart, malformed saves and unchanged old campaigns. Compare to pinned helpers with synthetic owners and controlled time. Distinguish local storage, UI choices and tested behavior from proved arithmetic and from unimplemented multiplayer behavior.
