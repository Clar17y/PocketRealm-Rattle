# Rolling XP windows and shared boost uses, v1

The pinned [calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/skills/xpCalculator.ts) divides the configured daily caps by the number of windows. The [grant service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts) reads one skill's rolling balance and consumes a player-wide [shop use](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/buffService.ts#L57-L76) on each successful call. Test the interaction across an ordered sequence. Keep the [earlier award arithmetic](../progression/CONTRACT.md) and prove all returned window states and credit records.

## Inputs

Two distinct skills have independently resolved categories. Code 0 means combat or the calculator default, 1 gathering, 2 processing and 3 crafting. Each has its own last reset in milliseconds and XP credited toward the current cap. Initial balances are integers from 0 through 1,000,000,000. Timestamps range from 0 through 31,536,000,999 inclusive. Equal and decreasing timestamps are intentional. The player has a single pool of 0–4,096 shop uses and fixed guild and shop bonuses in whole percentage points from 0 through 100. These numerical bounds include synthetic configurations.

Process 0–256 successful grants in supplied order. An event selects skill 0 or 1, supplies a timestamp and requests an integer 0–1,000,000 raw XP. Use the recorded order even for equal timestamps. There is no calendar or time zone conversion.

## Transitions

1. The configured window lasts 12 hours. Prove the number per day is 24 divided by 12, and the window cap is 14,000 for combat or 20,000 for other categories divided by that count. The window index displayed by local hour has no effect on a reset.
2. If a shop use remains, consume one for this grant. This also happens when the raw amount is zero, rounding gives zero, or the window is at its cap. Use a zero shop bonus if no uses remain. This is shared by the two skills.
3. Reset only the selected skill once elapsed time reaches 43,200,000 ms. Set its anchor to **this grant's timestamp**, even if several windows elapsed. Preserve its original anchor on all other calls, including backwards steps. On reset use zero window XP before calculating efficiency.
4. At or above the cap use zero efficiency and base gain. Below the cap divide current window XP by the cap in binary64, square the rounded ratio, subtract from one and clamp below at zero. Multiply the raw amount by this efficiency and round to nearest with positive half ties up. Add this unboosted base gain to the effective window total without capping the result.
5. Compute the boosted credit and character gain using the earlier binary64 rules. Divide the percentages separately by 100, add and cap at 0.5. Multiply the base gain by one plus this bonus and floor when the bonus is positive. Floor 0.3 times the credited amount for character XP. Test the cap flag on the new unboosted balance.

Return each reset flag, selected anchor and balance, base, boosted and character amounts, cap flag, consumed-use flag, remaining uses and exact efficiency. Return both final skill states and the final shared count. Prove the whole ordered trace with arbitrary old output contents under the [formal specification](specs/Lib.antt). A zero-length input must preserve both states and all uses.

Drive the pinned calculator and grant and buff functions with synthetic state, compare a separate arithmetic model, and include repeated grants, a delayed reset, an exhausted skill followed by a fresh one, exact reset neighbors and the same requests in opposite orders. Verify an equivalent implementation and reject deliberate faults. Compare Node and native workers on matching end results. Database locks, transaction failures, concurrent calls, which requests an upstream route issues, skill and character level changes, inventory acquisition and persistence remain outside this rule.
