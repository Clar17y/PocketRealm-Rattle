# Crafting and stored bonuses from a draw tape, v1

Combine the [craft chances](../rolls/CONTRACT.md) and [bonus rules](../bonuses/CONTRACT.md) with the actual draw cursor. The earlier checked operations took eligibility or individual picks as arguments. Here the [craft](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/crafting/craftingCrit.ts) must derive eligibility and the initial bonus. The [rarity calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/items/itemRarity.ts#L134-L164) must derive every selected key and amount, consume only the required draws and return all twelve accumulated totals.

## Inputs

Use the earlier item types, slot codes, stat keys, ordered pool and bases. Kind 0 is non-equipment, 1 weapon, 2 armor. Slot 0 is missing or unrecognized, then 1–12 in the original [table](../bonuses/CONTRACT.md#input-and-eligible-pool). Each base is an integer from zero through 1,000,000. Absent and invalid bases are already normalized to zero. The ten bases in order are attack, magic power, ranged power, armor, health, dodge, accuracy, luck, magic defence and inventory slots. Crit chance and crit damage have fixed ranges.

Each function gets a tape of generated values in [0,1) and a separate list of supplied values. These are binary64. The caller sets a presence bit for every finite supplied draw, and clears it for a missing, null or nonfinite value. Supplied values can be in [−2,2]. Only a set bit selects the supplied value, clamped to [0,0.999999999]. A clear bit uses the next generated value unmodified. It advances the cursor by exactly one when that draw is needed. Bits for unused positions do nothing. Do not advance for a supplied draw. Eight generated and eight supplied entries are available to each calculation. Upper unused bits and unused tape values are immaterial. Positive zero represents either zero in these inputs.

## Craft

Skill and required levels are integers from 0 through 100 and effective luck from 0 through 1,000,000. A present option multiplier takes priority over a present input multiplier. If absent use one. Normalize a nonfinite selected value to one even if the other source was valid. Otherwise use at least one. Finite multiplier values are in [−10,10]. A null multiplier counts as absent.

Use the original operation order and clamps for all three [base chances](../rolls/CONTRACT.md#crafting). Multiply each separately by the resolved multiplier and clamp again. Report all three final chances even for ineligible items. A nonempty pool makes the item eligible. Bit zero selects the critical roll. Use the same roll for all comparisons, preserving strict thresholds. On failure or an empty pool report common, no critical, no stat and zero amount. On a hit select one stat and one amount from the pool using bits one and two. Report the initial stat and amount, critical flag, tier (common 0, uncommon 1, rare 2, epic 3) and actual generator consumption.

## Rarity bonuses

The caller supplies the rarity rank, an integer from 0 through 4. An empty pool or zero rank returns a null breakdown and consumes nothing. Otherwise make that many picks with replacement. The bits for pick i are 2i for its key and 2i+1 for its amount, starting at i=0. The two channels are independent. A supplied key never skips the generated amount when that amount is absent. An absent key does not discard the next generated value when its amount is supplied.

Use the earlier interpolation and rounding functions without changing operation order. Sum each stat in pick order, starting at zero. A missing key is reported as zero. Fixed-range values and accumulated totals retain exact binary64 bits. Report the pool code, pick count, draw count, four selected keys and values with unused entries set to zero, and all twelve totals. The empty result is identified by zero picks. Neither the selected keys nor credits may be supplied as inputs.

## Composition and scope

In a non-stackable [service calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L158-L185) with no supplied draws, the first bonus result is discarded. Retain its cost. Pass the returned tier to the rarity helper and continue at the next unconsumed position of the same tape. A miss or ineligible item has no second picks. Compare the entire initial result, the second totals and total draw usage, including adjacent items from a shared stream. This interaction between the two APIs is replay evidence. The individual API postconditions must link the caller inputs to their complete numerical outputs. Excluded are item object decoding, runtime type checks, the generator itself, entitlement resolution, stackable branches, material and inventory writes and transactions. Never change the production game.
