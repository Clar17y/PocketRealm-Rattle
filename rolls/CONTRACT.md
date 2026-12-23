# Gem and crafting rolls, v1

Compare the pinned [gathering](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/gathering/gatheringCrit.ts), [crafting](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/crafting/craftingCrit.ts) and the [non-stackable craft sequence](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts) on identical random inputs. Both actions in a paired row are separate counterfactuals. A coupled trace uses successive draws.

Each row contains a skill level and requirement from 0 through 100, integer effective luck from 0 through 1,000,000, Champion and bonus-pool eligibility flags (0 or 1) and a finite binary64 draw in [0,1). A flag for Champion selects 1.1 instead of 1.0. Resolve entitlement, equipment, guilds, buffs and the availability of eligible stats before this step. The [formal definitions](specs/Lib.antt) specify the operation order. Round to binary64 after every operation, including decimal constants. Compare every chance by its exact bits.

## Gathering

Use the nonnegative part of skill minus requirement. The gem chance is 0.03 plus 0.005 times that level surplus plus 0.003 times luck, then multiplied by the Champion factor and capped at 0.25. A draw strictly below the resulting chance wins one gem. For any supplied slice of draws, count exactly these wins. The count cannot exceed the number supplied. One draw per action, including after a win. A complete tape is required.

## Crafting

Use the signed level difference. For each row in the following table, first add the base and the product of the signed difference and the level rate. Then add the product of luck and the luck rate. Clamp into the stated interval, multiply that clamped chance by the Champion factor and clamp again. Return all three pre-multiplier and all three final chances, even for an ineligible item.

| Chance | Base | Level | Luck | Minimum | Maximum |
|---|---:|---:|---:|---:|---:|
| Critical | 0.05 | 0.01 | 0.002 | 0.01 | 0.5 |
| Rare | 0.005 | 0.001 | 0.0005 | 0 | 0.04 |
| Epic | 0.0005 | 0.0001 | 0.00005 | 0 | 0.004 |

An ineligible item is common. Otherwise work with the **same draw** for all three comparisons. A draw at or above the critical chance yields common (0). On success, a draw below epic yields epic (3), then below rare yields rare (2), otherwise uncommon (1). The crit flag is one precisely for nonzero tiers. The supplied-roll helper caps finite draws at 0.999999999. This cannot change these tier decisions since all cutoffs are at most 0.5. Preserve the unclipped random draw for the normal game path.

A non-stackable, ineligible craft consumes zero draws. An eligible miss consumes one. A hit consumes three draws in the initial calculation (tier, stat, percentage). The service keeps the tier and obtains the actual stats from a second call that consumes two more draws per bonus slot. The slot count equals the tier. Return both the initial and complete draw counts. This models the order of the two calls, including the discarded initial bonus. It excludes other randomness in the surrounding application.

This contract covers chances, winning gem counts, tier selection and the number of random draws. It excludes bonus stat selection and amounts, slot filtering, drop weights, forge pricing, malformed or incomplete tapes, arbitrary multiplier overrides, non-integer luck, random number generation, transactions and persistence. Test those integration assumptions separately where used. No claim about the frequency of outcomes in play follows from a deliberately boundary-heavy grid.
