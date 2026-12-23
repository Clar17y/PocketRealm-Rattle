# Weighted equipment drops and forge transitions, v1

The pinned [item rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/items/itemRarity.ts), [recipe lookup](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/helpers.ts) and [forge handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts) determine the numerical outcomes. Use ranks 0, 1, 2, 3, 4 in order for common, uncommon, rare, epic and legendary. Ranks equal bonus slot counts. Map any unsigned 32-bit slot count back to a rank by capping at four. Use 5 as a sentinel for no next rank or no surviving target. All probabilities and weights use separately rounded binary64 operations, with each decimal constant rounded to binary64. Record exact bits. All draw inputs are finite binary64 in [0,1). Flags are zero or one.

## Equipment drops

The inputs are mob level 0 through 1,000,000, resolved drop multiplier in integer hundredths from 0 through 1,000, a draw, and a flag indicating a supplied rather than internally generated roll. Cover the pinned prefix multipliers 0.8, 1, 1.2, 1.3, 1.5 and 2. Compare the following five weights, chosen tier and number of draws consumed.

* Begin with 650, 250, 80, 18 and 2. Move two units per level above 1, capped at 650. Common loses the full shift.
* Distribute the shift among the other ranks in proportions 2, 1.2, 0.6, 0.2, divided by their sum (4) before multiplication by the shift. Add each share to the corresponding base, multiply each non-common weight by the multiplier, and clamp nonnegative.
* Sum left to right. If the total is nonpositive, choose common without consulting a draw. Otherwise a supplied draw is capped at 0.999999999. An internally generated draw uses its recorded value unchanged. Multiply by total, then subtract each weight in order. Choose the first rank with a nonpositive remainder, defaulting to legendary. Equality belongs to the earlier rank even at zero weight. The draw count describes calls to the generator, so an explicit argument consumes zero. Also check the selector on separately supplied nonnegative weights.

## Upgrade or reroll

The inputs are current rank, total integer luck from 0 to 1,000,000, skill and required levels each 0 through 100, discount eligibility, a luck buff multiplier in hundredths from 0 through 1,000 (zero means absent), protection flag and a recorded draw. Quote both actions. Evaluate the upgrade after ownership, sacrifice, successful payment and item validity checks are satisfied. The exercise assumes an eligible stat pool. An unavailable action has no charge or effects.

| Rank | Upgrade base | Reroll | Base probability |
|---|---:|---:|---:|
| Common | 100 | unavailable | 0.60 |
| Uncommon | 250 | 75 | 0.35 |
| Rare | 500 | 150 | 0.15 |
| Epic | 1,000 | 300 | 0.05 |
| Legendary | unavailable | 600 | unavailable |

1. Quote the next rank and both base prices. Use zero for a missing price. Rerolls keep their price. Only a known, eligible recipe discounts an upgrade. For any base price 0 through 1,000,000,000 use the nonnegative level surplus. Five or more levels above requirement give zero. Otherwise floor base times (one minus surplus times 0.20) plus 0.000000001. Distinguish a free upgrade from an unavailable one.
2. For an available upgrade add the lesser of 0.1 and luck times 0.001 to the base probability and clamp to [0,1]. A present luck buff multiplies that probability with a ceiling of 1. Strictly below the adjusted probability succeeds. Return zero probabilities for legendary.
3. Status codes are 0 unavailable, 1 success, 2 protected failure and 3 destroyed. On success the target advances by one tier and takes one new bonus. On protected failure it retains its tier. Otherwise destroy it. An unavailable attempt keeps the legendary target. Each attempted upgrade consumes one sacrifice, even with zero turn cost. Each attempted upgrade uses one decision draw, with two extra draws on success.
4. Encode the luck buff as bit value 1 and protection as 2. On success consume only a present luck buff. On failure consume both present buffs. The response can report just one buff. On success it names luck first, then protection, even when protection was not needed. On failure protection takes precedence. Preserve both the consumed mask and the response code. An unavailable action has neither.

The [formal rules](specs/Lib.antt) model numeric decisions for resolved inputs. The replay should invoke the original route in a synthetic environment, observe its exposed fields and calls, and probe what happens when a later write fails. Prices are before guild tax. No proof covers route validation, recipe discovery, saving a bonus, random generation, simultaneous requests, persistence, transaction atomicity or inventory ownership. Do not change the observed rules.
