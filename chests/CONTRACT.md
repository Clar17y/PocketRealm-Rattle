# Encounter chest decisions, v1

Use the pinned [engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/encounterChest.ts) and [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chestService.ts#L387-L525). The caller supplies draws in order. Round every floating-point operation and decimal constant to binary64. The [formal definitions](specs/Lib.antt) describe pure functions. Verify actual callback counts, probability bits and branch order on replay.

## Engine tables

The legacy encounter size is 0 small, 1 medium or 2 large. It maps directly to a rarity rank. Its deprecated upgrade maps 0 to 1 and either other value to 2. For an unsigned 32-bit room count, use the following table.

| Rooms | Rank | Tier | Material range | Recipe | Advanced item |
|---|---:|---|---|---:|---:|
| 0 or 1 | 0 | common | 1–2 | 0.004 | 0.01 |
| 2 | 1 | uncommon | 2–4 | 0.015 | 0.03 |
| 3 | 2 | rare | 3–6 | 0.04 | 0.08 |
| 4 or more | 3 | epic | 5–9 | 0.06 | 0.12 |

Use both the legacy size and room-count rules on the same material draw. For these non-degenerate ranges clamp the callback value to [0,1], multiply by the number of inclusive options, floor and add the minimum. Preserve the helper’s result even for a supplied callback returning exactly one. Its test-only callback domain includes finite values from -1 through 2. Normal generated draws are in [0,1). Test the legacy recipe draw separately with strict comparison against the unadjusted probability.

## Projected reward calls

Inputs are room count 0 through 1,000,000, auto-resolved bonus rooms from zero through room count, elite and mini-boss counts each 0 through 1,000, two flags for presence of eligible signature and role-resource entries, total recipes from 0 through 1,000, known prefix length from zero through recipe count, and four finite draws in [0,1) for material amount, recipe test, advanced test and recipe/item selection. Recipes have a deterministic order with all known recipes first. The supplied draw values are addressed by purpose. Do not consume unused draws.

1. The auto-resolve fraction is zero for zero rooms and otherwise bonus rooms divided by all rooms. Multiply it by 0.5 and add one. Multiply the rolled material amount by that factor and round up to obtain the base material call count.
2. Sum elite count times 0.2 and mini-boss count times 0.5. Add that sum to the auto factor before multiplying by the same rolled amount. Round up for the reported material count. The extra role count is the nonnegative difference from the base count. Make a role call only for a positive difference and eligible resources. Signature calls, when eligible, have one plus elite count plus twice mini-boss count attempts. Return base attempts, reported count, actual role attempts and signature attempts separately. Model counts requested from the drop helper, not individual loot outcomes.
3. Multiply each room-based probability by the auto factor. A draw strictly below the recipe probability passes. If at least one recipe is unknown, unlock one unknown recipe by index. Skip the advanced draw only on an actual unlock. Otherwise draw against the adjusted advanced probability with strict comparison. On a pass with at least one recipe, request one advanced item uniformly from **all** recipes, even if they are all known. A hit without candidates makes no selection.
4. Code 0 means no special grant, 1 a recipe unlock, 2 an advanced item request. Use a one-based selected index in the complete list, or zero for no grant. Select from the relevant list by flooring draw times its length, including for a single candidate. The trace uses digit 1 for material amount, 2 for recipe roll, 3 for choosing an unknown recipe, 4 for the advanced test and 5 for advanced selection. Concatenate the digits in execution order. Record whether the recipe test passed separately from whether it unlocked anything.

The fixture must call the original service with synthetic tables, replacing the lower-level drop writer with a call recorder consuming no random inputs. Vary eligibility and check the state of known recipes across consecutive requests. Check zone versus fallback table behavior separately where possible. No proof covers the contents of material drops, string resource filters, arbitrary arrangements of known recipes, inventory slots, persistence, transaction isolation or the full application's random stream. A service trace here excludes randomness inside the drop helper. Preserve observed behavior without editing the original game.
