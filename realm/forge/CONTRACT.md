# Upgrade or reroll a real item at the Forge

Bring the [Forge screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Forge.tsx) into the local game. Follow the [upgrade and reroll handlers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts), [matching and discounts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/helpers.ts) and [item rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/items/itemRarity.ts). The earlier [numerical study](../../rarity/CONTRACT.md) and [individual equipment](../smith/CONTRACT.md) supply the core decisions and inventory.

## Two items, one decision

Work in a town. Check recovery and location, ownership, type, quantity, equipped state and rarity in service order. A broken or stowed item can be eligible. A worn one cannot be used on either side of the operation. Use a distinct unequipped sacrifice of the same rarity. An upgrade needs the same type, weapon or armor. A reroll needs the identical template. Do not require a free backpack slot or impose ordinary recipe skill or station limits. Do not invent buffs, chance bonuses, guild tax or materials.

A player must see the two items, current charges, rarity, relevant bonuses, odds of destruction and risk before confirming. The server checks the exact current character, revision and two selections again. A completed attempt consumes the sacrifice even when it costs no turns. Insufficient turns, impossible inputs, a stale proposal or an unsuccessful save must leave the old bytes and random cursor intact. A repeated request must never settle twice. A failed upgrade roll is a completed action, distinct from a refused proposal. Keep the outcome and the full local transaction together.

## Upgrade

Common, uncommon, rare and epic gear cost 100, 250, 500 and 1,000 turns before discounts. The base chances are 60%, 35%, 15% and 5%. A legendary target cannot be upgraded. Use the current skill surplus only for a known recipe. Reduce the price by 20% per full level above the requirement, down to zero after five. Keep the original operation order and rounding. Combine allocated and working equipment luck. Each point adds 0.1 percentage points, up to ten percentage points.

Draw once. A roll strictly below the adjusted chance advances one rarity, preserves existing bonuses and adds one new pick using the next two draws. Otherwise the local target is destroyed. The online game can also grant Forge Luck or protection. Compare those branches with supplied inputs separately. No shop entitlement is implicitly given to a local character.

## Reroll

Common gear cannot be rerolled. Uncommon through legendary cost 75, 150, 300 and 600 turns. Discard the existing bonuses and sample one through four new picks with replacement, consuming two draws per pick. Rarity stays the same. A new result can be worse than the old one.

## Item history and checks

Preserve the surviving piece's identity, location and durability. Retain all rolled amounts in their original order, including repeated fractional critical bonuses and the fourth legendary pick. A previously counted group of indistinguishable drops must be split into real individual choices before those copies can be spent. Do not lose another item or reuse a retired identity. The next equip, sale, repair, stash transfer, capacity read, stat display, combat and gathering decision must see the new item. Earlier logs must keep their original equipment effects after repeated transformations, sale or destruction.

Retain existing campaign formats and the 64 KiB guard. Compare with the pinned original on identical inputs and draws. Include each rarity, all supported template families, both towns, exact and insufficient payment, luck and skill thresholds, no-cost upgrades, failed rolls, duplicate bonuses, a repeated reroll, stale submissions, loss of a reply, a last-sacrifice race, earlier histories and malformed records. Verify new numerical rules and challenge them with deliberate faults. Keep the transaction boundary explicit. The local save can commit the complete action in one replacement, while the original route can commit the charge before updating the target. Report test-supplied cases, reachability, timing, storage and proof limits separately.

This release covers upgrades and rerolls. Salvage, the quest shop and online account, season, lockout and guild services have separate state and are outside this local contract.
