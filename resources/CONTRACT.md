# Resource pools and rest, v1

The experiment covers the numeric rules in the pinned [HP](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/hp/hpCalculator.ts), [stamina](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/resources/staminaCalculator.ts) and [mana](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/resources/manaCalculator.ts) calculators. It also covers the two pure [guild tax conversions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildTaxService.ts). Keep each binary64 operation and its order. No idealized decimal rewrite.

## Pools

Kind 0 is HP, 1 stamina, 2 mana. All inputs are unsigned. Skill or attribute levels a, b and c each range from 0 to 100. For HP and mana, use a as vitality or magic and ignore b and c. Stamina uses the floored average of melee, ranged and evasion. Equipment bonus ranges from 0 through 65,535. Stored amounts are 0 through 1,000,000. Elapsed milliseconds are 0 through 31,536,000,999. The recovery flag is zero or one.

| Kind | Maximum plus equipment | Passive per second | Per combat round | Rest per turn |
|---|---|---|---|---|
| HP | 100 + 5L | 0.4 + 0.04L | 0 sentinel | 2 + 0.2L |
| Stamina | 100 + 3L | 1 + 0.02L | 10 + 0.2L | 5 + 0.3L |
| Mana | 50 + 3L | 0.5 + 0.015L | 5 + 0.15L | 3 + 0.2L |

Credit floor((elapsed_ms / 1000) × passive rate) including the partial second in the product. Add stored and clamp at maximum. HP in recovery returns the stored value exactly, with no regeneration or clamp. Other kinds ignore recovery. Return level, maximum, passive rate, combat rate, rest rate, current amount, recovery cost and recovery exit HP. HP recovery costs one turn per maximum HP and restores floor(maximum / 4). For other kinds both recovery fields are zero.

## Rest and tax

For a selected kind and effective level 0 through 100, an integer maximum 1 through 1,000,000, current from 0 through that maximum and 0 through 95,042 requested turns, multiply the rest rate by turns. Limit the result to the missing amount. HP preserves the fractional amount while stamina and mana floor it. Divide that credit by the rate and round up. A positive request uses at least one turn in these pure calculators, including when full. Return turns used, credit and the smaller of the maximum and current plus credit.

For a whole number of turns 0 through 1,000,000 and an integer guild tax from 0 through 20 percent, form the binary64 factor 1 − rate / 100. Effective turns are the floored product and the inflated price is the ceiling of turns divided by the factor. A rate of zero returns the input unchanged. Do not assume the two functions exactly invert each other.

Use [the unchanged formal definitions](specs/Lib.antt). Verify total functions covering every output above. Replay all binary64 outputs as exact unsigned bit patterns. The observable behavior of the game controls this experiment. Report surprising rounding examples and the distinction between a calculator and a service that may skip a full pool. Do not alter the game. Equipment lookup, invalid clocks, transactions, SQL column conversion, guild policy, service eligibility and concurrency are not proved here.
